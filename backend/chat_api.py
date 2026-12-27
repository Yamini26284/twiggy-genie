"""POST /chat: Genie for the web app. Streams events as Server-Sent Events."""
import asyncio
import json
import logging
import os
from collections import defaultdict

from ratelimit import limit

import httpx2
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from pydantic import BaseModel, Field

from auth import get_user_id
from genie import build_agent, stream_turn

load_dotenv()
router = APIRouter()
bearer = HTTPBearer(auto_error=False)
memory = InMemorySaver()                 # chats are lost when the server restarts
locks = defaultdict(asyncio.Lock)        # one message at a time per chat


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    chat_id: str = Field(min_length=1, max_length=64)


def make_model():
    return ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])


def sse(event):
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


async def events(message, token, thread):
    # Genie reaches the tools over MCP, like any outside assistant, with the user's token
    url = f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"
    try:
        async with locks[thread]:
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"},
                                          timeout=60) as http:
                async with Client(streamable_http_client(url, http_client=http)) as client:
                    tools = (await client.list_tools()).tools
                    agent = build_agent(make_model(), client, tools, memory)
                    async for event in stream_turn(agent, message, thread):
                        yield sse(event)
    except Exception:
        logging.exception("chat failed")
        yield sse({"type": "error",
                   "text": "Genie could not finish that. Please try again or start a new chat."})


@router.post("/chat")
def chat(data: ChatIn, creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    user_id = get_user_id(creds.credentials) if creds else None
    if user_id is None:
        raise HTTPException(status_code=401, detail="Not logged in")
    limit(f"chat:{user_id}", 10)
    limit("chat:all", 30)  # new test users can't get round the per-user limit
    thread = f"{user_id}:{data.chat_id}"  # users can never see each other's chats
    return StreamingResponse(events(data.message, creds.credentials, thread),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})