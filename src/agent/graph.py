"""LangGraph agent with MCP tools."""
from typing import TypedDict, Annotated, Sequence
import operator
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END
from src.agent.models import gemini_llm, groq_llm
from .mcp_tools import to_gemini_function_declaration
import logging

logger = logging.getLogger(__name__)

class AgentState(TypedDict):
    """State for the DevOps agent."""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    user_id: str

async def create_agent_graph(mcp_manager):
    """Create the LangGraph agent with MCP tools."""
    mcp_tools = mcp_manager.tools or await mcp_manager.get_all_tools()
    logger.info(f"Creating agent with {len(mcp_tools)} MCP tools")
    
    gemini_tools = [to_gemini_function_declaration(tool) for tool in mcp_tools]
    model = gemini_llm.bind_tools(gemini_tools) if gemini_tools else gemini_llm
    tool_node = await mcp_manager.create_tool_node()
    
    async def agent_node(state: AgentState):
        """Reason with tools."""
        try:
            system_prompt = SystemMessage(content=(
                "You are an expert DevOps/SRE assistant.\n"
                "Use tools to gather data before answering. Be precise and actionable."
            ))
            messages = [system_prompt] + list(state["messages"])
            response = await model.ainvoke(messages)
            return {"messages": [response]}
        except Exception as e:
            logger.error(f"Agent node error: {e}")
            return {"messages": [AIMessage(content=f"Error: {str(e)}. Check API keys and model configuration.")]}
    
    async def should_continue(state: AgentState):
        """If the last message has tool calls, route to tools; otherwise report."""
        last = state["messages"][-1]
        tool_calls = getattr(last, "tool_calls", None)
        if tool_calls and tool_node is not None:
            return "tools"
        return "report"
    
    async def generate_final_report(state: AgentState):
        """Summarize to clear next steps."""
        try:
            convo = "\n".join(f"{m.__class__.__name__}: {getattr(m,'content','')}" for m in state["messages"][-6:])
            prompt = f"Summarize the following DevOps context into clear next steps:\n\n{convo}"
            out = await groq_llm.ainvoke([HumanMessage(content=prompt)])
            return {"messages": [AIMessage(content=getattr(out, "content", str(out)))]}
        except Exception as e:
            logger.error(f"Report generation error: {e}")
            return {"messages": [AIMessage(content=f"Summary: {getattr(state['messages'][-1], 'content', 'Analysis complete.')}")]}
    
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    if tool_node is not None:
        workflow.add_node("tools", tool_node)
    workflow.add_node("report", generate_final_report)
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "report": "report"})
    if tool_node is not None:
        workflow.add_edge("tools", "agent")
    workflow.add_edge("report", END)
    
    logger.info("✓ Agent graph created")
    return workflow.compile()

