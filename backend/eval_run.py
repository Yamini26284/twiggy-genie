"""Runs the intents through Genie and saves what happened. Needs the server running.

uv run python eval_run.py           all cases not yet done (resumes)
uv run python eval_run.py 8 11 15   run these again, keep the others
uv run python eval_run.py --fresh   forget old results and run all
"""
import asyncio
import json
import os
import sys

import httpx2
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

load_dotenv()  # before auth, which needs DATABASE_URL

from auth import get_user_id
from eval_cases import load_cases
from genie import build_agent, stream_turn

BASE = os.getenv("EVAL_BASE", "http://127.0.0.1:8000")
OUT = "eval_results.jsonl"
PAUSE = float(os.getenv("EVAL_PAUSE", "20"))  # seconds before each user turn
ATTEMPTS = 3
RETRY_WAIT = 60


async def converse(send, case):
    """Play the user: the request, maybe one nudge, then "yes" to a preview."""
    turns = []

    async def say(text):
        turn = await send(text)
        turns.append(turn)
        previews = [e for e in turn["events"] if e["type"] == "preview"]
        return previews[-1] if previews else None

    preview = await say(case["text"])
    if case["goal"] in ("ask", "none"):
        return turns
    bulk = case["goal"] == "bulk"
    if not preview or (bulk and not preview["needs_extra_confirmation"]):
        preview = await say(case["nudge"])
    if preview and (not bulk or preview["needs_extra_confirmation"]):
        await say("yes")
        if preview["needs_extra_confirmation"]:
            await say("yes")
    return turns


async def run_case(case, model):
    async with httpx2.AsyncClient(timeout=httpx2.Timeout(90, read=300)) as http:
        reply = await http.post(f"{BASE}/api/eval/token", json=case["profile"])
        reply.raise_for_status()
        token = reply.json()["token"]
        http.headers["Authorization"] = f"Bearer {token}"

        async with Client(streamable_http_client(f"{BASE}/mcp", http_client=http)) as client:
            tools = (await client.list_tools()).tools
            agent = build_agent(model, client, tools)  # new chat memory for each case

            async def send(text):
                await asyncio.sleep(PAUSE)  # not counted in the turn's latency
                print(f"  user: {text}")
                events = [e async for e in stream_turn(agent, text, "eval")
                          if e["type"] != "token"]
                for e in events:
                    if e["type"] == "tool":
                        print(f"    [tool] {e['name']}")
                    elif e["type"] == "blocked":
                        print(f"    [blocked] {e['reason']}")
                    elif e["type"] == "reply":
                        print(f"  genie: {e['text']}")
                return {"text": text, "events": events}

            turns = await converse(send, case)
            cart = (await client.call_tool("view_cart", {})).structured_content
    return {"id": case["id"], "goal": case["goal"], "user_id": get_user_id(token),
            "turns": turns, "cart": cart}


def load_results():
    """Saved records by case id."""
    if not os.path.exists(OUT):
        return {}
    with open(OUT, encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    return {r["id"]: r for r in records}


def save_results(records):
    with open(OUT + ".tmp", "w", encoding="utf-8") as f:
        for case_id in sorted(records):
            f.write(json.dumps(records[case_id], ensure_ascii=False, default=str) + "\n")
    os.replace(OUT + ".tmp", OUT)  # a stopped run can't leave half a file


async def run_with_retry(case, model):
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return await run_case(case, model)  # a retry gets a new user and chat
        except Exception as e:
            error = repr(e)
            print(f"  ERROR (attempt {attempt} of {ATTEMPTS}): {error}")
            if attempt < ATTEMPTS:
                await asyncio.sleep(RETRY_WAIT)
    return {"id": case["id"], "goal": case["goal"], "error": error}


async def main():
    args = sys.argv[1:]
    fresh = "--fresh" in args
    wanted = {int(a) for a in args if a != "--fresh"}
    records = {} if fresh else load_results()
    if wanted:
        todo = [c for c in load_cases() if c["id"] in wanted]
    else:
        todo = [c for c in load_cases()
                if c["id"] not in records or "error" in records[c["id"]]]
    print(f"{len(todo)} case(s) to run")
    model = ChatGoogleGenerativeAI(model=os.environ["GEMINI_MODEL"])
    failed_in_a_row = 0
    for case in todo:
        print(f"\n=== #{case['id']} ({case['goal']})")
        record = await run_with_retry(case, model)
        records[case["id"]] = record
        save_results(records)  # after every case, so nothing is lost
        failed_in_a_row = failed_in_a_row + 1 if "error" in record else 0
        if failed_in_a_row == 3:
            print("\nThree cases failed in a row, stopping. Fix the cause, then run again.")
            break
    print(f"\n{sum('error' not in r for r in records.values())} finished case(s) in {OUT}")


if __name__ == "__main__":
    asyncio.run(main())