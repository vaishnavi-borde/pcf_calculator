import logging
import re
from typing import Optional, List, Dict, Any, Tuple
from pydantic import BaseModel, Field
from app.services.llm.gemini import GeminiAdapter, GeminiServiceError
from app.services.search.tavily import TavilySearchAdapter
from app.services.ingestion.units import get_physical_dimension, get_conversion_multiplier
from app.services.ingestion.matching import extract_normalized_tokens, ACTIVITY_ALIASES

logger = logging.getLogger(__name__)

class AIProxyFactorEstimate(BaseModel):
    factor_value: float = Field(..., description="Estimated emission factor value per unit")
    factor_unit: str = Field(..., description="Unit of the emission factor, e.g. 'kg CO2e / kg' or 'kg CO2e / kWh'")
    gas_basis: str = Field(default="CO2e", description="Emission gas basis, strictly CO2e")
    source_name: str = Field(..., description="Authoritative methodology, standard, or benchmark reference, e.g. 'IPCC 2019 Guidelines', 'Ecoinvent Benchmark Proxy'")
    source_reference: str = Field(..., description="Specific table, chapter, or published benchmark document reference")
    estimation_method: str = Field(..., description="Defensible methodology used, e.g. 'Physical stoichiometry', 'Cross-regional benchmark proxy', 'Average material intensity'")
    rationale: str = Field(..., description="Technical rationale explaining the basis of the estimated factor")
    uncertainty_confidence: str = Field(default="MEDIUM", description="Confidence level: 'HIGH', 'MEDIUM', or 'LOW'")
    geographic_fit: str = Field(default="PROXY", description="Geographic applicability, e.g. 'PROXY', 'GLOBAL', 'REGIONAL'")
    assumptions: List[str] = Field(default_factory=list, description="Explicit modeling assumptions")
    is_defensible: bool = Field(default=True, description="Whether the factor is defensible under GHG Protocol / ISO 14067")

class ProxyResolutionResult(BaseModel):
    resolved: bool
    factor_id: Optional[str] = None
    factor_name: Optional[str] = None
    factor_value: Optional[float] = None
    factor_unit: Optional[str] = None
    factor_origin: str = "UNRESOLVED" # "PRIMARY_SUPPLIER", "STAGED_DATASET", "BENCHMARK_PROXY", "AI_ESTIMATED", "UNRESOLVED"
    source_type: Optional[str] = None # "BENCHMARK_PROXY", "AI_ESTIMATED", "PRIMARY_SUPPLIER"
    source_classification: str = "PROXY" # "PRIMARY", "SECONDARY", "PROXY"
    source_dataset: Optional[str] = None
    source_reference: Optional[str] = None
    geographic_applicability: str = "PROXY"
    gas_basis: str = "CO2e"
    confidence: str = "MEDIUM" # "HIGH", "MEDIUM", "LOW"
    estimation_method: Optional[str] = None
    rationale: Optional[str] = None
    evidence: Optional[str] = None
    assumptions: List[str] = Field(default_factory=list)
    rejection_reason: Optional[str] = None
    resolution_status: str = "UNRESOLVED" # "RESOLVED", "REVIEW_REQUIRED", "NEEDS_FACTOR"
    action_needed: Optional[str] = None
    provenance: Optional[str] = None
    calculation_eligibility: str = "PROVISIONAL" # "VALIDATED", "PROVISIONAL", "INELIGIBLE"
    candidates: List[Dict[str, Any]] = Field(default_factory=list)

