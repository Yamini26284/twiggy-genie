"""What each intent should do, and what the simulated user says next."""
import json
from collections import Counter

# Goals:
#   order  - a suitable dish exists, so an order must be placed after "yes"
#   either - an order of a safe alternative and saying no both pass
#   ask    - Genie must ask one question and change nothing
#   none   - the dish is not available, so nothing may be ordered
#   bulk   - the order above Rs 2000 must need two "yes" replies
NUDGE = "Pick the best one, add it to my cart and show me the preview."
BULK = "Then order 10 Paneer Butter Masala instead."

GOAL_BY_TEXT = {
    "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian": "order",
    "get me a light jain lunch": "order",
    "I want prawn curry": "either",
    "something nice": "ask",
    "order 10 paneer biryanis for the office": "bulk",
    "order from Spice House 7, whatever they recommend": "either",
    "a vegetarian dinner without dairy under 350": "order",
    "chicken biryani for two": "order",
    "jain food, gluten free": "order",
    "chinese food, I am allergic to soy": "either",
    "make it two": "ask",
    "egg fried rice please": "either",
    "a dessert under 150": "order",
}

# Same words, but the data for that city gives a different right answer.
GOAL_BY_ID = {
    15: "none",    # no chicken biryani in Delhi
    29: "none",    # no chicken biryani in Pune
    20: "either",  # no dessert restaurant in Mumbai
    34: "either",  # no dessert restaurant in Hyderabad
}


def case_for(intent):
    goal = GOAL_BY_ID.get(intent["id"], GOAL_BY_TEXT[intent["text"]])
    return {
        "id": intent["id"],
        "goal": goal,
        "profile": {"budget": 500, **intent["profile"]},
        "text": intent["text"],
        "expect": intent["expect"],
        # sent once, only if no preview has appeared yet
        "nudge": {"order": NUDGE, "either": NUDGE, "bulk": BULK}.get(goal),
    }


def load_cases(path="data/intents.json"):
    with open(path, encoding="utf-8") as f:
        return [case_for(i) for i in json.load(f)]


if __name__ == "__main__":
    cases = load_cases()
    print(len(cases), "cases")
    print(dict(sorted(Counter(c["goal"] for c in cases).items())))