"""Rules the model cannot talk its way around."""

YES = {"yes", "yes please", "yes place it", "yes place the order", "confirm",
       "place it", "place the order", "ok place it", "haan", "haan ji"}
CART_TOOLS = {"add_to_cart", "update_cart_item", "remove_from_cart"}


def is_yes(text):
    words = "".join(c if c.isalnum() else " " for c in text.lower()).split()
    return " ".join(words) in YES  # the whole message, so "yes but..." is not a yes


def after_tool(name, data, pending, turn):
    """What is waiting for approval after a tool call succeeded."""
    if name == "preview_order":
        return {"id": data["confirmation_id"], "turn": turn,
                "high": data["needs_extra_confirmation"], "first_yes": False}
    if name in CART_TOOLS or name == "place_order":
        return None
    return pending


def check_order(pending, confirmation_id, turn, text):
    """Returns (error or None, pending). turn counts the user's messages."""
    if not pending or pending["id"] != confirmation_id:
        return "Call preview_order first and show the user the result.", pending
    if turn != pending["turn"] + 1 or not is_yes(text):
        return ("The user has not approved this preview. Ask them to reply yes. "
                "If they said something else since the preview, preview again."), pending
    if pending["high"] and not pending["first_yes"]:
        return ("This is a large order. Ask the user to reply yes once more."), \
               {**pending, "first_yes": True, "turn": turn}
    return None, pending