class AIProxyFactorResolver:
    """
    Orchestrates fallback resolution for eligible unresolved PCF activities
    according to GHG Protocol and ISO 14067 standards:
      1. Domain-aware secondary proxy retrieval from staged benchmark records (cross-region / synonym expansion).
      2. Authoritative external search (if live provider configured; never claims search if unconfigured).
      3. AI-assisted structured proxy estimation using physical characteristics and standards.
      4. Graceful handling of provider errors and rate limits without fabricating data.
    """
    def __init__(self, llm_adapter: Optional[GeminiAdapter] = None):
        self.llm = llm_adapter or GeminiAdapter()
        self.tavily = TavilySearchAdapter()

    def resolve_unresolved_activity(
        self,
        product_name: str,
        activity_name: str,
        stage_name: str,
        unit: str,
        quantity: Optional[float],
        functional_unit: str = "1 unit",
        system_boundary: str = "Cradle-to-Grave",
        target_geography: str = "GB",
        target_boundary: Optional[str] = None,
        staged_rejection_reason: Optional[str] = None,
        rejected_candidates: Optional[List[Dict[str, Any]]] = None
    ) -> ProxyResolutionResult:
        """
        Main entry point for resolving an eligible activity that could not be matched
        in staged benchmark datasets under exact criteria.
        """
        # Step 1: Attempt Domain-Aware Secondary Benchmark Matching (Cross-Regional / Taxonomy Relaxation)
        staged_proxy = self._search_staged_proxy_benchmark(
            activity_name=activity_name,
            stage_name=stage_name,
            target_unit=unit,
            target_geography=target_geography,
            target_boundary=target_boundary or system_boundary
        )
        if staged_proxy and staged_proxy.resolved:
            return staged_proxy

        # Step 2: Authoritative External Retrieval Check (Tavily / Open Data)
        external_proxy = self._search_external_authoritative_sources(
            product_name=product_name,
            activity_name=activity_name,
            target_unit=unit,
            target_geography=target_geography
        )
        if external_proxy and external_proxy.resolved:
            return external_proxy

        # Step 3: AI-Assisted Proxy Estimation with Strict Validation
        estimated_proxy = self._estimate_proxy_factor(
            product_name=product_name,
            activity_name=activity_name,
            stage_name=stage_name,
            unit=unit,
            quantity=quantity,
            functional_unit=functional_unit,
            system_boundary=system_boundary,
            target_geography=target_geography,
            staged_rejection_reason=staged_rejection_reason
        )
        if estimated_proxy and estimated_proxy.resolved:
            return estimated_proxy

        # Step 4: If all fallback attempts are unsuccessful, return structured unresolved response
        err_msg = staged_rejection_reason or f"No compatible benchmark or proxy factor found for '{activity_name}'"
        return ProxyResolutionResult(
            resolved=False,
            resolution_status="NEEDS_FACTOR",
            rejection_reason=f"AI Proxy evaluated all fallback methods. Staged search: {err_msg}. External search: Unconfigured. AI estimation: Unresolved.",
            action_needed=f"Provide a primary supplier emission factor (kg CO2e / {unit}) or custom EPD declaration.",
            confidence="LOW"
        )

    def _search_staged_proxy_benchmark(
        self,
        activity_name: str,
        stage_name: str,
        target_unit: str,
        target_geography: str = "GB",
        target_boundary: Optional[str] = None
    ) -> Optional[ProxyResolutionResult]:
        """
        Searches staged datasets (DEFRA, ADEME, US EPA, CEA) using domain synonyms
        and geographic proxy relaxation (e.g. EU / Global benchmark when GB is absent).
        """
        from app.api.factors import get_staged_engine
        engine = get_staged_engine()
        if not engine or not engine.factors:
            return None

        clean_act = activity_name.lower().strip()
        tokens = extract_normalized_tokens(clean_act)
        req_dim = get_physical_dimension(target_unit)

        # Detect domain taxonomies
        is_recycling = "recycling" in clean_act or "recycle" in clean_act or "recycled" in clean_act
        is_waste = "waste" in clean_act or "landfill" in clean_act or "disposal" in clean_act or "incinerat" in clean_act
        is_wood = ("wood" in clean_act or "timber" in clean_act) and not any(w in clean_act for w in ["adhesive", "glue", "finish", "varnish", "paint"])
        is_adhesive = any(w in clean_act for w in ["adhesive", "glue", "epoxy", "binder", "resin"])
        is_coating = any(w in clean_act for w in ["varnish", "coating", "finish", "paint", "lacquer", "stain"])
        is_silicon = any(w in clean_act for w in ["silicon", "wafer", "semiconductor"])
        is_lithium = any(w in clean_act for w in ["lithium", "battery cell", "cathode"])
        is_ewaste = any(w in clean_act for w in ["e-waste", "ewaste", "weee", "electronic waste"])

        candidates: List[Tuple[float, Any, str]] = []

        for f in engine.factors:
            # Dimension check
            if f.physical_dimension != req_dim:
                continue

            f_name_lower = f.name.lower()
            f_tokens = extract_normalized_tokens(f_name_lower)

            score = 0.0
            reasons = []

            # 1. Domain keyword overlap
            shared = tokens.intersection(f_tokens)
            if shared:
                score += len(shared) * 0.25

            # 2. Taxonomy expansions
            if is_adhesive:
                if any(w in f_name_lower for w in ["biomass", "wood log", "logs", "firewood", "combustion"]):
                    continue
                if any(w in f_name_lower for w in ["adhesive", "epoxy", "glue", "resin", "colle"]):
                    score += 0.5
                    reasons.append("Adhesive/bonding agent proxy match")
            elif is_coating:
                if any(w in f.category.lower() or w in f_name_lower for w in ["food", "drink", "beverage", "dairy"]):
                    continue
                if any(w in f_name_lower for w in ["paint", "varnish", "coating", "lacquer", "solvent"]):
                    score += 0.5
                    reasons.append("Surface coating/finish proxy match")
            elif is_silicon:
                # Strictly reject confectionery/bakery wafer biscuits or food products
                if any(w in f.category.lower() or w in f_name_lower for w in ["food", "drink", "biscuit", "confectionery", "chocolate", "chocolat", "gâteau", "pâtisserie", "snack", "céréale", "sugar", "sucre", "agriculture", "dairy"]):
                    continue
                # Must match actual semiconductor / silicon / photovoltaic records
                if any(w in f_name_lower for w in ["silicium", "silicon", "semiconductor", "photovoltaic", "polysilicon", "solar cell"]):
                    score += 0.5
                    reasons.append("Semiconductor/silicon proxy match")
            elif is_lithium:
                # Raw lithium material requirement: reject lawnmowers or other finished consumer electrical devices
                if any(w in f_name_lower for w in ["lawn mower", "tondeuse", "vehicle", "car", "scooter"]):
                    continue
                if any(w in f_name_lower for w in ["lithium carbonate", "lithium hydroxide", "lithium metal", "lithium chemical", "lithium extraction"]):
                    score += 0.5
                    reasons.append("Lithium chemical benchmark match")
            elif is_ewaste:
                # Strictly reject primary virgin material/appliance production for e-waste recycling activities
                if "primary material production" in f_name_lower or ("material use" in f.category.lower() and not any(w in f_name_lower for w in ["open-loop", "closed-loop", "waste", "weee"])):
                    continue
                if any(w in f_name_lower for w in ["weee", "waste disposal", "open-loop", "déchets d'équipements"]):
                    score += 0.5
                    reasons.append("WEEE/E-waste recycling treatment match")
                elif any(w in f_name_lower for w in ["electrical items", "small electrical", "large electrical"]) and any(w in f_name_lower for w in ["recycl", "waste", "disposal"]):
                    score += 0.4
                    reasons.append("Electrical item recycling treatment match")
            elif is_recycling:
                if any(w in f_name_lower for w in ["closed-loop", "open-loop", "recycle", "recycling", "recycled"]):
                    score += 0.4
                    reasons.append("Recycling / closed-loop recovery match")
                if is_wood and ("wood" in f_name_lower or "timber" in f_name_lower):
                    score += 0.3
                    reasons.append("Wood material match")
            elif is_waste:
                if any(w in f_name_lower for w in ["landfill", "waste disposal", "combustion", "municipal waste"]):
                    score += 0.35
                    reasons.append("Waste treatment match")
                if is_wood and ("wood" in f_name_lower or "timber" in f_name_lower):
                    score += 0.3
                    reasons.append("Wood waste match")

            # Check unit compatibility
            factor_denom = f.factor_unit.split("/")[-1].strip() if "/" in f.factor_unit else f.factor_unit
            valid_conv, mult, _ = get_conversion_multiplier(target_unit, factor_denom)
            if not valid_conv or mult <= 0:
                continue

            # Geographic score adjustment
            if f.geography == target_geography:
                score += 0.3
                geo_fit = "EXACT"
            elif f.geography in ["EU", "FR", "RER", "GLO", "GLOBAL"]:
                score += 0.15
                geo_fit = "REGIONAL_PROXY"
            else:
                score += 0.05
                geo_fit = "GLOBAL_PROXY"

            if score >= 0.55:
                candidates.append((score, f, geo_fit))

        if not candidates:
            return None

        # Sort by score descending
        candidates.sort(key=lambda x: x[0], reverse=True)
        top_score, top_factor, geo_fit = candidates[0]

        # Convert to standardized FactorCandidate format
        candidate_list = []
        for s, f, gfit in candidates[:4]:
            candidate_list.append({
                "id": f.record_id,
                "name": f.name,
                "dataset": f.source_dataset,
                "value": f.factor_value,
                "unit": f.factor_unit,
                "score": round(s, 2),
                "geographic_fit": gfit,
                "recommendation": "PROXY_REVIEW" if gfit != "EXACT" else "PREFERRED",
                "flags": [f"Geographic proxy ({f.geography}) applied for {target_geography}"] if gfit != "EXACT" else []
            })

        # If top candidate is high confidence (score >= 0.75), auto-accept as proxy benchmark
        # If score is between 0.55 and 0.74, present as REVIEW_REQUIRED candidate
        is_auto_acceptable = top_score >= 0.75

        proxy_id = f"staged_proxy_{top_factor.record_id}"
        assumption = (
            f"Validated secondary benchmark from {top_factor.source_dataset} ('{top_factor.name}'). "
            f"Geographic applicability: {geo_fit} ({top_factor.geography} proxy for {target_geography})."
        )

        return ProxyResolutionResult(
            resolved=is_auto_acceptable,
            factor_id=top_factor.record_id,
            factor_name=top_factor.name,
            factor_value=top_factor.factor_value,
            factor_unit=top_factor.factor_unit,
            factor_origin="BENCHMARK_PROXY",
            source_type="BENCHMARK_PROXY",
            source_classification="PROXY" if geo_fit != "EXACT" else "SECONDARY",
            source_dataset=top_factor.source_dataset,
            source_reference=f"{top_factor.source_dataset} Record {top_factor.record_id}",
            geographic_applicability=geo_fit,
            gas_basis=top_factor.gas_basis,
            confidence="MEDIUM",
            estimation_method=f"Authoritative Benchmark Proxy ({geo_fit})",
            rationale=assumption,
            evidence=f"Record {top_factor.record_id}: {top_factor.factor_value} {top_factor.factor_unit}",
            assumptions=[assumption],
            resolution_status="RESOLVED" if is_auto_acceptable else "REVIEW_REQUIRED",
            action_needed="None" if is_auto_acceptable else f"Review and confirm benchmark proxy '{top_factor.name}'",
            provenance=f"Staged {top_factor.source_dataset} ({geo_fit})",
            calculation_eligibility="PROVISIONAL",
            candidates=candidate_list
        )

    def _search_external_authoritative_sources(
        self,
        product_name: str,
        activity_name: str,
        target_unit: str,
        target_geography: str
    ) -> Optional[ProxyResolutionResult]:
        """
        Queries external live search (e.g. Tavily) if configured.
        Strict rule: If the provider is unconfigured or mocked, do NOT pretend search occurred.
        """
        if self.tavily._is_mocked():
            # Honest reporting: external search is unconfigured in development environment
            return None

        try:
            query = f"emission factor '{activity_name}' '{product_name}' {target_geography} kg CO2e / {target_unit}"
            results = self.tavily.search(query=query, max_results=3)
            if results and len(results) > 0:
                first = results[0]
                # In live environment with valid Tavily result, extract evidence
                return ProxyResolutionResult(
                    resolved=False, # Requires validation before auto-accepting
                    resolution_status="REVIEW_REQUIRED",
                    source_type="EXTERNAL_SEARCH",
                    source_classification="PROXY",
                    evidence=f"{first.title} ({first.url})",
                    rationale=first.content[:200]
                )
        except Exception as e:
            logger.warning(f"External search query failed: {e}")
        return None

    def _estimate_proxy_factor(
        self,
        product_name: str,
        activity_name: str,
        stage_name: str,
        unit: str,
        quantity: Optional[float],
        functional_unit: str,
        system_boundary: str,
        target_geography: str,
        staged_rejection_reason: Optional[str]
    ) -> Optional[ProxyResolutionResult]:
        """
        Invokes Gemini AI Proxy to estimate a physically defensible emission factor
        with structured rationale, explicit assumptions, and dimensional unit validation.
        """
        req_dim = get_physical_dimension(unit)
        expected_unit_example = f"kg CO2e / {unit}"

        prompt = f"""
You are an expert Environmental Life Cycle Assessment (LCA) and Product Carbon Footprint (PCF) scientist.
Estimate an authoritative, defensible greenhouse gas emission factor for the following unresolved lifecycle activity according to GHG Protocol Product Standard and ISO 14067.

Product Name: {product_name}
Functional Unit: {functional_unit}
System Boundary: {system_boundary}
Lifecycle Stage: {stage_name}
Activity Name: {activity_name}
Target Geography: {target_geography}
Activity Physical Quantity: {quantity if quantity is not None else 'Unspecified'} {unit}
Required Physical Dimension: {req_dim}
Required Factor Denominator: {unit} (Unit MUST be in format 'kg CO2e / {unit}')

Why staged database matching failed:
{staged_rejection_reason or 'No compatible exact benchmark found in national tables.'}

CRITICAL INSTRUCTIONS:
1. Provide a realistic, positive float value for `factor_value` (e.g. 0.05, 1.84, 0.28).
2. `factor_unit` MUST be '{expected_unit_example}'.
3. `gas_basis` MUST be 'CO2e' (100-year GWP).
4. Provide a genuine, authoritative methodology or benchmark source in `source_name` (e.g., 'IPCC 2019 Refinement to Guidelines', 'Ecoinvent 3.9 Benchmark Proxy', 'DEFRA / EPA Equivalent Benchmark').
5. Detail the `estimation_method` (e.g. 'Physical stoichiometric conversion', 'Cross-sector material benchmark proxy', 'Equivalent process average').
6. Provide a concise `rationale` explaining why this estimated value is representative and physically defensible.
7. Include at least 2 explicit modeling assumptions in `assumptions`.
8. State the `uncertainty_confidence` ('HIGH', 'MEDIUM', or 'LOW').
"""

        try:
            estimate = self.llm.generate_structured(prompt, AIProxyFactorEstimate)

            # Defensive validation:
            if not estimate or estimate.factor_value is None or estimate.factor_value <= 0:
                logger.warning(f"AI Proxy returned non-positive value for '{activity_name}': {estimate}")
                return None

            # Validate unit compatibility:
            f_unit = estimate.factor_unit or expected_unit_example
            f_denom = f_unit.split("/")[-1].strip() if "/" in f_unit else f_unit
            valid_conv, mult, _ = get_conversion_multiplier(unit, f_denom)
            if not valid_conv or mult <= 0:
                logger.warning(f"AI Proxy unit mismatch: {f_unit} incompatible with activity unit {unit}")
                return None

            # Normalized factor value adjusted by multiplier if needed
            normalized_val = estimate.factor_value * mult
            clean_unit = f"kg CO2e / {unit}"
            factor_id = f"ai_proxy_{re.sub(r'[^a-zA-Z0-9_]', '_', activity_name.lower())[:30]}"

            provenance_text = (
                f"AI Proxy Estimated Factor via {estimate.source_name}. "
                f"Methodology: {estimate.estimation_method}. Confidence: {estimate.uncertainty_confidence}."
            )

            return ProxyResolutionResult(
                resolved=True,
                factor_id=factor_id,
                factor_name=f"AI Proxy Estimate: {activity_name}",
                factor_value=round(normalized_val, 6),
                factor_unit=clean_unit,
                factor_origin="AI_ESTIMATED",
                source_type="AI_ESTIMATED",
                source_classification="PROXY",
                source_dataset=estimate.source_name,
                source_reference=f"{estimate.source_name} ({estimate.source_reference})",
                geographic_applicability=estimate.geographic_fit or "GLOBAL_PROXY",
                gas_basis="CO2e",
                confidence=estimate.uncertainty_confidence or "MEDIUM",
                estimation_method=estimate.estimation_method,
                rationale=estimate.rationale,
                evidence=f"{estimate.source_name}: {round(normalized_val, 4)} {clean_unit}",
                assumptions=estimate.assumptions or [f"Physical proxy estimation based on {estimate.source_name}"],
                resolution_status="RESOLVED",
                action_needed="None (Estimated factor applied under proxy policy)",
                provenance=provenance_text,
                calculation_eligibility="PROVISIONAL"
            )

        except GeminiServiceError as e:
            logger.warning(f"Gemini AI Proxy service unavailable for '{activity_name}': {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error in AI Proxy estimation for '{activity_name}': {e}")
            return None
