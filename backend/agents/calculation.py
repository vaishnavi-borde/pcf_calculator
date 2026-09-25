from typing import Dict, Any, Tuple
from langchain_core.messages import AIMessage

# Mock emission factor DB (Will be replaced by ChromaDB retrieval from Ecoinvent/DEFRA)
EMISSION_FACTORS = {
    "electricity_kwh": {"factor": 0.45, "quality": "B", "source": "DEFRA 2023"},
    "steel_kg": {"factor": 1.85, "quality": "B", "source": "Ecoinvent"},
    "cotton_kg": {"factor": 2.1, "quality": "B", "source": "Ecoinvent"},
    "transport_km": {"factor": 0.12, "quality": "C", "source": "AI Proxy Estimate"}
}

def retrieve_emission_factor(material: str, unit: str) -> Tuple[float, str, str]:
    """
    Simulates the Emission Factor Agent retrieving data.
    """
    key = f"{material.lower()}_{unit.lower()}"
    if key in EMISSION_FACTORS:
        db_entry = EMISSION_FACTORS[key]
        return db_entry["factor"], db_entry["quality"], db_entry["source"]
    else:
        # Generate an AI Proxy Estimate (Quality C)
        return 1.0, "C", "AI Proxy Estimate"

def run_pcf_calculation(primary_data: Dict[str, Any]) -> Tuple[float, Dict[str, str]]:
    """
    Calculation Engine: applies emission factors, unit conversions, and aggregates.
    """
    total_co2e = 0.0
    quality_flags = {}

    for item, val in primary_data.items():
        # Example naive parsing: expects keys like "electricity_kwh"
        parts = item.split("_")
        if len(parts) >= 2:
            material = parts[0]
            unit = parts[-1]
            factor, quality, source = retrieve_emission_factor(material, unit)
            
            item_co2e = float(val) * factor
            total_co2e += item_co2e
            
            # If user provided data, source is Primary (Quality A) for activity, 
            # but EF is B or C. We track EF quality.
            quality_flags[item] = quality
            
    return total_co2e, quality_flags

# Agent Node Wrapper
def calculation_agent_logic(state: dict) -> dict:
    primary_data = state.get("primary_data", {})
    
    if not primary_data:
        return {"messages": [AIMessage(content="I cannot calculate without primary data.")]}
        
    total, quality_flags = run_pcf_calculation(primary_data)
    
    msg = f"Calculation Complete.\nTotal PCF: {total:.2f} kg CO2e.\n"
    msg += "Emission Factor Quality Breakdown:\n"
    for k, v in quality_flags.items():
        msg += f"- {k}: Quality {v}\n"
        
    return {
        "pcf_result": total,
        "data_quality_flags": quality_flags,
        "messages": [AIMessage(content=msg)]
    }
