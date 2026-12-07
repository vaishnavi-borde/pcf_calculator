from typing import Dict, Any
from app.services.workflow.state import PCFState, ProductIdentification, LifecycleGeneration, DataGapAnalysis
from app.services.llm.gemini import GeminiAdapter
from app.services.calculation.engine import CalculationEngine, ActivityData, EmissionFactorData

llm = GeminiAdapter()
calc_engine = CalculationEngine()

def identify_product(state: PCFState) -> Dict[str, Any]:
    # Skip if state is already beyond product identification
    if state.get('status') in ['LIFECYCLE', 'DATA_COLLECTION', 'RETRIEVAL', 'CALCULATION', 'REPORTING', 'CALCULATED', 'DEMO_CALCULATED']:
        return {}

    # Skip if we already successfully identified the product AND it is fully resolved
    classification = state.get('product_classification', {})
    if state.get('product_name') and state.get('product_name') != "Mocked String (Fallback)":
        if classification.get('resolution', 'IDENTIFIED') == 'IDENTIFIED':
            return {}

    original_input = state.get('original_product_input', '')
    if not original_input and state['messages']:
        original_input = state['messages'][0]['content']
        
    clarification_history = state.get('clarification_history', [])
    context_str = "\n".join(clarification_history)

    prompt = f"Extract boundary details from: {state['messages']}"
    res = None
    try:
        res = llm.generate_structured(prompt, ProductIdentification)
    except Exception:
        res = None
    
    from app.services.lifecycle.planner import LifecyclePlanner
    planner = LifecyclePlanner(llm)
    
    classification = planner.classify_product(original_input, context=context_str)
    
    resolved_name = classification.product_name.title() if classification.product_name and classification.product_name != "Mocked String (Fallback)" else original_input.title()
    
    if classification.resolution in ["AMBIGUOUS", "UNKNOWN"]:
        return {
            "product_name": original_input.title(),
            "product_classification": classification.model_dump(),
            "status": "CLARIFICATION_REQUIRED"
        }
        
    return {
        "product_name": resolved_name,
        "product_classification": classification.model_dump(),
        "functional_unit": res.functional_unit if res else "1 unit",
        "system_boundary": res.system_boundary if res else "Cradle-to-Gate",
        "status": "SET_BOUNDARY"
    }

from app.services.lifecycle.planner import LifecyclePlanner

planner = LifecyclePlanner(llm)

def generate_lifecycle(state: PCFState) -> Dict[str, Any]:
    # Skip if state is already beyond lifecycle generation
    if state.get('status') in ['DATA_COLLECTION', 'RETRIEVAL', 'CALCULATION', 'REPORTING', 'CALCULATED', 'DEMO_CALCULATED']:
        return {}

    # Skip if we already have a lifecycle plan
    if state.get('lifecycle_plan'):
        return {}

    product_name = state.get('product_name', 'Unknown Product')
    functional_unit = state.get('functional_unit', '1 unit')
    system_boundary = state.get('system_boundary', 'Cradle-to-Gate')
    
    classification_dict = state.get('product_classification')
    if not classification_dict:
        # Fallback just in case
        classification = planner.classify_product(product_name)
    else:
        from app.services.lifecycle.models import ProductClassification
        classification = ProductClassification(**classification_dict)
        
    try:
        plan = planner.generate_plan(classification, functional_unit, system_boundary)
        
        # Store legacy lifecycle_stages for compatibility with any older code expecting strings
        stages_str = [stage.name for stage in plan.stages]
        
        return {
            "product_classification": classification.model_dump(),
            "lifecycle_plan": plan.model_dump(),
            "lifecycle_stages": stages_str,
            "status": "DATA_COLLECTION"
        }
    except ValueError as e:
        return {
            "product_classification": classification.model_dump(),
            "errors": [str(e)],
            "status": "LIFECYCLE_REVIEW_REQUIRED"
        }

def collect_data(state: PCFState) -> Dict[str, Any]:
    if state.get('status') in ['RETRIEVAL', 'CALCULATION', 'REPORTING', 'CALCULATED', 'DEMO_CALCULATED']:
        return {}
    if not state.get('primary_data') and not state.get('use_secondary_fallback'):
        return {"status": "DATA_COLLECTION"}
    
    return {
        "status": "RETRIEVAL"
    }

