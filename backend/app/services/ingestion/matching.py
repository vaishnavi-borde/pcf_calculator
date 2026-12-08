import re
from typing import List, Optional, Tuple, Dict, Set
from app.services.lifecycle.models import ActivityDataRequirement
from app.services.ingestion.models import (
    NormalizedEmissionFactor,
    FactorCandidate,
    FactorMatchResult
)
from app.services.ingestion.units import (
    get_physical_dimension,
    get_conversion_multiplier
)

ACTIVITY_ALIASES: Dict[str, List[str]] = {
    "steel": ["steel", "acier", "iron", "fer"],
    "metal": ["metal", "metallic", "metals", "metaux"],
    "wood": ["wood", "timber", "bois", "sawmilling", "forestry"],
    "aluminum": ["aluminum", "aluminium", "bauxite"],
    "electricity": ["electricity", "electricite", "grid", "power", "mwh", "kwh", "generation", "energy", "elec"],
    "energy": ["energy", "electricity", "grid", "power", "kwh", "generation"],
    "transport": ["transport", "freight", "truck", "fret", "vehicle", "haulage", "distance"],
    "petrol": ["petrol", "gasoline", "fuel", "carburant"],
    "diesel": ["diesel", "gasoil", "derv"],
    "fuel": ["fuel", "diesel", "gasoline", "petrol", "combustion"],
    "plastic": ["plastic", "pet", "hdpe", "polymer", "resin", "plastique"],
    "copper": ["copper", "cuivre", "motor"],
    "silicon": ["silicon", "semiconductor", "wafer", "cleanroom", "electronic"],
    "battery": ["battery", "lithium", "cell"],
    "cotton": ["cotton", "fiber", "textile", "yarn"],
    "water": ["water", "eau"],
    "glue": ["glue", "adhesive", "colle"],
}

# Product forms that represent fundamentally different processes and geometries
PRODUCT_FORMS: Dict[str, Set[str]] = {
    "structural": {"structural", "beam", "section", "sections", "rebar", "reinforcing", "plate", "plates", "poutre", "profile", "framing", "heavy", "girder", "joist", "column"},
    "can_packaging": {"can", "cans", "canister", "packaging", "emballage", "boite", "canning", "tinplate"},
    "sheet_coil": {"sheet", "coil", "strip", "tôle", "tole", "thin"},
    "wire_rod": {"wire", "rod", "fil", "cable"},
    "casting_forging": {"cast", "casting", "forging", "foundry"}
}

NON_DOMAIN_TOKENS: Set[str] = {
    "production", "material", "use", "primary", "secondary", "consumption",
    "generation", "supply", "total", "weight", "volume", "amount", "unit",
    "emission", "emissions", "process", "activity", "purchased", "input", "output", "raw",
    "extraction", "mining", "mineral"
}

def extract_normalized_tokens(text: str) -> set:
    if not text:
        return set()
    raw = re.findall(r'\b[a-zA-Z0-9_\-]{3,}\b', text.lower())
    tokens = set()
    for w in raw:
        tokens.add(w)
        if w.endswith('s') and len(w) > 3 and not w.endswith('ss'):
            tokens.add(w[:-1])
    return tokens

def detect_product_form(tokens: set) -> Optional[str]:
    for form_key, form_tokens in PRODUCT_FORMS.items():
        if tokens.intersection(form_tokens):
            return form_key
    return None

def canonicalize_product_form(form_input: Optional[str], fallback_tokens: Optional[set] = None) -> Optional[str]:
    if form_input:
        clean = form_input.strip().lower()
        if clean:
            if clean in PRODUCT_FORMS:
                return clean
            tokens = extract_normalized_tokens(clean)
            detected = detect_product_form(tokens)
            if detected:
                return detected
            return clean
    if fallback_tokens:
        return detect_product_form(fallback_tokens)
    return None

