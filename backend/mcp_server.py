from contextvars import ContextVar

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from auth import get_user_id
from typing import Annotated
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
import services
from services import Allergen

mcp = MCPServer("Twiggy")
current_user_id: ContextVar[int] = ContextVar("current_user_id")

Spice = Annotated[int | None, Field(ge=0, le=5)]

class Dish(BaseModel):
    id: str
    name: str
    price: int
    rating: float
    spice_level: int
    allergens: list[str]
    eta_minutes: int | None = None

class Restaurant(BaseModel):
    id: str
    name: str
    cuisine: str
    rating: float
    eta_minutes: int
    dishes: list[Dish]

class SearchResult(BaseModel):
    restaurants: list[Restaurant]

class MenuDish(BaseModel):
    id: str
    name: str
    price: int
    rating: float
    spice_level: int
    allergens: list[str]
    veg_type: str
    blocked_reason: str | None

class Menu(BaseModel):
    restaurant_id: str
    name: str
    is_open: bool
    dishes: list[MenuDish]

class CartLine(BaseModel):
    id: str
    name: str
    price: int
    quantity: int

class Cart(BaseModel):
    items: list[CartLine]
    total: int

@mcp.tool()
def search_restaurants(
    dish_name: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: Spice = None,
    max_spice: Spice = None,
    exclude_allergens: list[Allergen] | None = None,
) -> SearchResult:
    """Find open restaurants in the user's city, each with up to 3 matching dishes.
    The user's saved diet and allergens are always applied. max_price is per dish in
    rupees and defaults to the user's budget. min_rating is the restaurant rating.
    Spice runs from 0 to 5; for "spicy" use min_spice=3. Put allergens mentioned in
    this request in exclude_allergens; it filters this search only."""
    found = services.search_restaurants(
        current_user_id.get(), min_rating, q=dish_name, cuisine=cuisine,
        veg_only=veg_only, max_price=max_price, max_eta=max_eta_minutes,
        min_spice=min_spice, max_spice=max_spice, exclude_allergens=exclude_allergens,
    )
    return SearchResult(restaurants=found)

@mcp.tool()
def get_menu(restaurant_id: str) -> Menu:
    """Full menu of one restaurant. A dish with a blocked_reason breaks the user's
    diet or allergies and must not be offered. Dish names can repeat, so use ids."""
    try:
        return Menu(**services.get_menu(current_user_id.get(), restaurant_id))
    except ValueError as e:
        raise ToolError(str(e))

@mcp.tool()
def view_cart() -> Cart:
    """Items and total (rupees) in the user's cart."""
    return Cart(**services.view_cart(current_user_id.get()))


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