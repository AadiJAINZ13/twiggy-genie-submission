"""Deterministic specialist orchestration; no model-selected tools or extra LLM calls."""
from dataclasses import dataclass
from types import MappingProxyType
from .planner import Blocked


@dataclass(frozen=True)
class Specialist:
    name: str
    tools: frozenset[str]

    async def invoke(self, client, name, arguments):
        if name not in self.tools:
            raise Blocked("Agent capability denied. No action sent.")
        return await client.call_tool(name, arguments)


def worker(name, *tools):
    return Specialist(name, frozenset(tools))


SPECIALISTS = (
    worker("Search", "search_restaurants", "get_menu", "search_dishes"),
    worker("Discovery", "semantic_search", "suggest_alternatives", "graph_search", "negotiation_options", "what_if_compare"),
    worker("Recommendation", "recommend_dishes", "pareto_search", "feedback_recommend"),
    worker("Meal planner", "plan_meal"),
    worker("Memory", "save_search_memory", "get_search_memory", "delete_search_memory", "record_feedback", "clear_feedback"),
    worker("Cart", "view_cart", "get_cart", "add_to_cart", "update_cart", "clear_cart", "add_meal"),
    worker("Cart optimization", "compare_cart", "swap_cart"),
    worker("Checkout", "preview_order", "place_order"),
    worker("Safety", "cancel_preview", "recover_checkout"),
    worker("Order status", "get_order_status", "track_order"),
    worker("Order cancellation", "cancel_order"),
)
TOOL_OWNERS = MappingProxyType({tool: w for w in SPECIALISTS for tool in w.tools})
SEARCH = frozenset(("search_dishes", "semantic_search", "recommend_dishes", "graph_search", "pareto_search", "feedback_recommend"))
# Routes are selected by the existing deterministic command handlers, never by an LLM.
ROUTES = MappingProxyType({
    "guard": frozenset(),
    "search": SEARCH,
    "alternatives": frozenset(("get_cart", "suggest_alternatives")),
    "recommend": frozenset(("recommend_dishes",)),
    "feedback_recommend": frozenset(("feedback_recommend",)),
    "feedback_record": frozenset(("record_feedback",)),
    "feedback_clear": frozenset(("clear_feedback",)),
    "pareto": frozenset(("pareto_search",)),
    "negotiate": frozenset(("negotiation_options","get_cart")),
    "what_if": frozenset(("what_if_compare","get_cart")),
    "negotiation_accept": frozenset(("negotiation_options","get_cart","search_dishes")),
    "discover": frozenset(("semantic_search",)),
    "graph_discover": frozenset(("graph_search",)),
    "save_memory": frozenset(("get_cart", "save_search_memory")),
    "delete_memory": frozenset(("delete_search_memory",)),
    "recall_memory": frozenset(("get_cart", "get_search_memory", "search_dishes")),
    "plan_meal": frozenset(("get_cart", "plan_meal")),
    "select_meal": frozenset(("get_cart", "add_meal")),
    "status": frozenset(("get_order_status",)),
    "compare_cart": frozenset(("get_cart", "compare_cart")),
    "swap_cart": frozenset(("get_cart", "swap_cart")),
    "cart": frozenset(("get_cart",)),
    "clear_cart": frozenset(("get_cart", "clear_cart")),
    "preview": frozenset(("get_cart", "preview_order")),
    "select_dish": frozenset(("get_cart", "add_to_cart")),
    "edit_cart": frozenset(("get_cart", "update_cart")),
    "confirm": frozenset(("place_order",)),
    "recover_checkout": frozenset(("recover_checkout",)),
    "observe": frozenset(("get_cart", "get_order_status")),
})


def owner_name(tool):
    return TOOL_OWNERS[tool].name if tool in TOOL_OWNERS else "Unknown"


class Orchestrator:
    def __init__(self):
        self.route = "observe"
        self.last_route = "observe"
        self.events = []

    def begin(self):
        if self.route != "observe":
            raise Blocked("Wait for the previous turn.")
        self.events = []
        self.route = self.last_route = "guard"

    def select(self, route):
        # Exactly one command route per turn.
        if self.route != "guard" or route not in ROUTES or route in ("guard", "observe"):
            raise Blocked("Invalid agent route. No action sent.")
        self.route = self.last_route = route

    def end(self):
        self.route = "observe"

    def authorize(self, tool):
        # Internal quote cancellation is permitted only during a user turn.
        allowed = tool in ROUTES[self.route] or (self.route != "observe" and tool == "cancel_preview")
        if not allowed or tool not in TOOL_OWNERS:
            raise Blocked("Agent capability denied. No action sent.")
        return TOOL_OWNERS[tool]

    async def dispatch(self, client, tool, arguments):
        specialist = self.authorize(tool)
        event = {"agent": specialist.name, "tool": tool, "route": self.route, "state": "running"}
        self.events.append(event)
        try:
            result = await specialist.invoke(client, tool, arguments)
            event["state"] = "failed" if result.isError else "done"
            return result
        except BaseException:
            event["state"] = "failed"
            raise