def retrieve_factors(state: PCFState) -> Dict[str, Any]:
    from app.api.factors import get_staged_engine
    from app.services.lifecycle.models import ActivityDataRequirement
    from app.services.ingestion.units import get_conversion_multiplier
    from app.core.config import settings

    primary_data = state.get('primary_data', [])
    if not primary_data:
        return {
            "errors": state.get('errors', []) + ["No activity data provided."],
            "status": "DATA_COLLECTION"
        }

    use_secondary_fallback = state.get('use_secondary_fallback', True)
    data_source_mode = state.get('data_source_mode') or ('secondary' if use_secondary_fallback else 'combination')
    allow_secondary = use_secondary_fallback or data_source_mode in ['secondary', 'combination']

    engine = get_staged_engine()
    factors_by_id = {f.record_id: f for f in engine.factors}
    state_ef_map = {f.get("id"): f for f in state.get("emission_factors", []) if isinstance(f, dict) and f.get("id")}
    factors = []
    existing_ef_ids = set()
    errors = []
    missing_inputs = []
    activity_summary = []

    plan_reqs = {}
    if state.get("lifecycle_plan") and "stages" in state["lifecycle_plan"]:
        for s in state["lifecycle_plan"]["stages"]:
            stage_name = s.get("name", "")
            for r in s.get("required_activity_data", []):
                item = dict(r)
                item["stage_name"] = stage_name
                plan_reqs[r.get("id")] = item
                plan_reqs[r.get("label")] = item
                plan_reqs[f"{stage_name} - {r.get('label')}"] = item

    for act in primary_data:
        req_id = act.get("requirement_id") or act.get("id")
        act_name = act.get('name', '')
        matched_req = plan_reqs.get(req_id) or plan_reqs.get(act_name) or {}

        stage_name = matched_req.get("stage_name") or act.get("lifecycle_stage") or act.get("stage_name") or "Production"
        clean_label = matched_req.get("label") or act_name or ""
        if stage_name and clean_label and str(clean_label).startswith(f"{stage_name} - "):
            clean_label = clean_label[len(stage_name) + 3:]
        act["stage_name"] = stage_name
        act["lifecycle_stage"] = stage_name
        act["name"] = clean_label
        act_unit = act.get('unit') or matched_req.get("unit") or 'kg'
        qty = act.get('quantity')

        req_act_type = act.get("activity_type") or matched_req.get("activity_type")
        req_form = act.get("product_form") or matched_req.get("product_form")
        req_boundary = act.get("lifecycle_boundary") or matched_req.get("lifecycle_boundary") or state.get("system_boundary")
        req_origin = act.get("material_origin") or matched_req.get("material_origin")
        req_vintage = act.get("vintage_year") or matched_req.get("vintage_year")

        # 1. Missing activity data quantity check
        if qty is None:
            missing_inputs.append(clean_label)
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": None,
                "unit": act_unit,
                "primary_quantity_accepted": False,
                "factor_required": True,
                "factor_source": "Quantity Required First",
                "status": "MISSING_QUANTITY",
                "reason": f"Activity quantity not provided for '{clean_label}'",
                "action_needed": f"Provide quantity in {act_unit}"
            })
            continue

        # 2. Direct Measured Emissions (Primary)
        if act.get("direct_emissions") is not None and float(act["direct_emissions"]) >= 0:
            direct_co2e = float(act["direct_emissions"])
            ef_val = direct_co2e / float(qty) if float(qty) > 0 else direct_co2e
            ef_id = f"direct_{req_id or act.get('id')}"
            act["ef_id"] = ef_id
            act["data_type"] = "PRIMARY"
            if ef_id not in existing_ef_ids:
                factors.append({
                    "id": ef_id,
                    "name": f"Direct Measured Emissions for {clean_label}",
                    "value": ef_val,
                    "unit": f"kg CO2e / {act_unit}",
                    "source_type": "PRIMARY_MEASURED",
                    "provenance": act.get("provenance") or "Primary continuous emission measurement",
                    "gas_basis": "CO2e",
                    "match_score": 1.0,
                    "incompatibility_flags": []
                })
                existing_ef_ids.add(ef_id)
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": False,
                "factor_source": "PRIMARY_MEASURED",
                "status": "RESOLVED",
                "factor_id": ef_id,
                "factor_value": ef_val,
                "factor_unit": f"kg CO2e / {act_unit}",
                "reason": f"Direct measured primary emissions: {direct_co2e} kg CO2e",
                "action_needed": "None"
            })
            continue

        # 3. Primary Supplier Emission Factor
        if act.get("primary_ef_value") is not None and float(act["primary_ef_value"]) >= 0:
            p_val = float(act["primary_ef_value"])
            p_unit = act.get("primary_ef_unit") or f"kg CO2e / {act_unit}"
            ef_id = f"primary_{req_id or act.get('id')}"
            act["ef_id"] = ef_id
            act["data_type"] = "PRIMARY"
            if ef_id not in existing_ef_ids:
                factors.append({
                    "id": ef_id,
                    "name": f"Primary Supplier Factor for {clean_label}",
                    "value": p_val,
                    "unit": p_unit,
                    "source_type": "PRIMARY_SUPPLIER",
                    "provenance": act.get("provenance") or "Primary supplier EPD / declaration",
                    "gas_basis": "CO2e",
                    "match_score": 1.0,
                    "incompatibility_flags": []
                })
                existing_ef_ids.add(ef_id)
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": False,
                "factor_source": "PRIMARY_SUPPLIER",
                "status": "RESOLVED",
                "factor_id": ef_id,
                "factor_value": p_val,
                "factor_unit": p_unit,
                "reason": f"Primary supplier emission factor: {p_val} {p_unit}",
                "action_needed": "None"
            })
            continue

        # 4. Quantity-Only Primary Data: Check if secondary data lookup is permitted
        if not allow_secondary:
            errors.append(f"[NEEDS_FACTOR] Activity '{clean_label}' has primary quantity ({qty} {act_unit}) but requires an emission factor to calculate emissions.")
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_source": "Secondary Lookup Disabled (Manual Mode)",
                "status": "NEEDS_FACTOR",
                "reason": f"Primary activity quantity recorded ({qty} {act_unit}). An emission factor is required to calculate emissions, but secondary benchmark retrieval is disabled in Manual Primary Only mode. Provide a primary supplier emission factor (kg CO2e/{act_unit}) or switch to Combination mode.",
                "action_needed": f"Provide primary supplier factor (kg CO2e/{act_unit}) or switch to Combination mode to enable staged benchmark factors."
            })
            continue

        # 5. Explicitly Selected Staged Factor or Previously Retained Factor
        if act.get("ef_id"):
            selected_f = factors_by_id.get(act["ef_id"])
            if selected_f:
                f_unit = selected_f.factor_unit or ""
                factor_denom = f_unit.split("/")[-1].strip() if "/" in f_unit else f_unit
                valid_conv, mult, formula = get_conversion_multiplier(act_unit, factor_denom)
                if valid_conv and mult > 0:
                    if selected_f.record_id not in existing_ef_ids:
                        factors.append({
                            "id": selected_f.record_id,
                            "name": selected_f.name,
                            "value": selected_f.factor_value,
                            "unit": selected_f.factor_unit,
                            "source_type": selected_f.source_dataset,
                            "gas_basis": selected_f.gas_basis,
                            "gas_basis_match": "EXACT",
                            "recommendation": "PREFERRED",
                            "match_score": 1.0,
                            "incompatibility_flags": []
                        })
                        existing_ef_ids.add(selected_f.record_id)
                    act["ef_id"] = selected_f.record_id
                    if not act.get("data_type"):
                        act["data_type"] = "PRIMARY"
                    activity_summary.append({
                        "requirement_id": req_id,
                        "activity_name": clean_label,
                        "lifecycle_stage": stage_name,
                        "quantity": qty,
                        "unit": act_unit,
                        "primary_quantity_accepted": True,
                        "factor_required": True,
                        "factor_source": selected_f.source_dataset,
                        "status": "MATCHED",
                        "factor_id": selected_f.record_id,
                        "factor_value": selected_f.factor_value,
                        "factor_unit": selected_f.factor_unit,
                        "reason": f"Explicitly selected {selected_f.source_dataset} factor '{selected_f.name}' ({selected_f.factor_value} {selected_f.factor_unit})",
                        "action_needed": "None",
                        "candidates": []
                    })
                    continue
            elif act["ef_id"] in state_ef_map:
                existing_f = state_ef_map[act["ef_id"]]
                f_unit = existing_f.get("unit") or ""
                factor_denom = f_unit.split("/")[-1].strip() if "/" in f_unit else f_unit
                valid_conv, mult, formula = get_conversion_multiplier(act_unit, factor_denom)
                if valid_conv and mult > 0:
                    if existing_f["id"] not in existing_ef_ids:
                        factors.append(existing_f)
                        existing_ef_ids.add(existing_f["id"])
                    act["ef_id"] = existing_f["id"]
                    if not act.get("data_type"):
                        act["data_type"] = "PROXY" if existing_f.get("is_proxy") else "SECONDARY"
                    activity_summary.append({
                        "requirement_id": req_id,
                        "activity_name": clean_label,
                        "lifecycle_stage": stage_name,
                        "quantity": qty,
                        "unit": act_unit,
                        "primary_quantity_accepted": True,
                        "factor_required": True,
                        "factor_source": existing_f.get("source_type") or "Retained Factor",
                        "status": "RESOLVED" if existing_f.get("is_proxy") else "MATCHED",
                        "factor_id": existing_f["id"],
                        "factor_value": existing_f.get("value"),
                        "factor_unit": existing_f.get("unit"),
                        "reason": f"Retained resolved factor '{existing_f.get('name')}' ({existing_f.get('value')} {existing_f.get('unit')})",
                        "action_needed": "None",
                        "candidates": [],
                        "is_proxy": existing_f.get("is_proxy", False)
                    })
                    continue

        # 6. Test Mock Factors (Test environment only)
        if getattr(settings, "ALLOW_MOCK_FACTORS", False) and act.get("ef_id") and str(act["ef_id"]).startswith("ef"):
            mock_id = act["ef_id"]
            if mock_id not in existing_ef_ids:
                factors.append({
                    "id": mock_id,
                    "name": f"Mock Factor for {clean_label}",
                    "value": 1.0,
                    "unit": f"kg CO2e / {act_unit}",
                    "source_type": "TEST_MOCK",
                    "gas_basis": "CO2e"
                })
                existing_ef_ids.add(mock_id)
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_source": "TEST_MOCK",
                "status": "MATCHED",
                "factor_id": mock_id,
                "factor_value": 1.0,
                "factor_unit": f"kg CO2e / {act_unit}",
                "reason": "Test mock factor enabled in test environment",
                "action_needed": "None",
                "candidates": []
            })
            continue

        # 7. Real Secondary Data Retrieval from Staged Datasets
        search_label = clean_label
        if "transport" in clean_label.lower() and act.get("transport_mode"):
            search_label = f"{clean_label} - {act['transport_mode']}"
        elif "plastic" in clean_label.lower() and act.get("product_form"):
            search_label = f"{act['product_form']} {clean_label}"

        req = ActivityDataRequirement(
            id=req_id or "req_search",
            label=search_label,
            unit=act_unit,
            activity_type=req_act_type,
            geography=act.get("geography") or state.get("geography") or "GB",
            subregion=act.get("subregion"),
            lifecycle_boundary=req_boundary,
            accounting_basis=act.get("accounting_basis"),
            product_form=req_form,
            material_origin=req_origin,
            vintage_year=req_vintage
        )

        match_result = engine.match_requirement(
            req,
            target_geography=req.geography,
            target_boundary=req.lifecycle_boundary,
            target_subregion=req.subregion,
            target_accounting_basis=req.accounting_basis,
            target_vintage=req.vintage_year
        )

        candidate_list = []
        for c in match_result.candidates[:5]:
            cf = c.factor
            candidate_list.append({
                "id": cf.record_id,
                "name": cf.name,
                "dataset": cf.source_dataset,
                "value": cf.factor_value,
                "unit": cf.factor_unit,
                "score": c.match_score,
                "recommendation": c.recommendation,
                "flags": c.incompatibility_flags
            })

        if match_result.status == "MATCHED" and match_result.selected_candidate:
            cand = match_result.selected_candidate
            f = cand.factor
            geo_fit = cand.geographic_fit or ("EXACT" if f.geography == req.geography else "REGIONAL_PROXY")
            if f.record_id not in existing_ef_ids:
                factors.append({
                    "id": f.record_id,
                    "name": f.name,
                    "value": f.factor_value,
                    "unit": f.factor_unit,
                    "factor_origin": "STAGED_DATASET",
                    "source_type": f.source_dataset,
                    "source_dataset": f.source_dataset,
                    "source_reference": f.record_id,
                    "geographic_applicability": geo_fit,
                    "calculation_eligibility": "VALIDATED",
                    "confidence": "HIGH",
                    "estimation_method": "Validated Secondary Benchmark",
                    "gas_basis": f.gas_basis,
                    "gas_basis_match": cand.gas_basis_match,
                    "recommendation": cand.recommendation,
                    "match_score": cand.match_score,
                    "incompatibility_flags": cand.incompatibility_flags
                })
                existing_ef_ids.add(f.record_id)
            act["ef_id"] = f.record_id
            if not act.get("data_type"):
                act["data_type"] = "PRIMARY"
            activity_summary.append({
                "requirement_id": req_id,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_origin": "STAGED_DATASET",
                "factor_source": f.source_dataset,
                "status": "MATCHED",
                "factor_id": f.record_id,
                "factor_value": f.factor_value,
                "factor_unit": f.factor_unit,
                "source_dataset": f.source_dataset,
                "source_reference": f.record_id,
                "geographic_applicability": geo_fit,
                "confidence": "HIGH",
                "calculation_eligibility": "VALIDATED",
                "reason": f"Matched {f.source_dataset} factor '{f.name}' ({f.factor_value} {f.factor_unit})",
                "action_needed": "None",
                "candidates": candidate_list
            })
        else:
            reason = match_result.rejection_reason or f"No compatible secondary factor found for '{clean_label}'"
            status_flag = "REVIEW_REQUIRED" if match_result.status == "REVIEW_REQUIRED" else "NEEDS_FACTOR"

            # 8. AI Proxy Fallback for Eligible Unresolved Activities in Combination / Secondary Mode
            if allow_secondary and status_flag == "NEEDS_FACTOR" and qty is not None:
                from app.services.workflow.proxy_resolver import AIProxyFactorResolver
                proxy_resolver = AIProxyFactorResolver(llm)
                proxy_res = proxy_resolver.resolve_unresolved_activity(
                    product_name=state.get("product_name") or "Product",
                    activity_name=clean_label,
                    stage_name=stage_name,
                    unit=act_unit,
                    quantity=qty,
                    functional_unit=state.get("functional_unit") or "1 unit",
                    system_boundary=state.get("system_boundary") or "Cradle-to-Grave",
                    target_geography=act.get("geography") or state.get("geography") or "GB",
                    target_boundary=req_boundary,
                    staged_rejection_reason=reason,
                    rejected_candidates=candidate_list
                )

                if proxy_res.resolved and proxy_res.factor_id:
                    # Successful AI Proxy / Benchmark Proxy Resolution
                    if proxy_res.factor_id not in existing_ef_ids:
                        factors.append({
                            "id": proxy_res.factor_id,
                            "name": proxy_res.factor_name,
                            "value": proxy_res.factor_value,
                            "unit": proxy_res.factor_unit,
                            "factor_origin": proxy_res.factor_origin,
                            "source_type": proxy_res.source_type,
                            "source_classification": proxy_res.source_classification,
                            "source_dataset": proxy_res.source_dataset,
                            "source_reference": proxy_res.source_reference,
                            "geographic_applicability": proxy_res.geographic_applicability,
                            "calculation_eligibility": proxy_res.calculation_eligibility,
                            "confidence": proxy_res.confidence,
                            "estimation_method": proxy_res.estimation_method,
                            "gas_basis": proxy_res.gas_basis,
                            "recommendation": "PROXY_REVIEW" if proxy_res.source_classification == "PROXY" else "PREFERRED",
                            "match_score": 0.85,
                            "is_proxy": True,
                            "proxy_assumption": {
                                "estimation_method": proxy_res.estimation_method,
                                "rationale": proxy_res.rationale,
                                "uncertainty_confidence": proxy_res.confidence,
                                "source_evidence": proxy_res.evidence,
                                "assumptions": proxy_res.assumptions
                            },
                            "provenance": proxy_res.provenance or proxy_res.rationale,
                            "incompatibility_flags": []
                        })
                        existing_ef_ids.add(proxy_res.factor_id)

                    act["ef_id"] = proxy_res.factor_id
                    act["data_type"] = "PROXY"

                    activity_summary.append({
                        "requirement_id": req_id,
                        "name": clean_label,
                        "activity_name": clean_label,
                        "lifecycle_stage": stage_name,
                        "quantity": qty,
                        "unit": act_unit,
                        "primary_quantity_accepted": True,
                        "factor_required": True,
                        "factor_origin": proxy_res.factor_origin,
                        "factor_source": proxy_res.source_type,
                        "status": "RESOLVED",
                        "factor_id": proxy_res.factor_id,
                        "factor_name": proxy_res.factor_name,
                        "factor_value": proxy_res.factor_value,
                        "factor_unit": proxy_res.factor_unit,
                        "source_dataset": proxy_res.source_dataset,
                        "source_reference": proxy_res.source_reference,
                        "geographic_applicability": proxy_res.geographic_applicability,
                        "confidence": proxy_res.confidence,
                        "calculation_eligibility": proxy_res.calculation_eligibility,
                        "reason": proxy_res.rationale or f"Resolved via {proxy_res.source_type}",
                        "action_needed": "None",
                        "candidates": proxy_res.candidates or candidate_list,
                        "is_proxy": True,
                        "estimation_method": proxy_res.estimation_method,
                        "uncertainty_confidence": proxy_res.confidence,
                        "assumptions": proxy_res.assumptions
                    })
                    continue
                elif proxy_res.resolution_status == "REVIEW_REQUIRED":
                    status_flag = "REVIEW_REQUIRED"
                    reason = proxy_res.rationale or reason
                    candidate_list = proxy_res.candidates or candidate_list

            errors.append(f"[{status_flag}] Emission factor unresolved for '{clean_label}' ({act_unit}): {reason}")

            action_needed = "Review and confirm factor variant." if status_flag == "REVIEW_REQUIRED" else "Provide primary supplier factor or select approved proxy."
            if "origin" in reason.lower():
                action_needed = "Specify if material is primary (virgin) or recycled."
            elif "transport" in reason.lower():
                action_needed = "Specify vehicle mode (e.g. Van, HGV, Rail)."
            elif "geographic mismatch" in reason.lower():
                action_needed = "No UK factor available; provide primary factor or select documented geographical proxy."

            top_candidate_info = None
            if candidate_list:
                top_c = candidate_list[0]
                top_candidate_info = f"{top_c.get('dataset')} - {top_c.get('name')} ({top_c.get('value')} {top_c.get('unit')})"

            activity_summary.append({
                "requirement_id": req_id,
                "name": clean_label,
                "activity_name": clean_label,
                "lifecycle_stage": stage_name,
                "quantity": qty,
                "unit": act_unit,
                "primary_quantity_accepted": True,
                "factor_required": True,
                "factor_source": top_candidate_info or ("Ambiguous Candidates (Review Required)" if status_flag == "REVIEW_REQUIRED" else "No Compatible Staged Factor"),
                "status": status_flag,
                "reason": reason,
                "action_needed": action_needed,
                "candidates": candidate_list
            })

    if missing_inputs:
        return {
            "errors": state.get('errors', []) + [f"Missing activity data quantity for requirement '{m}'" for m in missing_inputs],
            "status": "DATA_COLLECTION",
            "activity_summary": activity_summary,
            "secondary_factors": factors,
            "primary_data": primary_data
        }

    if errors:
        has_needs_factor = any("[NEEDS_FACTOR]" in e for e in errors)
        final_status = "NEEDS_FACTOR" if has_needs_factor else "REVIEW_REQUIRED"
        return {
            "errors": state.get("errors", []) + errors,
            "status": final_status,
            "secondary_factors": factors,
            "primary_data": primary_data,
            "activity_summary": activity_summary
        }

    return {
        "secondary_factors": factors,
        "primary_data": primary_data,
        "activity_summary": activity_summary,
        "status": "CALCULATION"
    }

