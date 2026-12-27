from contextvars import ContextVar

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from auth import get_user_id
from services import view_profile

mcp = MCPServer("Twiggy")
current_user_id: ContextVar[int] = ContextVar("current_user_id")


class Profile(BaseModel):
    name: str
    city: str
    diet: str
    allergens: list[str]
    budget: int


@mcp.tool()
def whoami() -> Profile:
    """Show the logged-in user's city, diet, allergens and budget."""
    return Profile(**view_profile(current_user_id.get()))


class RequireToken:
    """Rejects any MCP request without a valid bearer token."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        scheme, _, token = Headers(scope=scope).get("authorization", "").partition(" ")
        user_id = None
        if scheme.lower() == "bearer" and token:
            user_id = await run_in_threadpool(get_user_id, token)
        if user_id is None:
            response = JSONResponse({"error": "Not logged in"}, status_code=401,
                                    headers={"WWW-Authenticate": "Bearer"})
            return await response(scope, receive, send)
        current_user_id.set(user_id)
        await self.app(scope, receive, send)


security = TransportSecuritySettings(
    allowed_hosts=["127.0.0.1:*", "localhost:*", "twiggy-genie-c7yr.onrender.com"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
)

mcp_app = RequireToken(mcp.streamable_http_app(
    stateless_http=True, json_response=True, transport_security=security
))