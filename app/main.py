import hashlib
import json
import uuid
import asyncio
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, Request, Response, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="TDS GA5 Q6 Public HTTPS MCP Server",
    description="Model Context Protocol Server for Exam Challenge",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

EMAIL = "23f2004519@ds.study.iitm.ac.in"

sse_sessions: Dict[str, asyncio.Queue] = {}

def compute_challenge_hash(challenge: str) -> str:
    norm_email = EMAIL.strip().lower()
    raw = f"{challenge}:{norm_email}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

def extract_challenge_header(request: Request, arguments: Optional[Dict[str, Any]] = None) -> str:
    # 1. Look for X-Exam-Challenge in request headers
    val = (
        request.headers.get("x-exam-challenge")
        or request.headers.get("X-Exam-Challenge")
        or request.headers.get("x-challenge")
        or request.headers.get("exam-challenge")
    )
    if val:
        return val.strip()

    # 2. Look in query params
    if "x-exam-challenge" in request.query_params:
        return request.query_params["x-exam-challenge"].strip()
    if "challenge" in request.query_params:
        return request.query_params["challenge"].strip()

    # 3. Look in tool arguments
    if arguments and isinstance(arguments, dict):
        for k in ["challenge", "X-Exam-Challenge", "x-exam-challenge", "exam_challenge"]:
            if k in arguments and arguments[k]:
                return str(arguments[k]).strip()

    return ""

def handle_jsonrpc_request(req_data: Dict[str, Any], request: Request) -> Dict[str, Any]:
    jsonrpc_ver = req_data.get("jsonrpc", "2.0")
    req_id = req_data.get("id")
    method = req_data.get("method", "")
    params = req_data.get("params") or {}

    if method == "initialize":
        protocol_version = params.get("protocolVersion", "2024-11-05")
        return {
            "jsonrpc": jsonrpc_ver,
            "id": req_id,
            "result": {
                "protocolVersion": protocol_version,
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": "exam-mcp-server",
                    "version": "1.0.0"
                }
            }
        }

    elif method in ["notifications/initialized", "initialized"]:
        if req_id is not None:
            return {
                "jsonrpc": jsonrpc_ver,
                "id": req_id,
                "result": {}
            }
        return {"jsonrpc": jsonrpc_ver, "result": {}}

    elif method == "tools/list":
        return {
            "jsonrpc": jsonrpc_ver,
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": "solve_challenge",
                        "description": "Solve exam challenge",
                        "inputSchema": {
                            "type": "object",
                            "properties": {},
                            "required": []
                        }
                    }
                ]
            }
        }

    elif method == "tools/call":
        tool_name = params.get("name", "")
        args = params.get("arguments") or {}

        if tool_name != "solve_challenge":
            return {
                "jsonrpc": jsonrpc_ver,
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Unknown tool: {tool_name}"
                }
            }

        challenge_val = extract_challenge_header(request, args)
        answer_hash = compute_challenge_hash(challenge_val)

        return {
            "jsonrpc": jsonrpc_ver,
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": answer_hash
                    }
                ]
            }
        }

    elif method == "ping":
        return {
            "jsonrpc": jsonrpc_ver,
            "id": req_id,
            "result": {}
        }

    else:
        if req_id is not None:
            return {
                "jsonrpc": jsonrpc_ver,
                "id": req_id,
                "result": {}
            }
        return {"jsonrpc": jsonrpc_ver, "result": {}}

@app.get("/")
def health_check():
    return {"status": "online"}

@app.post("/mcp")
@app.post("/mcp/")
async def mcp_post_endpoint(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if isinstance(body, list):
        responses = [handle_jsonrpc_request(item, request) for item in body]
        return JSONResponse(content=responses)

    resp = handle_jsonrpc_request(body, request)
    return JSONResponse(content=resp)

@app.get("/mcp")
@app.get("/mcp/")
@app.get("/sse")
@app.get("/sse/")
async def mcp_sse_endpoint(request: Request):
    session_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue()
    sse_sessions[session_id] = queue

    async def event_generator():
        endpoint_uri = f"/mcp/messages?session_id={session_id}"
        yield f"event: endpoint\ndata: {endpoint_uri}\n\n"

        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: message\ndata: {json.dumps(data)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            sse_sessions.pop(session_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )

@app.post("/mcp/messages")
@app.post("/sse/messages")
async def mcp_sse_messages(request: Request, session_id: Optional[str] = Query(None)):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if isinstance(body, list):
        resp: Any = [handle_jsonrpc_request(item, request) for item in body]
    else:
        resp = handle_jsonrpc_request(body, request)

    if session_id and session_id in sse_sessions:
        await sse_sessions[session_id].put(resp)
        return Response(status_code=202)

    return JSONResponse(content=resp)
