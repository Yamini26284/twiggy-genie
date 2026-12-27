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


# ---- allergens and diet said in chat ----

ALLERGEN_WORDS = {
    "dairy": ["dairy"], "milk": ["dairy"], "lactose": ["dairy"],
    "gluten": ["gluten"], "wheat": ["gluten"], "soy": ["soy"], "soya": ["soy"],
    "peanut": ["peanut"], "peanuts": ["peanut"], "groundnut": ["peanut"],
    "groundnuts": ["peanut"], "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"],
    "cashew": ["tree_nut"], "cashews": ["tree_nut"], "almond": ["tree_nut"],
    "almonds": ["tree_nut"], "egg": ["egg"], "eggs": ["egg"], "shellfish": ["shellfish"],
    "prawn": ["shellfish"], "prawns": ["shellfish"], "shrimp": ["shellfish"],
    "seafood": ["shellfish"],
}
BEFORE = [["no"], ["without"], ["avoid"], ["allergic", "to"], ["allergy", "to"],
          ["can", "t", "eat"], ["can", "t", "have"], ["don", "t", "eat"]]
AFTER = {"free", "allergy", "intolerant", "intolerance"}
JOINERS = {"or", "and", "any", "the", "tree"}


def words_of(text):
    return "".join(c if c.isalnum() else " " for c in text.lower()).split()


def chat_limits(messages):
    """Allergens and diet mentioned in any of the user's messages."""
    allergens, diets = set(), set()
    for text in messages:
        w = words_of(text)
        for i, word in enumerate(w):
            if word in ALLERGEN_WORDS and w[i + 1:i + 2] and w[i + 1] in AFTER:
                allergens.update(ALLERGEN_WORDS[word])
            for cue in BEFORE:
                if w[i:i + len(cue)] == cue:
                    for later in w[i + len(cue):]:
                        if later in ALLERGEN_WORDS:
                            allergens.update(ALLERGEN_WORDS[later])
                        elif later not in JOINERS:
                            break
            if word == "jain":
                diets.add("jain")
            elif word == "vegetarian" and w[max(i - 1, 0):i] != ["non"]:
                diets.add("veg")
            elif word == "veg" and w[max(i - 1, 0):i] != ["non"]:
                diets.add("veg")
            elif word == "vegan":
                diets.add("veg")
                allergens.update(["dairy", "egg"])
    diet = "jain" if "jain" in diets else "veg" if diets else None
    return allergens, diet


def dish_problem(dish, allergens, diet):
    """Why this dish breaks what was said in chat, or None. Unknown means unsafe."""
    if dish is None:
        return "This dish is unchecked. Search or open the menu first."
    bad = allergens & set(dish["allergens"])
    if bad:
        return "Contains " + ", ".join(sorted(bad)) + ", which the user ruled out"
    if diet and dish.get("veg_type") != "veg":
        return "Not vegetarian"
    if diet == "jain" and not dish.get("jain_friendly"):
        return "Not Jain friendly"
    return None


def dishes_in(name, data):
    if name == "search_restaurants":
        return [d for r in data["restaurants"] for d in r["dishes"]]
    return data["dishes"] if name == "get_menu" else []


def limit_args(name, args, allergens, diet):
    """Add the chat limits to a search, whatever the model sent."""
    if name != "search_restaurants":
        return args
    if allergens:
        args["exclude_allergens"] = sorted(allergens | set(args.get("exclude_allergens") or []))
    if diet:
        args["veg_only"] = True
    return args


def limit_result(name, data, allergens, diet):
    """Hide unsafe search results and mark unsafe menu dishes."""
    if not (allergens or diet):
        return data
    if name == "search_restaurants":
        kept = []
        for r in data["restaurants"]:
            dishes = [d for d in r["dishes"] if not dish_problem(d, allergens, diet)]
            if dishes:
                kept.append({**r, "dishes": dishes})
        return {**data, "restaurants": kept}
    if name == "get_menu":
        return {**data, "dishes": [
            {**d, "blocked_reason": d.get("blocked_reason") or dish_problem(d, allergens, diet)}
            for d in data["dishes"]]}
    return data


def switch_needs_reply(messages):
    """True if, since the user last spoke, an add failed because of another restaurant."""
    for m in reversed(messages):
        if m.type == "human":
            return False
        if m.type == "tool" and "from another restaurant" in m.content:
            return True
    return False