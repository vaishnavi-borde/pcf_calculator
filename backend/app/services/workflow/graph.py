from langgraph.graph import StateGraph, END
from app.services.workflow.state import PCFState
from app.services.workflow.nodes import (
    identify_product,
    generate_lifecycle,
    collect_data,
    retrieve_factors,
    calculate_pcf,
    generate_report
)

def create_pcf_workflow() -> StateGraph:
    workflow = StateGraph(PCFState)
    
    # Add nodes
    workflow.add_node("identify", identify_product)
    workflow.add_node("lifecycle", generate_lifecycle)
    workflow.add_node("data", collect_data)
    workflow.add_node("retrieve", retrieve_factors)
    workflow.add_node("calculate", calculate_pcf)
    workflow.add_node("report", generate_report)
    
    # Add edges
    workflow.set_entry_point("identify")
    
    def check_identify(state: PCFState):
        if state['status'] == "ERROR":
            return "end"
        if state['status'] == "SET_BOUNDARY":
            return "end"
        if state['status'] == "CLARIFICATION_REQUIRED":
            return "end"
        if state['status'] in ["RETRIEVAL", "REVIEW_REQUIRED", "NEEDS_FACTOR"]:
            return "retrieve"
        if state['status'] == "CALCULATION":
            return "calculate"
        if state['status'] == "DATA_COLLECTION":
            return "data"
        return "lifecycle"
        
    workflow.add_conditional_edges("identify", check_identify, {
        "lifecycle": "lifecycle",
        "data": "data",
        "retrieve": "retrieve",
        "calculate": "calculate",
        "end": END
    })
    def check_lifecycle(state: PCFState):
        if state['status'] in ["CLARIFICATION_REQUIRED", "LIFECYCLE_REVIEW_REQUIRED", "ERROR"]:
            return "end"
        if state['status'] == "RETRIEVAL":
            return "retrieve"
        if state['status'] == "CALCULATION":
            return "calculate"
        return "data"
        
    workflow.add_conditional_edges("lifecycle", check_lifecycle, {
        "data": "data",
        "retrieve": "retrieve",
        "calculate": "calculate",
        "end": END
    })
    
    def check_data(state: PCFState):
        if state['status'] in ["ERROR", "DATA_COLLECTION"]:
            return "end"
        if state['status'] == "CALCULATION":
            return "calculate"
        return "retrieve"
        
    workflow.add_conditional_edges("data", check_data, {
        "retrieve": "retrieve",
        "calculate": "calculate",
        "end": END
    })
    
    def check_retrieve(state: PCFState):
        if state['status'] in ["ERROR", "NEEDS_FACTOR", "DATA_COLLECTION", "REVIEW_REQUIRED"]:
            return "end"
        return "calculate"

    workflow.add_conditional_edges("retrieve", check_retrieve, {
        "calculate": "calculate",
        "end": END
    })
    
    # Conditional logic based on calculation success
    def check_calc(state: PCFState):
        if state['status'] in ["ERROR", "DATA_COLLECTION", "NEEDS_FACTOR", "REVIEW_REQUIRED"]:
            return "end"
        return "report"
        
    workflow.add_conditional_edges("calculate", check_calc, {
        "report": "report",
        "end": END
    })
    
    workflow.add_edge("report", END)
    
    return workflow.compile()
