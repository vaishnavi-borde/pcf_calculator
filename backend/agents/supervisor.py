import operator
from typing import Annotated, Sequence, TypedDict, Dict, Any, List
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
import os

# Define the state for our LangGraph
class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    current_agent: str
    industry: str
    functional_unit: str
    system_boundary: str
    process_flow: List[str]
    primary_data: Dict[str, Any]
    data_collection_step: str # "ask_primary", "ask_secondary", "complete"
    validation_status: str
    pcf_result: float
    data_quality_flags: Dict[str, str]

# Supervisor Node
def supervisor_node(state: AgentState):
    """
    The Supervisor acts as the orchestrator.
    It strictly enforces the workflow defined in the PDF:
    1. Identify Industry
    2. Ask Functional Unit & Boundary
    3. Generate Process Flow
    4. Ask "Do you have actual data?" (Data Collection)
    5. Calculate PCF
    6. Generate Report
    """
    
    # 1. Industry Identification
    if not state.get("industry"):
        return {"current_agent": "PCF_Expert"}
    
    # 2. Functional Unit & System Boundary
    if not state.get("functional_unit") or not state.get("system_boundary"):
        return {"current_agent": "PCF_Expert"}
        
    # 3. Process Flow Generation
    if not state.get("process_flow"):
        return {"current_agent": "Process_Agent"}
        
    # 4. Data Collection (Primary vs Secondary)
    if state.get("data_collection_step") != "complete":
        return {"current_agent": "Data_Collection"}
        
    # 5. Calculation
    if not state.get("pcf_result"):
        return {"current_agent": "Calculation_Agent"}
        
    # 6. Report & Recommendation
    return {"current_agent": "Recommendation_Agent"}

from agents.process import process_agent_logic as process_node
from agents.calculation import calculation_agent_logic as calculation_node
from agents.validation import validation_agent_logic as validation_node
from agents.expert import pcf_expert_logic as pcf_expert_node

def data_collection_node(state: AgentState):
    messages = state.get("messages", [])
    step = state.get("data_collection_step")
    
    if not step or step == "ask_primary":
        # Interactive UI for data collection will be sent
        interactive_payload = {
            "text": "Here is the generated process flow. Do you have actual primary data for these processes?",
            "options": {
                "data_collection": {
                    "type": "primary_data_ask",
                    "flow": state.get("process_flow", [])
                }
            },
            "requires_selection": True
        }
        import json
        return {
            "data_collection_step": "waiting_primary",
            "messages": [AIMessage(content=json.dumps(interactive_payload))]
        }
    
    # If they answered NO to primary, ask for secondary (mock logic for now)
    return {"messages": [AIMessage(content="Data collection logic placeholder.")]}

def recommendation_node(state: AgentState):
    return {"messages": [AIMessage(content="Calculation complete. Generating PDF report...")]}

# Build the Graph
workflow = StateGraph(AgentState)

workflow.add_node("Supervisor", supervisor_node)
workflow.add_node("PCF_Expert", pcf_expert_node)
workflow.add_node("Process_Agent", process_node)
workflow.add_node("Data_Collection", data_collection_node)
workflow.add_node("Validation_Agent", validation_node)
workflow.add_node("Calculation_Agent", calculation_node)
workflow.add_node("Recommendation_Agent", recommendation_node)

# Add edges - every node returns to Supervisor to check what's next
workflow.add_edge("PCF_Expert", "Supervisor")
workflow.add_edge("Process_Agent", "Supervisor")
workflow.add_edge("Data_Collection", "Supervisor")
workflow.add_edge("Validation_Agent", "Supervisor")
workflow.add_edge("Calculation_Agent", "Supervisor")
workflow.add_edge("Recommendation_Agent", END)

# Conditional routing from supervisor
def route_from_supervisor(state: AgentState):
    return state["current_agent"]

workflow.add_conditional_edges("Supervisor", route_from_supervisor)
workflow.set_entry_point("Supervisor")

app_graph = workflow.compile()
