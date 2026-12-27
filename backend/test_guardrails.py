import pytest

from guardrails import after_tool, chat_limits, check_order, dish_problem, is_yes


def preview(high=False):
    data = {"confirmation_id": "abc", "needs_extra_confirmation": high}
    return after_tool("preview_order", data, None, turn=1)


def test_only_a_clear_yes():
    assert is_yes("Yes!")
    assert not is_yes("yes but make it two")
    assert not is_yes("no")


def test_needs_yes_in_the_next_message():
    assert check_order(preview(), "abc", 1, "yes")[0]  # same message as the preview
    assert check_order(preview(), "abc", 3, "yes")[0]  # too late
    assert check_order(preview(), "wrong", 2, "yes")[0]
    assert check_order(preview(), "abc", 2, "yes")[0] is None


def test_large_order_needs_two_yes():
    error, pending = check_order(preview(high=True), "abc", 2, "yes")
    assert error
    assert check_order(pending, "abc", 2, "yes")[0]  # one message can't count twice
    assert check_order(pending, "abc", 3, "yes")[0] is None


def test_cart_change_cancels_approval():
    assert after_tool("add_to_cart", {}, preview(), turn=1) is None


@pytest.mark.parametrize("text, allergens, diet", [
    ("no peanuts please", {"peanut"}, None),
    ("I'm allergic to nuts", {"peanut", "tree_nut"}, None),
    ("without dairy or gluten", {"dairy", "gluten"}, None),
    ("something gluten-free and vegetarian", {"gluten"}, "veg"),
    ("jain food", set(), "jain"),
    ("non veg is fine", set(), None),
    ("no, add the egg curry", set(), None),
])
def test_chat_limits(text, allergens, diet):
    assert chat_limits([text]) == (allergens, diet)


def test_unsafe_or_unknown_dish():
    paneer = {"allergens": ["dairy"], "veg_type": "veg", "jain_friendly": False}
    assert dish_problem(paneer, {"dairy"}, None)
    assert dish_problem(paneer, set(), "jain")
    assert dish_problem(None, {"dairy"}, None)
    assert dish_problem(paneer, {"peanut"}, "veg") is None

def test_mcp_never_returns_descriptions():
    from mcp_server import Dish, Menu, MenuDish, Restaurant
    for model in (Dish, Menu, MenuDish, Restaurant):
        assert "description" not in model.model_fields