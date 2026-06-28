import os
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langchain_mcp_adapters.client import MultiServerMCPClient
from dotenv import load_dotenv

load_dotenv()

model = ChatGoogleGenerativeAI(
    model="gemini-3.1-flash-lite",
    google_api_key=os.environ.get("GEMINI_API_KEY"),
)

# This is the MCP CLIENT. It knows ONE thing: how to start/connect to
# our MCP server (app/mcp_server.py) over stdio. It does NOT know what
# tools exist yet -- that gets discovered at runtime, below.
mcp_client = MultiServerMCPClient({
    "logistics": {
        "command": "python",
        "args": ["-m", "app.mcp_server"],
        "transport": "stdio",
    }
})

# A plain dict used to hold the agent once it's built at startup.
# Why not a global variable directly? Doesn't matter much here, this
# is just a simple way to share state between the lifespan function
# below and the /chat endpoint.
state = {}


# FastAPI's "lifespan" is how you run async setup/teardown code ONCE,
# when the server starts/stops -- not on every request.
# We need this specifically because discovering MCP tools is an
# ASYNC operation (mcp_client.get_tools() must be awaited), and we
# only want to do that discovery once, not on every single /chat call.
# Same principle as Day 10's "build the RAG index once, not per-request."
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ask the MCP server "what tools do you have?"
    # Nothing about calculator/get_shipment_status/search_documents
    # is hardcoded here -- this list comes from the server at runtime.
    tools = await mcp_client.get_tools()
    print(f"Discovered {len(tools)} tools from MCP server: {[t.name for t in tools]}")

    state["agent"] = create_agent(
        model=model,
        tools=tools,
        system_prompt="You are a helpful logistics assistant. Be concise and accurate.",
        checkpointer=InMemorySaver(),
    )
    yield
    # (stdio subprocess cleans up automatically when the app exits)


app = FastAPI(title="Logistics Intelligence Agent", lifespan=lifespan)

# Dev-only: allow the standalone HTML/JS frontend (different origin)
# to call this API. In production you'd lock this down to your real
# frontend's specific domain instead of "*".
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    thread_id: str


class ChatResponse(BaseModel):
    response: str
    trace: list[str] = []


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    agent = state["agent"]
    config = {"configurable": {"thread_id": req.thread_id}}

    # ainvoke = the async version of invoke. We need this because
    # the agent's tools now go through the MCP client, which
    # communicates with the server process asynchronously.
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": req.message}]},
        config=config,
    )

    for m in result["messages"]:
        print(f"[{type(m).__name__}] {getattr(m, 'content', '')} | tool_calls={getattr(m, 'tool_calls', None)}")

    # Build a REAL trace from the actual message trail -- not mocked.
    # Each tool call and its result becomes one entry the frontend
    # can display, even without true live streaming.
    trace = ["Parsing user query"]
    for m in result["messages"]:
        tool_calls = getattr(m, "tool_calls", None)
        if tool_calls:
            for tc in tool_calls:
                trace.append(f"Calling tool: {tc['name']}")
        elif type(m).__name__ == "ToolMessage":
            trace.append("Tool result received")
    trace.append("Generating final answer")

    content = result["messages"][-1].content
    text = content[0]["text"] if isinstance(content, list) else content

    return ChatResponse(response=text, trace=trace)


def sse(data: dict) -> str:
    # Server-Sent Events format: each message MUST be "data: <json>\n\n"
    # -- that exact double-newline is what tells the client "this event
    # is complete."
    return f"data: {json.dumps(data)}\n\n"


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    agent = state["agent"]
    config = {"configurable": {"thread_id": req.thread_id}}

    async def event_generator():
        yield sse({"type": "trace", "text": "Parsing user query"})

        # Initialize to None instead of 0
        seen = None
        final_text = ""

        async for state_update in agent.astream(
            {"messages": [{"role": "user", "content": req.message}]},
            config=config,
            stream_mode="values",
        ):
            msgs = state_update["messages"]
            
            # The first time this yields, it contains the old history + the new user message.
            # We set 'seen' to len(msgs) - 1 to completely skip the old history.
            if seen is None:
                seen = len(msgs) - 1

            new_msgs = msgs[seen:]
            seen = len(msgs)

            for m in new_msgs:
                tool_calls = getattr(m, "tool_calls", None)
                if tool_calls:
                    for tc in tool_calls:
                        yield sse({"type": "trace", "text": f"Calling tool: {tc['name']}"})
                elif type(m).__name__ == "ToolMessage":
                    yield sse({"type": "trace", "text": "Tool result received"})
                elif type(m).__name__ == "AIMessage" and not tool_calls:
                    content = m.content
                    final_text = content[0]["text"] if isinstance(content, list) else content

        yield sse({"type": "trace", "text": "Generating final answer"})
        yield sse({"type": "done", "response": final_text})

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/health")
def health():
    return {"status": "ok"}