import os
import json
import asyncio
from typing import TypedDict, List

from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_groq import ChatGroq
from langchain_core.messages import (
    ToolMessage,
    HumanMessage,
    BaseMessage,
)
from langchain.agents import create_agent
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from prompt import SYSTEM_PROMPT

load_dotenv()

GROQ_KEY = os.getenv("GROQ_API_KEY")
MEMORY = InMemorySaver()

SERVERS = {
    "dbhub_hot_reload": {
        "transport": "stdio",
        "command": "/Users/bhawanatrivedi/Downloads/dbhub_project/.venv/bin/python",
        "args": [
            "/Users/bhawanatrivedi/Downloads/dbhub_project/dbhub_hot_reload.py"
        ],
    }
}

# Global state
workflow = None
agent = None
client = None
tool_count = 0

class ChatState(TypedDict):
    messages: List[BaseMessage]

    
#.................
#helper functions
#.................
def _create_llm():
    """Helper: Create LLM instance"""
    return ChatGroq(
        api_key=GROQ_KEY,
        model="llama-3.3-70b-versatile",
        temperature=0.5,
    )

def _create_agent(tools):
    """Helper: Create agent with tools"""
    llm = _create_llm()
    
    return create_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        name='Chat Agent'
    )

def _build_graph(agent_instance):
    """Helper: Build LangGraph workflow"""
    
    async def chat_node(state: ChatState):
        query = state['messages'][-1]
        print(query)
        result = await agent_instance.ainvoke({"messages": query})
        return {"messages": result["messages"]}
    
    graph = StateGraph(ChatState)
    graph.add_node("chatnode", chat_node)
    graph.add_edge(START, "chatnode")
    graph.add_edge("chatnode", END)
    
    return graph.compile(checkpointer=MEMORY)

# ✅ NEW - reuse existing client, only create once
_cached_tools = None
 
async def _get_tools():
    global client, _cached_tools
    if _cached_tools is not None:        # ← return cached, no subprocess spawned
        return _cached_tools
    if client is None:
        client = MultiServerMCPClient(SERVERS)
    _cached_tools = await client.get_tools()
    return _cached_tools

async def initialize_agent():
    """Initialize agent ONCE at startup"""
    global workflow, agent, tool_count
    
    if workflow is not None:
        print("Agent already initialized, skipping...")
        return
    
    print("Initializing agent...")
    
    # Get tools
    tools = await _get_tools()
    tool_count = len(tools)
    
    tool_names = {t.name: t for t in tools}
    print(f"Loaded {tool_count} tools:")
    for name in tool_names.keys():
        print(f"   • {name}")
    
    # Create agent
    agent = _create_agent(tools)
    
    # Build graph
    workflow = _build_graph(agent)
    
    print("Agent Ready\n")
    
async def reinitialize_agent():
    """Reinitialize agent to pick up new tools"""
    global workflow, agent, tool_count, _cached_tools
    
    print("Reinitializing agent...")
    _cached_tools =None
    workflow = None
    agent = None
    
    # Wait for DBHub restart
    await asyncio.sleep(2)
    
    # Get new tools
    tools = await _get_tools()
    new_tool_count = len(tools)
    
    print(f"Reloaded tools: {tool_count} → {new_tool_count}")
    tool_count = new_tool_count
    
    for t in tools:
        print(f"   • {t.name}")
    
    # Recreate agent
    agent = _create_agent(tools)
    
    # Rebuild graph
    workflow = _build_graph(agent)
    
    print("Agent reinitialized!\n")


async def chat(query: str, thread_id: str):
    """Chat with the agent"""
    
    if workflow is None:
        raise RuntimeError("Agent not initialized! Call initialize_agent() first.")
    
    result = await workflow.ainvoke(
        {"messages": [HumanMessage(content=query)]},
        config={"configurable": {"thread_id": thread_id}},
    )
    
    return result["messages"][-1].content