from tools import tools
from langchain_ollama import ChatOllama
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import START, END, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from pathlib import Path
from datetime import datetime
import time

# current file dir
BASE_DIR = Path(__file__).parent

# system prompt file
PROMPT_FILE = BASE_DIR/"system_prompts.txt"

# read system prompt
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding='utf-8')

# local Ollam model
llm = ChatOllama(
    model = "qwen2.5:7b",
    temperature= 0
)

# tool bind
llm_tools = llm.bind_tools(tools)

# agaent node
def agent_node(state: MessagesState):
    """Ask the model what to do next, using the conversation so far."""
    response = llm_tools.invoke([SystemMessage(content=SYSTEM_PROMPT)]+state["messages"])
    return {"messages":[response]}

# graph
graph = StateGraph(MessagesState)

# nodes
graph.add_node('agent', agent_node)
graph.add_node("tool_node", ToolNode(tools))

# edges
graph.add_edge(START, "agent")
graph.add_conditional_edges("agent", 
    tools_condition,
    {"tools": "tool_node",
     END:END})
# Arguments:
# 1. Source node: "agent"
# 2. Routing function: tools_condition
# 3. Path map: Maps the routing function's return values to graph destinations.
#
# If the latest AI message contains tool_calls, tools_condition returns "tools",
# and execution moves to "tool_node".
# Otherwise, it returns END and the graph execution terminates.

graph.add_edge("tool_node","agent")
# After executing the requested tools, execution returns to "agent".
# The agent receives the tool results and invokes the LLM again.
# The LLM can then either request another tool call or provide a final response.

# Compile the graph into an executable agent.
agent_workflow = graph.compile()

if __name__ == "__main__":
    question = ("My ECS Fargate service payment-service in cluster "
        "production-cluster is unhealthy. Investigate the service "
        "and its recent application logs, then explain likely causes.")

    #print(SYSTEM_PROMPT)

    print(f"\n[{datetime.now():%H:%M:%S}] AWS Agent started....")
    start_time = time.time()

    result = agent_workflow.invoke({"messages": [HumanMessage(content=question)]})

    print("\n=== AWS TROUBLESHOOTING AGENT ===\n")
    for message in result["messages"]:
        if isinstance(message, HumanMessage):
            print("USER:", message.content)

        elif isinstance(message, AIMessage):
            if message.tool_calls:
                for tool in message.tool_calls:
                    print("AGENT CALLING:", tool["name"])
                else:
                    print("AGENT RESPONCE:", message.content)

        elif isinstance(message, ToolMessage):
            print("TOOL RESULT:", message.name)

    """for message in result["messages"]:
        print("Type:", type(message))
        print("Content:", message.content)
        print("#" * 15 + "\n")"""

    print(f"\n[{datetime.now():%H:%M:%S}] AWS Agent completed.")
    print(f"Execution time: {time.time() - start_time:.2f} seconds")

