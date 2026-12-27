from billling.billing_agent import billing_agent
from langchain_core.messages import HumanMessage
from dotenv import load_dotenv

load_dotenv()

if __name__ == "__main__":
    print("AWS Billing Agent Started!")

    while True:
        query = input("\nAsk your AWS billing question: ")

        if query.lower() in ["exit", "quit"]:
            print("Exiting AWS Billing Agent...")
            break

        # Invoke LangGraph workflow
        response = billing_agent.invoke({
            "messages":[HumanMessage(content=query)]
        })

        # Display final response
        #print("\nAWS Billing Assistant:")
        print(response["messages"][-1].content)

        """
        for message in response["messages"]:
            print(f"\nMessage Type: {type(message).__name__}")
            print(f"Content: {message.content}") """