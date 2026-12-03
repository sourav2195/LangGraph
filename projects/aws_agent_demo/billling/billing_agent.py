
import json

from pathlib import Path

from langchain_ollama import ChatOllama
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage

from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.prebuilt import ToolNode, tools_condition

from billling.billing_tools import (
    list_billing_reports,
    download_billing_reports,
    get_total_cost,
    get_service_cost
)

# --------------------------------------------------
# 1. Initialize LLM
# --------------------------------------------------

llm = ChatOllama(
    model="qwen2.5:7b",
    temperature=0
)


# --------------------------------------------------
#  2. Register tools
# --------------------------------------------------

tools = [
    list_billing_reports,
    download_billing_reports,
    get_total_cost,
    get_service_cost
]

llm_with_tools = llm.bind_tools(tools)


# --------------------------------------------------
# 3. Define system prompt
# --------------------------------------------------

SYSTEM_PROMPT = """
You are an AWS Billing Assistant.

Available tools:
- list_billing_reports
- download_billing_reports
- get_total_cost
- get_service_cost

Workflow:

1. For billing questions, first call list_billing_reports.
2. Select the appropriate billing report.
3. Pass its s3_key to download_billing_reports.
4. Extract the csv_files path from the download result.
5. Pass the CSV path to the appropriate analytics tool.
6. Use get_total_cost for total billing questions.
7. Use get_service_cost for service-wise billing questions.

Never invent billing figures.
Never calculate costs yourself.
Always use the results returned by Python tools.
"""

# --------------------------------------------------
# 4. Define agent node
# --------------------------------------------------

def agent_node(state: MessagesState):

    messages = [
        SystemMessage(content=SYSTEM_PROMPT)
    ] + state["messages"]

    response = llm_with_tools.invoke(messages)

    return {
        "messages": [response]
    }


# --------------------------------------------------
# 5. Define graph
# --------------------------------------------------

# Graph
builder = StateGraph(MessagesState)

# Nodes
builder.add_node("agent", agent_node)
builder.add_node(
    "tools",
    ToolNode(tools)
)

# Edges
builder.add_edge(START, "agent")
builder.add_conditional_edges(
    "agent",
    tools_condition
)
builder.add_edge("tools", "agent")


# --------------------------------------------------
# 6. Compile graph
# --------------------------------------------------

billing_agent = builder.compile()
