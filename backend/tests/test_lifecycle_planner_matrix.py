import pytest
from app.services.lifecycle.planner import LifecyclePlanner
from app.services.lifecycle.models import ProductClassification

def test_lifecycle_differences():
    planner = LifecyclePlanner() # Will use fallback due to lack of API in test context by default, or we can force it
    
    products = [
        ("Wooden Chair", "Furniture", "Seating"),
        ("Steel Chair", "Furniture", "Seating"),
        ("Road Bicycle", "Vehicles", "Bicycle"),
        ("Motorcycle", "Vehicles", "Motorcycle"),
        ("Laptop", "Electronics", "Computer"),
        ("Cotton T-shirt", "Textile", "Garment"),
        ("Plastic Bottle", "Packaging", "Container"),
        ("Electric Ceiling Fan", "Electronics", "Appliance"),
        ("Insulated Stainless-Steel Water Flask", "Kitchenware", "Container"),
    ]
    
    plans = {}
    
    for name, cat, subcat in products:
        classification = ProductClassification(
            product_name=name, category=cat, subcategory=subcat,
            material_profile=["test_material"], product_type="finished_product", resolution="IDENTIFIED"
        )
        plan = planner._fallback_plan(classification, "1 unit", "Cradle-to-Gate")
        plans[name] = plan

    # 1. Wooden Chair != Steel Chair
    assert plans["Wooden Chair"].stages[0].name == "Wood Production"
    assert plans["Steel Chair"].stages[0].name == "Steel Production"
    assert plans["Wooden Chair"].stages != plans["Steel Chair"].stages

    # 2. Road Bicycle != Motorcycle
    assert plans["Road Bicycle"].stages[0].name == "Aluminum Production"
    assert plans["Motorcycle"].stages[1].name == "Engine & Component Production"
    assert plans["Road Bicycle"].stages != plans["Motorcycle"].stages

    # 3. Laptop != Motorcycle
    assert plans["Laptop"].stages[0].name == "Semiconductor Production"
    assert plans["Laptop"].stages != plans["Motorcycle"].stages

    # 4. Laptop != Cotton T-shirt
    assert plans["Cotton T-shirt"].stages[0].name == "Cotton Cultivation"
    assert plans["Laptop"].stages != plans["Cotton T-shirt"].stages

    # 5. Electric Fan != Laptop
    assert plans["Electric Ceiling Fan"].stages[1].name == "Motor Production"
    assert plans["Electric Ceiling Fan"].stages != plans["Laptop"].stages

    # 6. Water Flask != Generic Manufacturing
    assert plans["Insulated Stainless-Steel Water Flask"].stages[1].name == "Vacuum Flask Manufacturing"
    
def test_unknown_product_raises_error():
    planner = LifecyclePlanner()
    classification = ProductClassification(
        product_name="Totally Unknown Product 123", category="Unknown", subcategory="Unknown",
        material_profile=[], product_type="unknown", resolution="IDENTIFIED"
    )
    with pytest.raises(ValueError, match="No specific lifecycle plan could be dynamically generated"):
        planner._fallback_plan(classification, "1 unit", "Cradle-to-Gate")