class FactorMatchingEngine:
    def __init__(self, factors: Optional[List[NormalizedEmissionFactor]] = None):
        self.factors = factors or []
        self._by_dim: Dict[str, List[tuple]] = {}
        self._token_index: Dict[str, Dict[str, Set[int]]] = {}
        self._indexed_factors_id: int = 0
        self._indexed_len: int = -1
        self._rebuild_index()

    def set_factors(self, factors: List[NormalizedEmissionFactor]):
        self.factors = factors
        self._rebuild_index()

    def _rebuild_index(self):
        self._by_dim = {}
        self._token_index = {}
        for factor in self.factors:
            if factor.validation_status == "REJECTED":
                continue
            dim = factor.physical_dimension or ""
            factor_denom = factor.factor_unit.split("/")[-1].strip() if "/" in factor.factor_unit else factor.factor_unit
            factor_text = f"{factor.name} {factor.description or ''} {factor.category}".lower()
            factor_tokens = frozenset(extract_normalized_tokens(factor_text))
            factor_name_tokens = frozenset(extract_normalized_tokens(factor.name))
            factor_form = detect_product_form(factor_tokens)
            factor_cat_lower = factor.category.lower()
            factor_scope_lower = (factor.lifecycle_scope or "").lower()

            bucket = self._by_dim.setdefault(dim, [])
            idx = len(bucket)
            bucket.append((
                factor,
                factor_denom,
                factor_text,
                factor_tokens,
                factor_name_tokens,
                factor_form,
                factor_cat_lower,
                factor_scope_lower,
            ))

            dim_tok_idx = self._token_index.setdefault(dim, {})
            for tok in factor_tokens:
                s = dim_tok_idx.get(tok)
                if s is None:
                    dim_tok_idx[tok] = {idx}
                else:
                    s.add(idx)

        self._indexed_factors_id = id(self.factors)
        self._indexed_len = len(self.factors)

    def _ensure_index(self):
        if self._indexed_factors_id != id(self.factors) or self._indexed_len != len(self.factors):
            self._rebuild_index()

    def match_requirement(
        self,
        requirement: ActivityDataRequirement,
        target_geography: Optional[str] = None,
        target_boundary: Optional[str] = None,
        target_vintage: Optional[int] = None,
        target_subregion: Optional[str] = None,
        target_accounting_basis: Optional[str] = None
    ) -> FactorMatchResult:
        self._ensure_index()
        # Override with requirement metadata if provided
        geography = target_geography or requirement.geography
        boundary = target_boundary or requirement.lifecycle_boundary
        subregion = target_subregion or requirement.subregion
        accounting_basis = target_accounting_basis or requirement.accounting_basis
        vintage = target_vintage or getattr(requirement, "vintage_year", None)
        
        req_dim = get_physical_dimension(requirement.unit)
        if not req_dim or req_dim in ["unknown", "invalid_unit"]:
            return FactorMatchResult(
                status="NEEDS_FACTOR",
                requirement_id=requirement.id,
                requirement_label=requirement.label,
                requirement_unit=requirement.unit,
                rejection_reason=f"Requirement unit '{requirement.unit}' has unknown or invalid physical dimension: {req_dim}",
                audit_explanation="Physical dimension validation failed. No mathematical conversion path exists."
            )
            
        req_tokens = extract_normalized_tokens(requirement.label)
        req_form = canonicalize_product_form(requirement.product_form, req_tokens)

        # Safeguard: Unspecified mixed materials cannot be assigned authoritative emission factors
        if "mixed" in req_tokens and any(m in req_tokens for m in ["material", "materials", "unspecified", "input"]):
            return FactorMatchResult(
                status="NEEDS_FACTOR",
                requirement_id=requirement.id,
                requirement_label=requirement.label,
                requirement_unit=requirement.unit,
                rejection_reason="Mixed or unspecified materials cannot be assigned an authoritative emission factor. The bill-of-materials must be split into specific identifiable materials (e.g. steel, aluminum, plastic, copper).",
                audit_explanation="GHG Protocol and ISO 14067 require product-specific material activity data. Aggregated mixed materials without composition ratios are ineligible for validated PCF calculation."
            )
        
        # Determine relevant aliases
        expanded_keywords = set(req_tokens)
        for token in req_tokens:
            for key, aliases in ACTIVITY_ALIASES.items():
                if token in aliases or token == key:
                    for a in aliases:
                        expanded_keywords.update(extract_normalized_tokens(a))

        # Core domain tokens (excluding generic lifecycle words)
        core_domain_tokens = req_tokens - NON_DOMAIN_TOKENS
        expanded_core_domain = set(core_domain_tokens)
        for token in core_domain_tokens:
            for key, aliases in ACTIVITY_ALIASES.items():
                if token in aliases or token == key:
                    for a in aliases:
                        expanded_core_domain.update(extract_normalized_tokens(a))

        # Energy dimension expansion: Process/manufacturing energy in kWh maps to grid electricity unless specific fuel is requested
        req_is_thermal = any(t in req_tokens for t in ["diesel", "petrol", "gas", "coal", "fuel", "gasoil", "oil", "steam", "heat", "combustion", "furnace"])
        if req_dim == "energy" and not req_is_thermal:
            expanded_keywords.update(["electricity", "grid", "power", "generation"])
            expanded_core_domain.update(["electricity", "grid", "power", "generation"])
                        
        candidates: List[FactorCandidate] = []
        bucket = self._by_dim.get(req_dim, [])
        dim_tok_idx = self._token_index.get(req_dim, {})
        lookup_tokens = expanded_core_domain if core_domain_tokens else expanded_keywords
        candidate_indices: Set[int] = set()
        for tok in lookup_tokens:
            matched_ids = dim_tok_idx.get(tok)
            if matched_ids:
                candidate_indices.update(matched_ids)

        conv_cache: Dict[str, Tuple[bool, float, str]] = {}

        for idx in candidate_indices:
            (
                factor,
                factor_denom,
                factor_text,
                factor_tokens,
                factor_name_tokens,
                factor_form,
                factor_cat,
                factor_scope,
            ) = bucket[idx]

            # Documented conversion path check (cached per denominator unit)
            conv_res = conv_cache.get(factor_denom)
            if conv_res is None:
                conv_res = get_conversion_multiplier(requirement.unit, factor_denom)
                conv_cache[factor_denom] = conv_res
            valid_conv, mult, formula = conv_res
            if not valid_conv or mult <= 0:
                continue

            reasons: List[str] = []
            flags: List[str] = []

            domain_matches = lookup_tokens.intersection(factor_tokens)
            if not domain_matches:
                continue

            matching_keywords = expanded_keywords.intersection(factor_tokens)
            base_score = (len(domain_matches) * 2 + len(matching_keywords)) / max(len(req_tokens) + 2, 1)
            score = min(base_score * 0.35, 0.35)
            
            # Primary exact token in factor name bonus
            primary_matches = req_tokens.intersection(factor_name_tokens)
            if primary_matches:
                score += 0.15 * (len(primary_matches) / len(req_tokens))
                reasons.append(f"Domain alignment on core keywords: {list(primary_matches)}")
                
            # 5. Product Form & Geometry Safeguard (e.g. Structural Steel vs Steel Cans)
            if req_form and factor_form:
                if req_form != factor_form:
                    score -= 0.60
                    flags.append(f"Product form mismatch: requirement specifies '{req_form}', but factor represents '{factor_form}'.")
                else:
                    score += 0.15
                    reasons.append(f"Exact product form match: '{req_form}'")
            elif req_form and not factor_form:
                # If requirement specifies a specific form (e.g. structural), but factor is generic
                if "structural" in req_form and "can" in factor_tokens:
                    score -= 0.60
                    flags.append("Product form mismatch: structural steel profile cannot use packaging steel cans.")
                    
            # 5b. Material Identity Safeguard (e.g. Steel vs Aluminium vs Plastic vs Wood vs Mixed)
            req_is_steel = any(t in req_tokens for t in ["steel", "acier", "iron"])
            req_is_alu = any(t in req_tokens for t in ["aluminum", "aluminium", "bauxite"])
            req_is_plastic = any(t in req_tokens for t in ["plastic", "pet", "hdpe", "polymer", "resin"])
            req_is_wood = any(t in req_tokens for t in ["wood", "timber", "bois"])

            factor_is_steel = any(t in factor_name_tokens or t in factor_tokens for t in ["steel", "acier", "iron"])
            factor_is_alu = any(t in factor_name_tokens or t in factor_tokens for t in ["aluminum", "aluminium"])
            factor_is_plastic = any(t in factor_name_tokens or t in factor_tokens for t in ["plastic", "pet", "hdpe", "polymer"])
            factor_is_wood = any(t in factor_name_tokens or t in factor_tokens for t in ["wood", "timber", "bois"])
            factor_is_mixed = "mixed" in factor_name_tokens

            if req_is_steel and factor_is_alu and not factor_is_steel:
                score -= 0.60
                flags.append("Material mismatch: steel requested, but factor represents aluminium.")
            elif req_is_alu and factor_is_steel and not factor_is_alu:
                score -= 0.60
                flags.append("Material mismatch: aluminium requested, but factor represents steel.")
            elif req_is_steel and factor_is_mixed:
                score -= 0.35
                flags.append("Material mismatch: specific steel requested, but factor represents mixed materials.")
            elif req_is_steel and factor_is_plastic and not factor_is_steel:
                score -= 0.60
                flags.append("Material mismatch: steel requested, but factor represents plastic.")
            elif req_is_wood and (factor_is_steel or factor_is_alu or factor_is_plastic) and not factor_is_wood:
                score -= 0.60
                flags.append("Material mismatch: wood requested, but factor represents metal or plastic.")

            # 5c. Energy vs Material Safeguard (Energy must never match material production)
            req_is_energy = req_dim == "energy" or "energy" in req_tokens or "electricity" in req_tokens or "kwh" in req_tokens
            factor_is_material = factor.physical_dimension == "mass" or factor.activity_type == "material" or (factor.physical_dimension != "energy" and factor.activity_type not in ["electricity", "energy", "fuel", "heat"] and ("material" in factor.category.lower() or "use - metal" in factor_text or "use - plastic" in factor_text))
            if req_is_energy and factor_is_material:
                score -= 0.60
                flags.append("Activity type mismatch: energy consumption requested, but factor represents material production.")

            # 5d. Adhesive / Bonding Agent Safeguard (Adhesives must never match solid wood or biomass fuel)
            req_is_adhesive = any(t in req_tokens for t in ["adhesive", "glue", "resin", "colle", "binder", "epoxy"])
            factor_is_wood_solid = any(t in factor_text for t in ["biomass", "bioenergy", "wood log", "logs", "firewood", "combustion", "forestry", "sawmilling"]) or factor.activity_type == "fuel"
            factor_is_actual_adhesive = any(t in factor_name_tokens or t in factor_tokens for t in ["adhesive", "glue", "epoxy", "colle", "binder"])
            if req_is_adhesive and factor_is_wood_solid and not factor_is_actual_adhesive:
                score -= 0.70
                flags.append("Material mismatch: adhesive/glue requested, but factor represents solid wood or biomass fuel.")

            # 5e. Coating & Finish Safeguard (Surface coatings must never match food & drink production)
            req_is_coating = any(t in req_tokens for t in ["varnish", "coating", "finish", "finishing", "paint", "lacquer", "stain"])
            factor_is_food_drink = any(t in factor.category.lower() or t in factor_text for t in ["food and drink", "food & drink", "beverage", "dairy", "meat", "grain", "agriculture", "distillery", "brewery", "animal", "feed"])
            factor_is_actual_coating = any(t in factor_name_tokens or t in factor_tokens for t in ["varnish", "paint", "coating", "lacquer", "solvent"])
            if req_is_coating and factor_is_food_drink and not factor_is_actual_coating:
                score -= 0.70
                flags.append("Sector mismatch: surface finish/coating requested, but factor represents food & drink production.")

            # 5f. Semiconductor / Silicon Wafer Safeguard (Semiconductor wafers must never match confectionery/bakery wafer biscuits)
            req_is_silicon = any(t in req_tokens for t in ["silicon", "semiconductor", "wafer", "microchip", "silicium", "die", "integrated circuit"])
            factor_is_food_bakery = any(t in factor.category.lower() or t in factor_text for t in ["food", "drink", "confectionery", "chocolate", "chocolat", "biscuit", "gâteau", "pâtisserie", "snack", "céréale", "sugar", "sucre", "agriculture", "dairy", "sweet"])
            factor_is_actual_semiconductor = any(t in factor_name_tokens or t in factor_tokens for t in ["semiconductor", "silicon", "silicium", "electronic", "metallurgical", "polysilicon", "ingot", "solar cell", "photovoltaic"])
            if req_is_silicon and factor_is_food_bakery and not factor_is_actual_semiconductor:
                score -= 1.00
                flags.append("Domain mismatch: semiconductor silicon wafer cannot match food/confectionery wafer biscuit.")

            # 5g. E-Waste Recycling Safeguard (E-waste recycling must never match primary material or virgin product production)
            req_is_ewaste_recycling = any(t in req_tokens for t in ["e-waste", "ewaste", "weee", "electronic waste"]) or (requirement.activity_type == "waste" and "recycl" in requirement.label.lower())
            factor_is_primary_prod = "primary material production" in factor_text or ("material use" in factor.category.lower() and "production" in factor_text) or "virgin" in factor_text
            factor_is_actual_waste_treat = any(t in factor.category.lower() or t in factor_text for t in ["waste disposal", "open-loop", "closed-loop", "recycling", "démantèlement", "treatment", "traitement"])
            if req_is_ewaste_recycling and factor_is_primary_prod and not factor_is_actual_waste_treat:
                score -= 0.80
                flags.append("Lifecycle stage conflict: e-waste recycling requested, but factor represents primary virgin material production.")

            # 6. Material Origin Safeguard (Primary vs Recycled)
            req_is_primary = "primary" in req_tokens or "virgin" in req_tokens or requirement.material_origin == "primary"
            req_is_recycled = "recycled" in req_tokens or "secondary" in req_tokens or requirement.material_origin == "recycled"
            
            factor_is_primary = "primary" in factor_tokens or "virgin" in factor_tokens or "new" in factor_name_tokens or "neuf" in factor_text
            factor_is_recycled = "recycled" in factor_tokens or "secondary" in factor_tokens or "scrap" in factor_tokens or "closed-loop" in factor_text or "open-loop" in factor_text or "recyclé" in factor_text
            
            if req_is_primary:
                if factor_is_recycled and not factor_is_primary:
                    score -= 0.40
                    flags.append("Material origin mismatch: primary material requested, but factor represents recycled/secondary material.")
                elif factor_is_primary:
                    score += 0.10
                    reasons.append("Exact material origin match: primary/virgin material production.")
            elif req_is_recycled:
                if factor_is_primary and not factor_is_recycled:
                    score -= 0.40
                    flags.append("Material origin mismatch: recycled material requested, but factor represents primary/virgin production.")
                elif factor_is_recycled:
                    score += 0.10
                    reasons.append("Exact material origin match: recycled material.")

            # 7. Fuel Formulation Safeguard (Pure Mineral Diesel vs Biofuel Blend)
            req_is_mineral = "mineral" in req_tokens or "100%" in requirement.label or (accounting_basis and "mineral" in accounting_basis.lower())
            req_is_bioblend = "biofuel" in req_tokens or "blend" in req_tokens or (accounting_basis and "blend" in accounting_basis.lower())
            
            factor_is_mineral = "100% mineral" in factor_text or "mineral diesel" in factor_text
            factor_is_bioblend = "biofuel blend" in factor_text or "average biofuel" in factor_text
            
            if req_is_mineral:
                if factor_is_mineral:
                    score += 0.20
                    reasons.append("Exact fuel formulation match: 100% pure mineral diesel.")
                elif factor_is_bioblend:
                    score -= 0.35
                    flags.append("Formulation mismatch: 100% mineral diesel requested, but factor reflects commercial average biofuel blend.")
            elif req_is_bioblend:
                if factor_is_bioblend:
                    score += 0.20
                    reasons.append("Exact fuel formulation match: commercial average biofuel blend.")
                elif factor_is_mineral:
                    score -= 0.35
                    flags.append("Formulation mismatch: average biofuel blend requested, but factor reflects 100% mineral diesel.")

            # 7b. Fuel Type Safeguard (Diesel vs Petrol vs Natural Gas)
            req_is_diesel = any(t in req_tokens for t in ["diesel", "gasoil", "derv"])
            req_is_petrol = any(t in req_tokens for t in ["petrol", "gasoline"])
            req_is_natgas = any(t in req_tokens for t in ["cng", "lng", "methane"]) or "natural gas" in requirement.label.lower()

            factor_is_diesel = "diesel" in factor_name_tokens or "gasoil" in factor_name_tokens or "derv" in factor_name_tokens
            factor_is_petrol = "petrol" in factor_name_tokens or "gasoline" in factor_name_tokens
            factor_is_natgas = "natural gas" in factor_text or "cng" in factor_name_tokens

            if req_is_diesel:
                if (factor_is_petrol or factor_is_natgas) and not factor_is_diesel:
                    score -= 0.60
                    flags.append("Fuel type mismatch: diesel requested, but factor represents petrol or gas.")
            elif req_is_petrol:
                if (factor_is_diesel or factor_is_natgas) and not factor_is_petrol:
                    score -= 0.60
                    flags.append("Fuel type mismatch: petrol/gasoline requested, but factor represents diesel or gas.")

            # 7c. Fuel vs Non-Fuel Material Safeguard
            req_is_fuel = any(t in req_tokens for t in ["fuel", "diesel", "petrol", "gasoline", "gasoil", "combustion", "cng", "lng", "coal", "lignite"]) or "natural gas" in requirement.label.lower() or requirement.activity_type == "fuel"
            factor_is_fuel = factor.category.lower() in ["fuels", "solid fuels", "liquid fuels", "gaseous fuels"] or factor.activity_type == "fuel"
            if not req_is_fuel and factor_is_fuel:
                score -= 0.60
                flags.append("Activity type mismatch: non-fuel material requested, but factor represents combustion fuel.")

            # 8. Lifecycle Boundary & Scope Safeguard (Scope 1 Combustion vs Scope 3 WTT; Material Production vs Waste)
            is_wtt_factor = "wtt" in factor_cat or "well-to-tank" in factor_scope or "upstream" in factor_text
            is_combustion_factor = "scope 1" in factor_scope or "combustion" in factor_text
            
            # Waste disposal / End-of-Life check
            is_waste_factor = "waste disposal" in factor_cat or "end of life" in factor_cat or "end of life" in factor_scope or "disposal" in factor_name_tokens
            req_wants_waste = any(t in req_tokens for t in ["waste", "disposal", "landfill", "incineration", "e-waste", "scrap", "effluent"]) or (requirement.activity_type and requirement.activity_type.lower() == "waste")

            # Non-waste activities (energy, material supply, transport) must never match waste disposal factors
            if is_waste_factor and not req_wants_waste:
                score -= 0.60
                flags.append("Lifecycle boundary conflict: non-waste activity requested, but factor represents waste disposal / end-of-life.")
            elif not is_waste_factor and req_wants_waste:
                score -= 0.60
                flags.append(f"Lifecycle boundary conflict: waste disposal requested, but factor represents non-waste activity ({factor.activity_type or 'production/energy'}).")

            # Purchased Grid Electricity vs Direct Fuel Combustion Safeguard
            if req_dim == "energy" and not req_is_thermal:
                is_solid_or_liquid_fuel = factor_cat in ["fuels", "solid fuels", "liquid fuels"] or any(t in factor_name_tokens for t in ["coal", "lignite", "coke", "petrol", "diesel", "fuel oil"])
                if is_solid_or_liquid_fuel:
                    score -= 0.50
                    flags.append("Fuel combustion factor is not applicable for purchased manufacturing electricity.")
                elif "grid" in factor_tokens or factor_cat in ["uk electricity", "electricity / grid", "electricité"] or factor.activity_type == "electricity":
                    score += 0.20
                    reasons.append("Exact grid electricity consumption match.")

            boundary_match = "COMPATIBLE"
            effective_boundary = boundary or ("Scope 1" if "combustion" in req_tokens else ("WTT" if "wtt" in req_tokens else None))
            
            if effective_boundary:
                eb_lower = effective_boundary.lower()
                if "wtt" in eb_lower or "scope 3" in eb_lower or "upstream" in eb_lower:
                    if is_wtt_factor:
                        score += 0.20
                        boundary_match = "EXACT_SCOPE_3_WTT"
                        reasons.append("Exact lifecycle boundary match: Scope 3 well-to-tank fuel supply.")
                    elif is_combustion_factor:
                        score -= 0.50
                        boundary_match = "BOUNDARY_MISMATCH"
                        flags.append("Lifecycle boundary conflict: Scope 3 WTT requested, but factor represents Scope 1 direct combustion.")
                elif "combustion" in eb_lower or "scope 1" in eb_lower or "direct" in eb_lower:
                    if is_combustion_factor and not is_wtt_factor:
                        score += 0.20
                        boundary_match = "EXACT_SCOPE_1"
                        reasons.append("Exact lifecycle boundary match: Scope 1 direct combustion.")
                    elif is_wtt_factor:
                        score -= 0.50
                        boundary_match = "BOUNDARY_MISMATCH"
                        flags.append("Lifecycle boundary conflict: Scope 1 combustion requested, but factor represents Scope 3 upstream well-to-tank supply.")

            # If facility activity or electricity/energy is requested without WTT, WTT factors must not substitute direct activity
            req_wants_wtt = "wtt" in req_tokens or (effective_boundary and "wtt" in effective_boundary.lower())
            if is_wtt_factor and not req_wants_wtt:
                if effective_boundary and any(b in effective_boundary.lower() for b in ["scope 1", "scope 2", "combustion", "gate", "manufacturing"]):
                    score -= 0.50
                    flags.append("Lifecycle boundary conflict: facility activity requested, but factor represents Scope 3 upstream Well-to-Tank (WTT) supply.")
                elif req_dim == "energy":
                    score -= 0.50
                    flags.append("Scope boundary mismatch: electricity/energy consumption requested, but factor represents Scope 3 upstream Well-to-Tank (WTT) supply.")
            
            # Managed assets factor (Scope 3 Category 14) is not facility direct consumption
            if "managed assets" in factor_cat and "managed" not in req_tokens:
                score -= 0.30
                flags.append("Category mismatch: leased/managed assets factor is not applicable for direct facility activity.")

            # 9. Indian Grid Electricity Accounting Basis Safeguard (CEA Variants)
            if factor.source_dataset == "INDIA_CEA":
                eff_basis = (
                    f"{accounting_basis or ''} "
                    f"{requirement.label or ''} "
                    f"{requirement.description or ''}"
                ).lower()
                is_excl_imports = "excl. imports" in factor_text or "excluding imports" in factor_text or "excluding cross-border imports" in factor_text
                is_incl_imports = ("incl. imports" in factor_text or "including imports" in factor_text) and not is_excl_imports
                
                has_res_negation = "without res" in factor_text or "excl. res" in factor_text or "excluding res" in factor_text
                is_res = ("incl. res" in factor_text or "including res" in factor_text or "renewable" in factor_text or ("res" in factor_tokens and not has_res_negation)) and not has_res_negation

                # Project baseline CDM margins separation
                is_cdm_margin = "margin" in factor_text
                req_wants_margin = "margin" in eff_basis
                if is_cdm_margin and not req_wants_margin:
                    score -= 0.30
                    flags.append("CDM project margin factor is not suitable for corporate grid consumption accounting.")
                elif not is_cdm_margin and not req_wants_margin:
                    score += 0.15
                    reasons.append("Consumer grid consumption mix (Weighted Average).")

                req_has_res_negation = "without res" in eff_basis or "excl. res" in eff_basis or "excluding res" in eff_basis or "excl res" in eff_basis or "thermal" in eff_basis
                req_wants_res = ("renewable" in eff_basis or "incl. res" in eff_basis or "including res" in eff_basis or ("res" in eff_basis and not req_has_res_negation)) and not req_has_res_negation
                req_wants_no_res = req_has_res_negation

                req_wants_excl = ("excl" in eff_basis or "without" in eff_basis) and "import" in eff_basis
                req_wants_incl = ("incl" in eff_basis or "with" in eff_basis) and "import" in eff_basis and not req_wants_excl

                has_accounting_spec = req_wants_res or req_wants_no_res or req_wants_excl or req_wants_incl

                if has_accounting_spec:
                    # Evaluate RES dimension
                    if req_wants_res:
                        if is_res:
                            score += 0.25
                            reasons.append("Exact grid accounting match: grid generation including renewable energy (RES).")
                        else:
                            score -= 0.35
                            flags.append("Accounting variant mismatch: requested renewable energy (RES) inclusion, but factor excludes RES.")
                    elif req_wants_no_res:
                        if not is_res:
                            score += 0.20
                            reasons.append("Conventional thermal grid basis (excluding RES).")
                        else:
                            score -= 0.35
                            flags.append("Accounting variant mismatch: thermal basis requested, but factor includes RES.")
                    else:
                        if not is_res:
                            score += 0.10
                            reasons.append("Conventional thermal grid basis (excluding RES).")
                        else:
                            score -= 0.25
                            flags.append("Accounting variant mismatch: thermal basis requested, but factor includes RES.")

                    # Evaluate Imports dimension
                    if req_wants_excl:
                        if is_excl_imports:
                            score += 0.20
                            reasons.append("Exact grid accounting match: excluding cross-border imports.")
                        elif is_incl_imports:
                            score -= 0.30
                            flags.append("Accounting variant mismatch: requested excluding imports, but factor includes imports.")
                    elif req_wants_incl:
                        if is_incl_imports:
                            score += 0.20
                            reasons.append("Exact grid accounting match: including cross-border imports.")
                        elif is_excl_imports:
                            score -= 0.30
                            flags.append("Accounting variant mismatch: requested including imports, but factor excludes imports.")

            # 10. Gas Accounting Basis (CO2e vs CO2)
            gas_match = "EXACT_CO2e"
            if factor.gas_basis == "CO2e":
                score += 0.10
                reasons.append("Comprehensive carbon footprint basis: CO2-equivalent (CO2e).")
            elif factor.gas_basis == "CO2":
                gas_match = "PORTION_CO2"
                reasons.append("Greenhouse gas basis: CO2-only (excludes CH4 and N2O).")
                if "co2e" in requirement.label.lower():
                    score -= 0.10
                    flags.append("Partial gas coverage: CO2-only factor cannot fully represent required CO2e.")

            # 11. Geographic and Subregion Fit
            geo_fit = "PROXY"
            if geography:
                target_g = geography.upper()
                factor_g = factor.geography.upper()
                if factor_g == target_g:
                    geo_fit = "EXACT"
                    score += 0.20
                    reasons.append(f"Geographic match: exact country '{target_g}'")
                    # Subregion check
                    if subregion:
                        if subregion.lower() in factor_text:
                            score += 0.15
                            reasons.append(f"Subregion match: '{subregion}'")
                        else:
                            score -= 0.25
                            flags.append(f"Subregion mismatch: requested '{subregion}' does not match factor.")
                elif (target_g in ["GB", "FR", "DE"] and factor_g in ["EU", "EUROPE"]):
                    geo_fit = "REGIONAL"
                    score += 0.10
                    reasons.append(f"Geographic match: regional proxy '{factor_g}' for '{target_g}'")
                elif factor_g in ["GLO", "GLOBAL"]:
                    geo_fit = "GLOBAL"
                    score += 0.05
                    reasons.append("Geographic match: global average factor")
                else:
                    geo_fit = "PROXY"
                    score -= 0.30
                    flags.append(f"Geographic mismatch: requirement is for '{target_g}', but factor is from '{factor_g}'.")
            else:
                geo_fit = "GLOBAL"
                score += 0.05
                
            # 12. Temporal Vintage Fit
            temp_fit = "DATED"
            if factor.vintage_year:
                if vintage:
                    year_diff = abs(factor.vintage_year - vintage)
                    if year_diff == 0:
                        temp_fit = "CURRENT"
                        score += 0.20
                        reasons.append(f"Temporal vintage match: exact year {vintage}")
                    elif year_diff <= 2:
                        temp_fit = "RECENT"
                        score += 0.05
                    else:
                        temp_fit = "DATED"
                        score -= 0.15
                        flags.append(f"Temporal mismatch: factor vintage {factor.vintage_year} differs from target {vintage}")
                else:
                    if factor.vintage_year >= 2024:
                        temp_fit = "CURRENT"
                        score += 0.10
                    elif factor.vintage_year >= 2020:
                        temp_fit = "RECENT"
                        score += 0.05
                    else:
                        temp_fit = "DATED"
                        score -= 0.05
                        
            # 13. Data Quality Validation Status Preference
            if factor.validation_status == "VALIDATED":
                score += 0.10
                reasons.append("Quality status: fully validated factor.")
            elif factor.validation_status == "REVIEW_REQUIRED":
                score -= 0.10
                flags.append("Quality status: factor is tagged REVIEW_REQUIRED (e.g. archived or legacy record).")

            rec_type = "PREFERRED" if score >= 0.70 else ("ACCEPTABLE" if score >= 0.55 else "PROXY_REVIEW")
            final_score = round(max(min(score, 1.0), 0.0), 3)
            raw_val = round(max(score, 0.0), 3)
            
            # If critical incompatibility flags exist, disqualify from high recommendation
            if flags and final_score >= 0.65:
                rec_type = "PROXY_REVIEW"
                
            candidates.append(FactorCandidate(
                factor=factor,
                match_score=final_score,
                dimension_compatible=True,
                conversion_multiplier=mult,
                conversion_formula=formula,
                geographic_fit=geo_fit,
                temporal_fit=temp_fit,
                recommendation=rec_type,
                compatibility_reasons=reasons,
                incompatibility_flags=flags,
                gas_basis_match=gas_match,
                boundary_fit=boundary_match,
                raw_score=raw_val
            ))
            
        # Sort candidates descending by raw score and match score
        candidates.sort(key=lambda c: (c.raw_score, c.match_score), reverse=True)
        
        # Minimum threshold to be considered compatible
        valid_candidates = [c for c in candidates if c.match_score >= 0.55 and not c.incompatibility_flags]
        
        if not valid_candidates:
            reason = f"No validated candidate factor met minimum score threshold (score >= 0.55) or domain compatibility for '{requirement.label}'."
            if candidates and candidates[0].incompatibility_flags:
                reason += f" Closest candidate rejected due to: {'; '.join(candidates[0].incompatibility_flags)}"
            return FactorMatchResult(
                status="NEEDS_FACTOR",
                requirement_id=requirement.id,
                requirement_label=requirement.label,
                requirement_unit=requirement.unit,
                candidates=candidates[:3],
                rejection_reason=reason,
                audit_explanation="Strict compatibility safeguards prevented matching mismatched product forms, scopes, or units."
            )
            
        top = valid_candidates[0]
        
        # Ambiguity check: multiple valid candidates with comparable scores
        if len(valid_candidates) > 1 and (top.raw_score - valid_candidates[1].raw_score) < 0.08 and valid_candidates[1].match_score >= 0.65:
            c1, c2 = valid_candidates[0].factor, valid_candidates[1].factor
            reason = "Multiple plausible candidates exist with comparable confidence scores. Review required."
            
            c1_scope_text = f"{c1.name} {c1.category} {c1.lifecycle_scope or ''}".lower()
            c2_scope_text = f"{c2.name} {c2.category} {c2.lifecycle_scope or ''}".lower()
            c1_is_wtt = "wtt" in c1_scope_text or "well-to-tank" in c1_scope_text
            c2_is_wtt = "wtt" in c2_scope_text or "well-to-tank" in c2_scope_text

            # Specific ambiguity diagnosis
            if c1.source_dataset == "INDIA_CEA" and c2.source_dataset == "INDIA_CEA":
                reason = "Multiple plausible candidates exist with comparable confidence scores. Ambiguous grid accounting basis: Multiple India CEA variants exist differing by renewable energy (RES) inclusion and cross-border import accounting. Review required to select accounting methodology."
            elif c1_is_wtt != c2_is_wtt:
                reason = "Multiple plausible candidates exist with comparable confidence scores. Ambiguous system boundary: Both Scope 1 direct combustion and Scope 3 upstream Well-to-Tank (WTT) factors are available. Review required to select boundary."
            elif ("biofuel" in c1.name.lower() and "mineral" in c2.name.lower()) or ("mineral" in c1.name.lower() and "biofuel" in c2.name.lower()):
                reason = "Multiple plausible candidates exist with comparable confidence scores. Ambiguous fuel blend: 100% mineral diesel and commercial average biofuel blend factors coexist. Review required to select blend formulation."
            elif (("primary" in c1.name.lower() or "neuf" in (c1.description or "").lower()) and ("recycled" in c2.name.lower() or "closed-loop" in c2.name.lower())) or \
                 (("primary" in c2.name.lower() or "neuf" in (c2.description or "").lower()) and ("recycled" in c1.name.lower() or "closed-loop" in c1.name.lower())):
                reason = "Multiple plausible candidates exist with comparable confidence scores. Ambiguous material origin: Both primary/virgin and recycled/secondary factors are available. Review required to select material origin."
            elif c1.vintage_year != c2.vintage_year:
                reason = f"Multiple plausible candidates exist with comparable confidence scores. Multiple vintages available ({c1.vintage_year} vs {c2.vintage_year}). Review required to confirm temporal alignment."
            elif c1.activity_type == "transport" or "transport" in c1_scope_text or "freight" in c1_scope_text or "van" in c1_scope_text:
                reason = "Multiple plausible transport modes or vehicle types exist. Review required to select the specific transport mode (e.g. diesel van, electric van, articulated HGV, freight rail)."
            elif c1.activity_type == "electricity" or "electricity" in c1_scope_text:
                reason = "Multiple plausible electricity factors exist. Review required to confirm grid accounting method or supplier."
                
            return FactorMatchResult(
                status="REVIEW_REQUIRED",
                requirement_id=requirement.id,
                requirement_label=requirement.label,
                requirement_unit=requirement.unit,
                selected_candidate=None,
                candidates=valid_candidates[:5],
                rejection_reason=reason,
                audit_explanation="Safeguard held selection: user confirmation required before committing accounting variant."
            )
            
        # Top candidate is distinct and meets threshold
        audit_exp = f"Approved match based on compatible physical dimension ({req_dim}), documented conversion path ({top.conversion_formula}), exact domain semantics, and verified lifecycle boundaries."
        if top.compatibility_reasons:
            audit_exp += " Evidence: " + "; ".join(top.compatibility_reasons)
            
        return FactorMatchResult(
            status="MATCHED",
            requirement_id=requirement.id,
            requirement_label=requirement.label,
            requirement_unit=requirement.unit,
            selected_candidate=top,
            candidates=valid_candidates[:5],
            audit_explanation=audit_exp
        )
