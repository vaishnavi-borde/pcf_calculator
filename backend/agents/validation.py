import re
from typing import Dict, Any, List

def run_validation(primary_data: Dict[str, Any], industry: str) -> dict:
    """
    Enterprise-grade validation of user inputs to detect anomalies and missing data.
    """
    anomalies = []
    missing_data = []
    corrections = {}
    
    # Check for empty data
    if not primary_data:
        missing_data.append("No primary production data provided.")
        return {"is_valid": False, "anomalies": anomalies, "missing_data": missing_data, "corrections": corrections}

    # Common sense checks
    for key, val in primary_data.items():
        # Negative values check
        if isinstance(val, (int, float)) and val < 0:
            anomalies.append(f"Negative value detected for '{key}': {val}. Values should be positive.")
        
        # Anomaly detection (Hard limits for prototype, should be dynamic AI check)
        key_lower = key.lower()
        if "electricity" in key_lower and "steel" in industry.lower():
            if isinstance(val, (int, float)) and val > 100000:
                anomalies.append(f"Electricity consumption '{val}' seems unusually high for typical steel batches.")
                
    if len(anomalies) > 0 or len(missing_data) > 0:
        return {"is_valid": False, "anomalies": anomalies, "missing_data": missing_data, "corrections": corrections}
        
    return {"is_valid": True, "anomalies": [], "missing_data": [], "corrections": {}}

# Agent Node wrapper
def validation_agent_logic(state: dict) -> dict:
    primary_data = state.get("primary_data", {})
    industry = state.get("industry", "")
    
    res = run_validation(primary_data, industry)
    
    if res["is_valid"]:
        return {"validation_status": "validated"}
    else:
        # If invalid, we need to alert the user
        from langchain_core.messages import AIMessage
        msg = f"I detected some anomalies in your data:\n" + "\n".join([f"- {a}" for a in res["anomalies"]])
        msg += "\nAre you sure about these figures? Please provide corrected data."
        return {"validation_status": "invalid", "messages": [AIMessage(content=msg)]}
