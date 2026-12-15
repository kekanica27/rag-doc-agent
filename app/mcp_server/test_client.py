
import asyncio
import sys

from langchain_mcp_adapters.client import MultiServerMCPClient

async def main():
    client = MultiServerMCPClient(
        {
            "documents": {
                "command": sys.executable,
                "args": ["-m", "app.mcp_server.server"],
                "transport": "stdio"
            }
        }
    )

    tools = await client.get_tools()
    print("Available LangChain tools:")
    for tool in tools:
        print(f"-{tool.name}: {tool.description}")

    search_documents = next(
        tool for tool in tools if tool.name == "search_documents"
    )

    result = await search_documents.ainvoke(
        {"query": "How are functions defined in Python?"}
    )

    print("\nSearch result:")
    print(result)

if __name__ == "__main__":
    asyncio.run(main())
