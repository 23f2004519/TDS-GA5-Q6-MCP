import hashlib
from contextvars import ContextVar
from mcp.server.mcpserver import MCPServer, Context
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

current_headers: ContextVar[dict] = ContextVar("current_headers", default={})

EMAIL = "23f2004519@ds.study.iitm.ac.in"

def compute_challenge_hash(challenge: str) -> str:
    norm_email = EMAIL.strip().lower()
    raw = f"{challenge}:{norm_email}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

mcp_server = MCPServer("exam-mcp-server")

@mcp_server.tool(name="solve_challenge", description="Solve exam challenge")
async def solve_challenge(ctx: Context = None) -> str:
    challenge = ""
    if ctx and getattr(ctx, "request_context", None) and getattr(ctx.request_context, "request", None):
        h = ctx.request_context.request.headers
        challenge = (
            h.get("x-exam-challenge")
            or h.get("X-Exam-Challenge")
            or h.get("x-challenge")
            or h.get("exam-challenge")
            or ""
        )
    if not challenge:
        h = current_headers.get({})
        challenge = (
            h.get("x-exam-challenge")
            or h.get("X-Exam-Challenge")
            or h.get("x-challenge")
            or h.get("exam-challenge")
            or ""
        )
    return compute_challenge_hash(challenge)

# Ensure inputSchema matches {"type": "object", "properties": {}, "required": []}
for t in mcp_server._tool_manager.list_tools():
    t.parameters = {"type": "object", "properties": {}, "required": []}

sec = TransportSecuritySettings(enable_dns_rebinding_protection=False)
app = mcp_server.streamable_http_app(
    streamable_http_path="/mcp",
    transport_security=sec,
    json_response=True,
    stateless_http=True
)

class HeaderMiddleware:
    def __init__(self, inner_app):
        self.inner_app = inner_app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h_dict = {
                k.decode("latin1").lower(): v.decode("latin1")
                for k, v in scope.get("headers", [])
            }
            token = current_headers.set(h_dict)
            try:
                await self.inner_app(scope, receive, send)
            finally:
                current_headers.reset(token)
        else:
            await self.inner_app(scope, receive, send)

app.add_middleware(HeaderMiddleware)

async def root(request):
    return JSONResponse({"status": "online"})

app.add_route("/", root, methods=["GET"])
