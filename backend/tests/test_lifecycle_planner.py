import pytest
from app.services.lifecycle.planner import LifecyclePlanner
from app.services.lifecycle.models import ProductClassification

def test_planner_cotton_tshirt():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Cotton T-shirt")
    assert "Textile" in classification.category or "Apparel" in classification.category
    assert "cotton" in [m.lower() for m in classification.material_profile]
    
    plan = planner.generate_plan(classification, "1 unit", "Cradle-to-Grave")
    assert plan.product_name == "Cotton T-shirt"
    assert len(plan.stages) >= 3
    # Look for textile-specific stages
    stage_names = [s.name.lower() for s in plan.stages]
    assert any("cotton" in s or "fiber" in s or "textile" in s or "cultivation" in s for s in stage_names)
    
    # Check no 'unit' placeholder
    all_units = [req.unit for stage in plan.stages for req in stage.required_activity_data]
    assert "unit" not in all_units
    assert "unknown" not in all_units
    assert "" not in all_units
    assert "L" in all_units or any("Water" in req.label for stage in plan.stages for req in stage.required_activity_data)

def test_planner_laptop():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Laptop")
    assert "Electronics" in classification.category or "Computing" in classification.category
    
    plan = planner.generate_plan(classification, "1 laptop used for 5 years", "Cradle-to-Grave")
    assert plan.functional_unit == "1 laptop used for 5 years"
    stage_names = [s.name.lower() for s in plan.stages]
    assert any("electronic" in s or "component" in s or "assembly" in s for s in stage_names)

def test_planner_wooden_chair():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Wooden Chair")
    # Verify it doesn't just return steel/plastic/fabric for a wooden chair
    materials = [m.lower() for m in classification.material_profile]
    assert "wood" in materials
    assert "steel" not in materials
    assert "plastic" not in materials
    
    plan_cradle_to_gate = planner.generate_plan(classification, "1 chair", "Cradle-to-Gate")
    assert plan_cradle_to_gate.functional_unit == "1 chair", "Functional unit was overwritten or lost"
    stage_names = [s.name.lower() for s in plan_cradle_to_gate.stages]
    assert not any("use" in s or "end of life" in s or "disposal" in s for s in stage_names), "Cradle-to-Gate should not include end-of-life"
    
    # Check that requirements are nested and don't just default to kg
    for stage in plan_cradle_to_gate.stages:
        if not stage.applicable:
            continue
        for req in stage.required_activity_data:
            assert req.id is not None
            assert req.label is not None
            assert req.unit is not None
            assert req.unit != "unit"
            assert req.data_type == "MISSING"
            # It shouldn't just be named "Quantity"
            assert req.label != "Quantity"
            
    # Check that at least one unit isn't kg (e.g. kWh or km)
    all_units = [req.unit for stage in plan_cradle_to_gate.stages for req in stage.required_activity_data]
    assert any(u != "kg" for u in all_units), "Units should be appropriately diverse (e.g. kWh, km, L) based on the requirement"

def test_planner_steel_chair():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Steel Chair")
    materials = [m.lower() for m in classification.material_profile]
    assert "steel" in materials
    assert "wood" not in materials

def test_planner_plastic_bottle():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Plastic bottle")
    assert "Packaging" in classification.category or "Plastic" in classification.category
    
    plan = planner.generate_plan(classification, "1 bottle", "Cradle-to-Grave")
    assert plan.system_boundary == "Cradle-to-Grave"
    assert len(plan.stages) > 0
    # verify activity data requirements
    for stage in plan.stages:
        for req in stage.required_activity_data:
            assert req.data_type == "MISSING"

def test_unknown_product():
    planner = LifecyclePlanner()
    classification = planner.classify_product("Xenomorphic Flux Capacitor")
    assert classification.resolution == "UNKNOWN"
    assert classification.clarification_question is not None
    # Unfamiliar inputs must not silently receive an unsupported generic lifecycle
    with pytest.raises(ValueError, match="No specific lifecycle plan could be dynamically generated"):
        planner.generate_plan(classification, "1 unit", "Cradle-to-Gate")
