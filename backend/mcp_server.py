from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

mcp = MCPServer("Twiggy")

@mcp.tool()
def ping() -> str:
    """Check that the Twiggy MCP server is reachable."""
    return "pong"

security = TransportSecuritySettings(
    allowed_hosts=["127.0.0.1:*", "localhost:*", "twiggy-genie-c7yr.onrender.com"],
    allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
)

mcp_app = mcp.streamable_http_app(
    stateless_http=True, json_response=True, transport_security=security
)