def calculate_pcf(state: PCFState) -> Dict[str, Any]:
    from app.core.config import settings

    primary_data = state.get('primary_data', [])
    if not primary_data:
        return {
            "errors": state.get('errors', []) + ["Missing primary activity data. Cannot perform calculation."],
            "status": "DATA_COLLECTION",
            "total_co2e": None,
            "report_data": None
        }

    # 1. Eligibility Gate: All required activity inputs must have non-null quantities
    missing_inputs = [a.get('name') for a in primary_data if a.get('quantity') is None]
    if missing_inputs:
        return {
            "errors": state.get('errors', []) + [f"Missing required activity input quantity for: {m}" for m in missing_inputs],
            "status": "DATA_COLLECTION",
            "total_co2e": None,
            "report_data": None
        }

    # 2. Eligibility Gate: All emission factors must be resolved
    secondary_factors = state.get('secondary_factors', [])
    factors_by_id = {f['id']: f for f in secondary_factors}
    unresolved_factors = [a.get('name') for a in primary_data if not a.get('ef_id') or a.get('ef_id') not in factors_by_id]
    if unresolved_factors:
        return {
            "errors": state.get('errors', []) + [f"Unresolved emission factor for: {u}" for u in unresolved_factors],
            "status": "NEEDS_FACTOR",
            "total_co2e": None,
            "report_data": None
        }

    # 3. Eligibility Gate: Mock factor prevention in production/validated mode
    has_mock = bool(state.get("is_demo_mode")) or any(
        f.get('source_type') in ["TEST_MOCK", "DEMO"] or f.get("factor_origin") == "DEMO"
        for f in secondary_factors
    )
    if has_mock and not getattr(settings, 'ALLOW_MOCK_FACTORS', False):
        return {
            "errors": state.get('errors', []) + ["Calculation blocked: Mock emission factors are strictly forbidden in validated calculation mode."],
            "status": "ERROR",
            "total_co2e": None,
            "report_data": None
        }

    # Pre-build requirement map for unit validation and stage identification
    req_map = {}
    if state.get("lifecycle_plan") and "stages" in state["lifecycle_plan"]:
        for stage in state["lifecycle_plan"]["stages"]:
            stage_name = stage.get("name")
            for req in stage.get("required_activity_data", []):
                req_copy = dict(req)
                req_copy["stage_name"] = stage_name
                req_map[req["id"]] = req_copy
                req_map[req["label"]] = req_copy

    activities = []
    stage_totals: Dict[str, Dict[str, Any]] = {}

    for data in primary_data:
        req_id = data.get("requirement_id") or data.get("id")
        matched_req = req_map.get(req_id) or req_map.get(data.get("name")) or {}
        stg = data.get("lifecycle_stage") or data.get("stage_name") or matched_req.get("stage_name") or "Production"
        data["lifecycle_stage"] = stg
        data["stage_name"] = stg

        if matched_req:
            expected_unit = matched_req.get("unit") or data["unit"]
            allowed = matched_req.get("allowed_values") or [expected_unit]
            if data["unit"] not in allowed and data["unit"] != expected_unit:
                return {
                    "errors": state.get('errors', []) + [f"Unit mismatch for {data.get('name')}. Expected {expected_unit}, got {data['unit']}"],
                    "status": "DATA_COLLECTION",
                    "total_co2e": None,
                    "report_data": None
                }

        ef = factors_by_id[data['ef_id']]
        act_item = ActivityData(
            id=data['id'],
            name=data['name'],
            quantity=data['quantity'],
            unit=data['unit'],
            factor=EmissionFactorData(
                id=ef['id'],
                name=ef['name'],
                value=ef['value'],
                unit=ef['unit'],
                source_type=ef.get('source_type', 'VALIDATED')
            ),
            data_type=data.get('data_type', 'PRIMARY'),
            lifecycle_stage=stg
        )
        activities.append(act_item)

        try:
            calc_res = calc_engine.calculate_activity(act_item)
            if stg not in stage_totals:
                stage_totals[stg] = {"emissions": 0.0, "activity_count": 0}
            stage_totals[stg]["emissions"] += calc_res.calculated_co2e_kg
            stage_totals[stg]["activity_count"] += 1
        except Exception as e:
            return {
                "errors": state.get('errors', []) + [str(e)],
                "status": "ERROR",
                "total_co2e": None,
                "report_data": None
            }

    total_co2e = sum(s["emissions"] for s in stage_totals.values())

    return {
        "total_co2e": total_co2e,
        "stage_totals": stage_totals,
        "primary_data": primary_data,
        "secondary_factors": secondary_factors,
        "status": "REPORTING"
    }

