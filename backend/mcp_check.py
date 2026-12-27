import asyncio
import sys

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Pune", "budget": 500}

async def main():
    async with httpx2.AsyncClient(timeout=httpx2.Timeout(90, read=300)) as http:
        reply = await http.post(f"{BASE}/api/eval/token", json=PROFILE)
        reply.raise_for_status()
        token = reply.json()["token"]
        print("token:", token)
        http.headers["Authorization"] = f"Bearer {token}"

        transport = streamable_http_client(f"{BASE}/mcp", http_client=http)
        async with Client(transport) as client:
            listed = await client.list_tools()
            print(len(listed.tools), "tools:", [t.name for t in listed.tools])
            result = await client.call_tool("search_restaurants",
                                            {"max_price": 300, "min_spice": 3})
            print("error:", result.is_error)
            print(result.structured_content)

asyncio.run(main())