def generate_report(state: PCFState) -> Dict[str, Any]:
    primary_data = state.get('primary_data', [])
    factors = state.get('secondary_factors', [])
    total_co2e = state.get('total_co2e', 0.0) or 0.0
    stage_totals = state.get('stage_totals') or {}

    # If stage_totals wasn't saved in state, compute from primary_data
    if not stage_totals and primary_data:
        factors_by_id = {f['id']: f for f in factors}
        for data in primary_data:
            stg = data.get("lifecycle_stage") or data.get("stage_name") or "General"
            ef = factors_by_id.get(data.get("ef_id"))
            if ef and data.get("quantity") is not None:
                try:
                    act_item = ActivityData(
                        id=data['id'],
                        name=data['name'],
                        quantity=data['quantity'],
                        unit=data['unit'],
                        factor=EmissionFactorData(
                            id=ef['id'],
                            name=ef['name'],
                            value=ef['value'],
                            unit=ef['unit'],
                            source_type=ef.get('source_type', 'VALIDATED')
                        ),
                        data_type=data.get('data_type', 'PRIMARY'),
                        lifecycle_stage=stg
                    )
                    calc_res = calc_engine.calculate_activity(act_item)
                    if stg not in stage_totals:
                        stage_totals[stg] = {"emissions": 0.0, "activity_count": 0}
                    stage_totals[stg]["emissions"] += calc_res.calculated_co2e_kg
                    stage_totals[stg]["activity_count"] += 1
                except Exception:
                    pass

    total_activities = len(primary_data)
    primary_act_count = sum(1 for d in primary_data if d.get('data_type') == 'PRIMARY' and d.get('quantity') is not None)
    secondary_act_count = sum(1 for d in primary_data if d.get('data_type') == 'SECONDARY')

    breakdown = {}
    if total_activities > 0:
        p_pct = round((primary_act_count / total_activities) * 100)
        s_pct = round((secondary_act_count / total_activities) * 100)
        breakdown['Primary activity data'] = f"{p_pct}%"
        breakdown['Secondary benchmark data'] = f"{s_pct}%"

    total_efs = len(factors)
    primary_ef_count = sum(1 for f in factors if f.get('source_type') in ['PRIMARY_MEASURED', 'PRIMARY_SUPPLIER'])
    if total_efs > 0 and primary_ef_count > 0:
        p_ef_pct = round((primary_ef_count / total_efs) * 100)
        breakdown['Primary emission factors'] = f"{p_ef_pct}%"

    factor_datasets = list(dict.fromkeys(f.get('source_type') for f in factors if f.get('source_type') and f.get('source_type') not in ['PRIMARY_MEASURED', 'PRIMARY_SUPPLIER', 'TEST_MOCK']))
    if factor_datasets:
        breakdown['Secondary factor sources'] = ", ".join(factor_datasets)

    is_mock = bool(state.get("is_demo_mode")) or any(
        f.get('source_type') in ["TEST_MOCK", "DEMO"] or f.get("factor_origin") == "DEMO"
        for f in factors
    )
    has_proxies = any(
        f.get("is_proxy") or f.get("factor_origin") in ["BENCHMARK_PROXY", "AI_ESTIMATED"] or f.get("calculation_eligibility") == "PROVISIONAL"
        for f in factors
    )

    stage_breakdown = []
    for stg_name, s_info in stage_totals.items():
        if isinstance(s_info, dict):
            s_em = s_info.get("emissions", 0.0)
            s_cnt = s_info.get("activity_count", 1)
        else:
            s_em = float(s_info)
            s_cnt = 1
        pct = (s_em / total_co2e * 100.0) if total_co2e > 0 else 0.0
        stage_breakdown.append({
            "stageName": stg_name,
            "stage_name": stg_name,
            "emissions": round(s_em, 4),
            "percentage": round(pct, 1),
            "activityCount": s_cnt,
            "activity_count": s_cnt
        })
    stage_breakdown.sort(key=lambda x: x["emissions"], reverse=True)

    if is_mock:
        calculation_mode = "DEMO"
        final_status = "DEMO_CALCULATED"
        is_iso_compliant = False
        compliance_statement = "Demo Calculation (Temporary test factors used)"
    elif has_proxies:
        calculation_mode = "PROVISIONAL"
        final_status = "PROVISIONAL_PCF"
        is_iso_compliant = False
        compliance_statement = "Provisional Calculation (Proxy benchmarks or AI estimates applied — not certified ISO 14067)"
    else:
        calculation_mode = "VALIDATED"
        final_status = "VALIDATED_PCF"
        is_iso_compliant = True
        compliance_statement = "ISO 14067 & GHG Protocol Product Standard Validated"

    report = {
        "product": state.get('product_name'),
        "boundary": state.get('system_boundary'),
        "total_co2e": total_co2e,
        "stages": [s["stage_name"] for s in stage_breakdown] or state.get('lifecycle_stages', []),
        "stage_breakdown": stage_breakdown,
        "data_sources": breakdown,
        "calculation_mode": calculation_mode,
        "is_iso_compliant": is_iso_compliant,
        "compliance_statement": compliance_statement
    }

    return {
        "report_data": report,
        "status": final_status
    }
