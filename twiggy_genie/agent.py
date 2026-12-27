"""One instance per signed-in conversation. Writes use explicit commands only."""
import re
from twiggy_guardrails.intents import normalize
from step10.context import refine
from .planner import Blocked, Plan, ProviderUnavailable, plan_search
from .orchestrator import Orchestrator
from twiggy_recovery.policy import dispatch_with_policy, TRANSIENT_ERRORS
from twiggy_meals.chat import parse as parse_meal, HELP as MEAL_HELP
from twiggy_semantic.chat import parse as parse_discover
from twiggy_recommend.chat import parse as parse_recommend
from twiggy_pareto.chat import parse as parse_pareto
from twiggy_negotiate.consent import accepted_plan
from twiggy_whatif.scenario import parse as parse_whatif, HELP as WHATIF_HELP
from twiggy_explain.inspector import decision, AVAILABILITY_STAGES


class Genie:
    def __init__(self,client,lat,lng,use_model=False):
        self.client = client
        self.point = {"lat":lat,"lng":lng}
        self.use_model = use_model
        self.options = []
        self.filters = {}
        self.quote = None
        self.second = False
        self.second_challenge = None
        self.order_id = None
        self.trace = []
        self.remembered = None
        self.meals = []
        self.meal_request = None
        self.semantic_phrase=None
        self.graph_mode=False
        self.pareto_mode=False
        self.recommend_mode = None
        self.last_recommendation_mode = None
        self.alternative_ready = False
        self.alternative_mode = False
        self.pending_local = None
        self.planner_mode = "not_used"
        self.provider_issue = None
        self.model_route = {}
        self.router = Orchestrator()
        self.cart_offer = None
        self.negotiation_offer = None
        self.pair_offer = None
        self.decision_report = None
        self.recovery_quote = None
        self.read_retries = 0

    def _retry(self):
        self.read_retries += 1

    def _uncertain(self,name,args):
        if name in ("place_order","cancel_preview","recover_checkout"):
            self.recovery_quote=args["quote_id"]
            self.quote=None
            self.second=False
            self.second_challenge=None
        self.options=[]
        self.meals=[]
        self.meal_request=None
        self.cart_offer=None
        self.negotiation_offer=None
        self.alternative_ready=False
        self.alternative_mode=False
        if name in ("add_to_cart","update_cart","add_meal","clear_cart","swap_cart"):
            self.remembered=None
            self.filters={}
            self.semantic_phrase=None
            self.graph_mode=False
            self.pareto_mode=False
            self.recommend_mode=None

    async def _dispatch_once(self,name,**kwargs):
        self.trace.append(name)
        return await self.router.dispatch(self.client,name,kwargs)

    async def call(self,name,**kwargs):
        self.router.authorize(name)
        try:
            result=await dispatch_with_policy(self._dispatch_once,name,kwargs,self._retry,self._uncertain)
        except TRANSIENT_ERRORS:
            if self.recovery_quote:
                raise Blocked("Checkout outcome uncertain. Type recover checkout; do not confirm again.") from None
            raise Blocked("Connection interrupted. No automatic write replay. Check the cart before retrying.") from None
        data=result.structuredContent or {}
        if not isinstance(data,dict):
            if name in ("place_order","cancel_preview","recover_checkout"):
                self._uncertain(name,kwargs)
            raise Blocked("Invalid tool response. Check cart or recover checkout.")
        if result.isError:
            if name in ("place_order","cancel_preview") and (type(data.get("status")) is not int or data["status"]>=500):
                self._uncertain(name,kwargs)
            if self.recovery_quote:
                raise Blocked("Checkout outcome uncertain. Type recover checkout; do not confirm again.")
            raise Blocked(data.get("error","Tool rejected request. Check cart before retry."))
        return data

    async def recover_checkout(self):
        self.router.select("recover_checkout")
        if not self.recovery_quote:
            return "No uncertain checkout in this session."
        result=await self.call("recover_checkout",quote_id=self.recovery_quote)
        outcome=result.get("resolution")
        if outcome=="placed":
            order=result.get("order")
            if not isinstance(order,dict) or not isinstance(order.get("order_id"),str) or not order["order_id"] or not isinstance(order.get("status"),str):
                raise Blocked("Recovery result invalid. Keep checkout on hold and try recover checkout.")
            self.order_id=order["order_id"]
            answer=f"Recovered existing simulated order {self.order_id} | {order['status']}. No new order sent."
        elif outcome=="not_placed":
            answer="Previous checkout not placed; exact quote revoked. Review the cart and clear it before starting a new search."
        else:
            raise Blocked("Recovery result invalid. Keep checkout on hold and try recover checkout.")
        self.recovery_quote=None
        self.remembered=None
        self.filters={}
        self.options=[]
        self.semantic_phrase=None
        self.graph_mode=False
        self.pareto_mode=False
        self.recommend_mode=None
        return answer

    @staticmethod
    def lines(cart):
        if cart.get("blocked"):
            return cart["blocked"]+"; use clear to reset."
        return " | ".join(f"{i['quantity']} x {i['name']}" for i in cart["items"])+f" | INR {cart['total_inr']}"

    def verify(self,cart):
        if cart.get("blocked"):
            raise Blocked(cart["blocked"])
        if not cart["items"]:
            raise Blocked("Cart empty. Search and select a dish first.")
        state = (cart["revision"],[(i["dish_id"],i["quantity"],i["unit_inr"]) for i in cart["items"]])
        if state!=self.remembered:
            raise Blocked("Cart changed outside this chat. Review cart, then clear and select again.")
        for i in cart["items"]:
            if set(i["allergens"]).intersection(self.filters["exclude"]):
                raise Blocked("Allergen conflict. Clear cart and search again.")

    async def invalidate_preview(self):
        quote = self.quote
        self.quote = None
        self.second = False
        self.second_challenge = None
        if quote:
            await self.call("cancel_preview",quote_id=quote["quote_id"])

    async def turn(self,text):
        if not re.fullmatch(r"accept both [0-9]{1,8} [0-9]{1,4}",text.strip().lower()):
            self.pair_offer=None
        self.router.begin()
        try:
            return await self._guarded_turn(text)
        finally:
            self.router.end()

    async def _guarded_turn(self,text):
        self.trace=[]
        self.read_retries=0
        self.decision_report=None
        self.planner_mode="not_used"
        self.provider_issue=None
        self.model_route={}
        if not re.fullmatch(r"accept (?:budget|eta) [0-9]{1,8}",text.strip().lower()):
            self.negotiation_offer=None
        if not re.fullmatch(r"switch [1-5]",text.strip().lower()):
            self.cart_offer=None
        if text.strip().lower()!="retry local":
            self.pending_local=None
        try:
            try:
                normalize(text)
            except ValueError:
                self.cart_offer=None
                self.options=[]
                self.alternative_ready=False
                self.alternative_mode=False
                self.meals=[]
                self.meal_request=None
                await self.invalidate_preview()
                return "Unsupported characters. No order sent. Review again before confirming."
            text=text.strip().lower()
            if not text or len(text)>600:
                await self.invalidate_preview()
                self.cart_offer=None
                self.options=[]
                self.alternative_ready=False
                self.alternative_mode=False
                self.meals=[]
                self.meal_request=None
                return "Please enter 1-600 characters. Review again before confirming."
            if self.recovery_quote:
                if text=="recover checkout":
                    return await self.recover_checkout()
                if text=="cart":
                    self.router.select("cart")
                    return self.lines(await self.call("get_cart"))+" | Checkout outcome uncertain. Type recover checkout."
                return "Checkout outcome uncertain. Type recover checkout before any new action. No order sent by this turn."
            if text=="recover checkout":
                return await self.recover_checkout()
            if text=="what if" or text.startswith("what if "):
                self.alternative_ready=False
                return await self.what_if(text)
            if not re.fullmatch(r"add meal [1-3]", text):
                self.meals = []
                self.meal_request = None
            return await self._turn(text)
        except Blocked as error:
            self.negotiation_offer=None
            self.cart_offer=None
            self.alternative_ready=False
            self.alternative_mode=False
            self.options=[]
            try:
                await self.invalidate_preview()
            except Blocked:
                return "Checkout cancellation could not be verified. Never reuse the previous quote."
            return str(error)

    async def _turn(self,text):
        if text in ("confirm","confirm again"):
            self.router.select("confirm")
            if not self.quote:
                return "Preview first. No order sent."
            if text!=("confirm again" if self.second else "confirm"):
                return "Check the confirmation prompt. No order sent."
            params=dict(quote_id=self.quote["quote_id"],confirmed=True)
            if self.second:
                params["confirmation_challenge"]=self.second_challenge
            order=await self.call("place_order",**params)
            if order.get("requires_second_confirmation"):
                if (self.second or order.get("quote_id")!=self.quote["quote_id"] or
                    order.get("total_inr")!=self.quote["total_inr"] or
                    not isinstance(order.get("confirmation_challenge"),str) or
                    not re.fullmatch(r"[A-Za-z0-9_-]{32}",order["confirmation_challenge"])):
                    self._uncertain("place_order",params)
                    raise Blocked("Invalid confirmation response. Type recover checkout.")
                self.second=True
                self.second_challenge=order["confirmation_challenge"]
                return "Above INR 2000. Type CONFIRM AGAIN to approve this total."
            if (not isinstance(order.get("order_id"),str) or not order["order_id"]
                    or not isinstance(order.get("status"),str) or order.get("total_inr")!=self.quote["total_inr"]):
                self._uncertain("place_order",params)
                raise Blocked("Checkout response invalid. Type recover checkout.")
            self.quote=None
            self.second=False
            self.second_challenge=None
            self.remembered=None
            self.options=[]
            self.filters={}
            self.alternative_mode=False
            self.alternative_ready=False
            self.semantic_phrase=None
            self.graph_mode=False
            self.pareto_mode=False
            self.recommend_mode=None
            self.order_id=order["order_id"]
            return f"Simulated order {self.order_id} | {order['status']} | INR {order['total_inr']}"
        await self.invalidate_preview()
        if text=="retry local":
            self.router.select("search")
            previous=self.pending_local
            self.pending_local=None
            if not previous or self.remembered or self.filters:
                return "No pending AI search to retry locally. Start a new search."
            # Explicit user opt-in; still read-only, and review filters before selection.
            self.planner_mode="local_fallback"
            plan=await plan_search(previous,False)
            answer=await self.search(plan)
            return answer+" | Local fallback: review every extracted filter. Re-enter the request if any preference is missing."
        approval=re.fullmatch(r"accept (budget|eta) ([0-9]{1,8})",text)
        if approval:
            self.router.select("negotiation_accept")
            offer=self.negotiation_offer
            self.negotiation_offer=None
            if not offer or offer[0]!=self.filters or self.remembered:
                return "No current negotiation offer. Type negotiate again."
            cart=await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart first. No change."
            fresh=await self.call("negotiation_options",**self.filters,**self.point)
            field="max_total" if approval[1]=="budget" else "max_eta"
            plan=accepted_plan(self.filters,offer,field,int(approval[2]),fresh)
            return await self.search(plan)
        pair=re.fullmatch(r"accept both ([0-9]{1,8}) ([0-9]{1,4})",text)
        if pair:
            self.router.select("negotiation_accept")
            offer,self.pair_offer=self.pair_offer,None
            values=(int(pair[1]),int(pair[2]))
            if not offer or offer[0]!=self.filters or values not in offer[1] or self.remembered:
                return "No current matching pair. Type negotiate again."
            cart=await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the cart before changing limits."
            fresh=await self.call("negotiation_options",**self.filters,**self.point)
            if fresh["baseline_count"] or values not in {(p["max_total"],p["max_eta"]) for p in fresh.get("joint",[])}:
                return "Offers changed. Type negotiate again."
            return await self.search(Plan.model_validate({**self.filters,"max_total":values[0],"max_eta":values[1]}))
        if text=="negotiate":
            self.router.select("negotiate")
            if (not self.filters or self.options or self.remembered or self.semantic_phrase
                    or self.pareto_mode or self.recommend_mode is not None or self.alternative_mode):
                return "Run a literal search with no matches first. No constraints changed."
            cart=await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before negotiating. No change."
            result=await self.call("negotiation_options",**self.filters,**self.point)
            self.decision_report=decision("negotiation",result)
            if result["baseline_count"]:
                return "Current filters now have matches. Run the search again. No constraints changed."
            proposals=result["proposals"]
            if not proposals and result.get("joint"):
                pairs=[(p["max_total"],p["max_eta"]) for p in result["joint"][:3]]
                self.pair_offer=(self.filters.copy(),pairs)
                lines=[f"INR {c} and {t} min | type accept both {c} {t}" for c,t in pairs]
                return "Neither limit alone works. Review BOTH proposed caps. Nothing changed.\n"+"\n".join(lines)
            if not proposals:
                return "No feasible single budget or ETA adjustment under your saved profile and other restrictions. No constraints changed."
            self.negotiation_offer=(self.filters.copy(),proposals)
            lines=[]
            for p in proposals:
                kind="budget" if p["field"]=="max_total" else "eta"
                lines.append(f"{kind}: {p['current']} → {p['proposed']} {p['unit']} | {p['matches_at_minimum']} matching dishes | type accept {kind} {p['proposed']}")
            return "Proposed changes (choose one; not applied):\n"+"\n".join(lines)+"\nSaved profile, diet, tags and other filters remain unchanged."
        if text in ("alternatives","show alternatives","different dish","aur options","other cuisines"):
            self.router.select("alternatives")
            cuisine_only=not self.filters.get("q") and bool(self.filters.get("cuisine"))
            if (not self.alternative_ready or self.remembered or
                    (cuisine_only != (text=="other cuisines"))):
                self.alternative_ready=False
                return "Run a literal search with no matches first and choose the offered alternative action. No cart change."
            self.options=[]
            self.alternative_ready=False
            cart=await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before exploring alternatives."
            result=await self.call("suggest_alternatives",**({"broaden":"cuisine"} if cuisine_only else {}),**self.filters,**self.point)
            self.decision_report=decision("alternative",result)
            self.options=result["items"][:5]
            self.alternative_mode=result["mode"]=="alternatives"
            target="cuisine" if cuisine_only else "dish name"
            if not self.options:
                return f"No alternatives within the remaining limits after broadening only the {target}. No cart change."
            if self.alternative_mode:
                note=f"Different options; only the {target} was broadened. All other limits retained."
            else:
                note="Exact dish is now available; no limits were broadened."
            rows=[f"{i}. {d['name']} at {d['restaurant_name']} | INR {d['subtotal_inr']} | {d['eta_minutes']} min"
                  for i,d in enumerate(self.options,1)]
            return "Search: "+note+"\n"+"\n".join(rows)+"\nReview tags and select with add 1."
        self.alternative_ready=False
        if text=="pareto" or text.startswith(("pareto ", "pareto|")):
            self.router.select("pareto")
            self.options=[]
            if self.filters or self.remembered:
                return "Use new search first, or clear the active cart, before comparing trade-offs."
            plan=parse_pareto(text)
            self.pareto_mode=True
            return await self.search(plan)
        vote=re.fullmatch(r"(like|dislike) ([1-5])",text)
        if vote:
            self.router.select("feedback_record")
            idx=int(vote[2])-1
            if idx>=len(self.options) or self.remembered:
                return "Search for a displayed dish with an empty cart first. No feedback recorded."
            result=await self.call("record_feedback",dish_id=self.options[idx]["id"],vote=vote[1],confirmed=True)
            return f"Saved your {result['vote']} feedback for {self.options[idx]['name']}. Current search unchanged. Type new search then recommend feedback to use it."
        if text=="forget feedback":
            self.router.select("feedback_clear")
            result=await self.call("clear_feedback",confirmed=True)
            if self.recommend_mode=="feedback" and not self.remembered:
                self.options=[]
                self.filters={}
                self.recommend_mode=None
            return f"Deleted {result['deleted']} saved dish feedback entries. Profile and cart unchanged."
        if text=="recommend feedback" or text.startswith("recommend feedback|") or text.startswith("recommend feedback "):
            self.router.select("feedback_recommend")
            self.options=[]
            if self.filters or self.remembered:
                return "Use new search first, or clear the active cart, before requesting feedback recommendations."
            _,plan=parse_recommend(text.replace("recommend feedback","recommend rated",1))
            self.recommend_mode="feedback"
            return await self.search(plan)
        if text=="recommend" or text.startswith("recommend " ) or text.startswith("recommend|"):
            self.router.select("recommend")
            self.options=[]
            if self.filters or self.remembered:
                return "Use new search first, or clear the active cart, before requesting recommendations."
            use_history,plan=parse_recommend(text)
            self.recommend_mode=use_history
            return await self.search(plan)
        if text.startswith(("discover ", "graph ")):
            graph_mode=text.startswith("graph ")
            self.router.select("graph_discover" if graph_mode else "discover")
            self.options=[]
            if self.filters or self.remembered:
                return "Use new search first, or clear the active cart, before discovering another concept."
            phrase,plan=parse_discover("discover "+text.removeprefix("graph ") if graph_mode else text)
            self.graph_mode=graph_mode
            self.semantic_phrase=phrase
            return await self.search(plan)
        if text in ("save search", "remember search", "search yaad rakho"):
            self.router.select("save_memory")
            if self.semantic_phrase or self.recommend_mode is not None or self.alternative_mode or self.pareto_mode:
                return "Saved memory supports literal dish searches only. Discovery, recommendations and alternatives are not saved."
            if not self.filters or self.remembered or "quantity" not in self.filters:
                return "Search for dishes first, with an empty cart, then type save search."
            cart = await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before saving a search."
            await self.call("save_search_memory", filters=self.filters)
            return "Search saved for your account. Replaces any saved search. Type recall search in a new chat, or forget search to delete it."
        if text in ("forget search", "delete saved search", "saved search bhool jao"):
            self.router.select("delete_memory")
            await self.call("delete_search_memory")
            return "Saved search deleted. Your profile and active search or cart are unchanged."
        if text in ("recall search", "use saved search", "saved search dikhao"):
            self.router.select("recall_memory")
            if self.filters or self.remembered:
                return "Use new search first, or clear the active cart, before recalling a different search."
            cart = await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before recalling a search."
            saved = (await self.call("get_search_memory")).get("filters")
            if saved is None:
                return "No saved search. Search for dishes and type save search."
            self.options=[]
            return await self.search(Plan.model_validate(saved))
        if text.startswith("meal for"):
            self.router.select("plan_meal")
            if self.remembered:
                return "Clear the active cart before planning a group meal."
            self.options = []
            self.filters = {}
            self.semantic_phrase=None
            self.graph_mode=False
            self.pareto_mode=False
            self.recommend_mode = None
            try:
                request = parse_meal(text)
            except ValueError:
                return MEAL_HELP
            cart = await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before planning a group meal."
            self.meal_request = request
            result = await self.call("plan_meal", **request, **self.point)
            self.meals = result["plans"]
            if not self.meals:
                return "No matching group meal within your limits. Change budget or quantity explicitly; diet and allergy limits remain."
            rows = []
            for n, meal in enumerate(self.meals, 1):
                dishes = ", ".join(f"{i['quantity']} × {i['name']} (tags: {', '.join(i['allergens']) or 'none listed'})" for i in meal["items"])
                rows.append(f"{n}. {meal['restaurant_name']}: {dishes} | INR {meal['total_inr']} | {meal['eta_minutes']} min")
            return "Group meal options: " + " | ".join(rows) + f" | Effective budget INR {result['effective_budget']}. Type add meal 1 to select. One catalogue serving per person; tags are not an allergy guarantee."
        meal_selection = re.fullmatch(r"add meal ([1-3])", text)
        if meal_selection:
            self.router.select("select_meal")
            n = int(meal_selection[1])-1
            if not self.meal_request or n >= len(self.meals):
                return "Plan a group meal first. No cart change."
            chosen = self.meals[n]
            request = self.meal_request
            self.meals = []
            self.meal_request = None
            cart = await self.call("get_cart")
            updated = await self.call("add_meal", **request, **self.point,
                                      revision=cart["revision"], expected_total=chosen["total_inr"],
                                      items={i["id"]: i["quantity"] for i in chosen["items"]})
            self.filters = {k:v for k,v in request.items() if k in ("diet","exclude","max_total","max_eta") and v is not None}
            self.remembered = (updated["revision"], [(i["dish_id"],i["quantity"],i["unit_inr"]) for i in updated["items"]])
            self.verify(updated)
            return self.lines(updated) + " | Type preview to review. No order sent."
        if text == "new search":
            if self.remembered:
                return "Clear the active cart before starting a new search."
            self.options=[]
            self.filters={}
            self.alternative_mode=False
            self.alternative_ready=False
            self.semantic_phrase=None
            self.graph_mode=False
            self.pareto_mode=False
            self.recommend_mode=None
            return "Search reset. Profile limits remain. What would you like?"
        if text in ("no","cancel","stop"):
            return "Confirmation cancelled. Cart unchanged."
        if text=="status":
            self.router.select("status")
            if not self.order_id:
                return "No order placed in this chat."
            order=await self.call("get_order_status",order_id=self.order_id)
            return f"{self.order_id} | {order['status']}"
        if text in ("optimize cart","compare cart","cheaper cart","faster cart"):
            self.router.select("compare_cart")
            if not self.remembered or "quantity" not in self.filters or self.alternative_mode or self.semantic_phrase:
                return "Optimize a selected literal or recommended single dish first. Group meals and broadened discoveries are not supported."
            cart=await self.call("get_cart")
            self.verify(cart)
            if len(cart["items"])!=1:
                return "Smart cart comparison supports one dish. Cart unchanged."
            limits={k:v for k,v in self.filters.items() if k in ("q","cuisine","restaurant_q","diet","exclude","min_spice","max_spice","max_total","max_eta")}
            request=dict(revision=cart["revision"],**self.point,**limits)
            result=await self.call("compare_cart",**request)
            if not result["options"]:
                return "No cheaper or faster same-name option without a price or ETA trade-off. Cart unchanged."
            self.cart_offer=(request,result["options"])
            rows=[f"{n}. {x['name']} at {x['restaurant_name']} | INR {x['total_inr']} | {x['eta_minutes']} min | save INR {x['savings_inr']}, {x['saved_minutes']} min | tags: {', '.join(x['allergens']) or 'none listed'}"
                  for n,x in enumerate(result["options"],1)]
            return "Cart alternatives (same catalogue name and quantity; review tags):\n"+"\n".join(rows)+"\nType switch 1 to explicitly select. Cart unchanged. Preview again before ordering."
        swap=re.fullmatch(r"switch ([1-5])",text)
        if swap:
            self.router.select("swap_cart")
            offer=self.cart_offer
            self.cart_offer=None
            if not offer or not self.remembered or int(swap[1])>len(offer[1]):
                return "Compare cart first. No cart change."
            request,choices=offer
            chosen=choices[int(swap[1])-1]
            cart=await self.call("get_cart")
            self.verify(cart)
            if cart["revision"]!=request["revision"]:
                raise Blocked("Cart changed. Compare again.")
            updated=await self.call("swap_cart",**request,dish_id=chosen["dish_id"],offer_token=chosen["offer_token"])
            self.remembered=(updated["revision"],[(x["dish_id"],x["quantity"],x["unit_inr"]) for x in updated["items"]])
            self.verify(updated)
            self.options=[]
            return self.lines(updated)+" | Cart switched. Preview again before ordering. No order sent."
        if text=="cart":
            self.router.select("cart")
            return self.lines(await self.call("get_cart"))
        if text=="clear":
            self.router.select("clear_cart")
            cart=await self.call("get_cart")
            await self.call("clear_cart",revision=cart["revision"])
            self.remembered=None
            self.options=[]
            self.filters={}
            self.alternative_mode=False
            self.alternative_ready=False
            self.semantic_phrase=None
            self.graph_mode=False
            self.pareto_mode=False
            self.recommend_mode=None
            return "Cart cleared. Search reset. Profile limits remain."
        if text in ("preview","checkout"):
            self.router.select("preview")
            cart=await self.call("get_cart")
            self.verify(cart)
            limits={k:v for k,v in self.filters.items() if k in ("max_total","max_eta","diet","exclude","min_spice","max_spice")}
            view=await self.call("preview_order",revision=cart["revision"],**self.point,**limits)
            self.verify(view)
            self.quote=view
            return (self.lines(view)+f" | {view['restaurant_id']} | {view['eta_minutes']} min | "
                    f"delivery {self.point['lat']}, {self.point['lng']} | simulated. Type CONFIRM or cancel.")
        edit=re.fullmatch(r"(?:make it|quantity|qty) (one|two|three|[0-9]{1,3})",text)
        select=re.fullmatch(r"(?:add|choose|select) ([1-5])",text)
        if text in ("first","second","third","second wala add kar do"):
            select=re.fullmatch(r"add ([1-5])","add "+{"first":"1","third":"3"}.get(text,"2"))
        if (edit and (self.remembered or not self.filters)) or select:
            self.router.select("select_dish" if select else "edit_cart")
            cart=await self.call("get_cart")
            if select:
                index=int(select[1])-1
                if index>=len(self.options):
                    return "Which dish? Search first, then type add 1."
                if cart.get("blocked") or cart["items"]:
                    return "Single-item demo. Use quantity 2 to edit or clear before switching."
                dish=self.options[index]
                qty=self.filters["quantity"]
                key,price=dish["id"],dish["price"]
            else:
                self.verify(cart)
                if len(cart["items"]) != 1 or "quantity" not in self.filters:
                    return "Group meal quantities are fixed. Clear and plan a new group meal to change them."
                line=cart["items"][0]
                key,price=line["dish_id"],line["unit_inr"]
                qty=int({"one":"1","two":"2","three":"3"}.get(edit[1],edit[1]))
            if not 1<=qty<=100:
                return "Choose quantity 1-100 or type clear."
            if qty*price>self.filters.get("max_total",10**9):
                return "Over your requested budget. Cart unchanged."
            updated=await self.call("add_to_cart" if select else "update_cart",revision=cart["revision"],
                                    dish_id=key,quantity=qty)
            self.remembered=(updated["revision"],[(key,qty,price)])
            self.verify(updated)
            return self.lines(updated)+" | Type preview to review."
        if self.remembered:
            return "Cart active. Use cart, quantity 2, preview or clear. No order sent."
        self.router.select("search")
        self.options=[]
        if self.filters:
            plan=refine(self.filters,text)
        else:
            self.planner_mode="live_planner" if self.use_model else "local_rules"
            try:
                plan=await plan_search(text,self.use_model,route_report=self.model_route)
                if self.model_route.get("hinglish_rules"):
                    self.planner_mode="local_rules"
                elif self.model_route.get("recovered"):
                    self.planner_mode="live_backup"
            except ProviderUnavailable as exc:
                self.planner_mode="provider_error"
                self.provider_issue=exc.diagnostic()
                self.pending_local=text
                return str(exc)+" Type retry local to explicitly review a local-rules search."
            except Blocked:
                self.planner_mode="planner_blocked"
                raise
        return await self.search(plan)

    async def what_if(self,text):
        # Preserve selection/filter state. Existing quote invalidation policy
        # takes precedence; no scenario is evaluated during checkout.
        if self.quote:
            await self.invalidate_preview()
            return "Previous quote cancelled. Cart unchanged. Clear active cart before what-if."
        self.router.select("what_if")
        if (not self.filters or self.remembered or self.semantic_phrase or self.pareto_mode
                or self.recommend_mode is not None or self.alternative_mode or self.meals):
            return "Start a literal dish search with an empty cart before what-if comparisons."
        try:
            scenarios=parse_whatif(text)
        except ValueError:
            return WHATIF_HELP
        try:
            cart=await self.call("get_cart")
            if cart.get("blocked") or cart["items"]:
                return "Clear the active cart before what-if comparisons. Cart unchanged."
            result=await self.call("what_if_compare",scenarios=[s.model_dump() for s in scenarios],
                                   **self.filters,**self.point)
        except Blocked as error:
            return str(error)
        self.decision_report=decision("what_if",result)
        def describe(m):
            if not m["count"]:
                return "0 matches"
            return (f"{m['count']} matches | cheapest INR {m['min_subtotal_inr']} | "
                    f"fastest {m['min_eta_minutes']} min | highest rating {m['max_rating']}")
        names={"max_total":"Budget (INR)","max_eta":"ETA (min)","quantity":"Quantity"}
        lines=["Current search: "+describe(result["baseline"])]
        for item in result["comparisons"]:
            lines.append(f"Hypothetical {names[item['field']]} {item['requested']} (effective {item['effective']}): "
                         +describe(item["metrics"])+f" | count change {item['count_delta']:+d}")
        return "What-if comparison (not applied):\n"+"\n".join(lines)+"\nEach case changes only one requested field. Extrema may be different dishes. Current search and selections are unchanged; no new selections created."

    async def search(self,plan):
        self.alternative_mode=False
        self.alternative_ready=False
        if plan.clarify:
            return plan.clarify
        self.filters=plan.model_dump(exclude_none=True,exclude={"clarify"})
        if self.pareto_mode:
            results=await self.call("pareto_search",**self.filters,**self.point)
        elif self.recommend_mode=="feedback":
            results=await self.call("feedback_recommend",**self.filters,**self.point)
            self.last_recommendation_mode=results["mode"]
        elif self.recommend_mode is not None:
            results=await self.call("recommend_dishes",use_history=self.recommend_mode,**self.filters,**self.point)
            self.last_recommendation_mode=results["mode"]
        elif self.semantic_phrase:
            results=await self.call("graph_search" if self.graph_mode else "semantic_search",phrase=self.semantic_phrase,**self.filters,**self.point)
        else:
            results=await self.call("search_dishes",**self.filters,**self.point)
        kind=("pareto" if self.pareto_mode else "recommendation" if self.recommend_mode is not None else "graph" if self.graph_mode and self.semantic_phrase else "semantic" if self.semantic_phrase else "literal")
        self.decision_report=decision(kind,results)
        self.options=results["items"][:5]
        if not self.options:
            self.alternative_ready=bool((plan.q or plan.cuisine) and not self.semantic_phrase and self.recommend_mode is None and not self.pareto_mode)
            evidence = self.decision_report.get("availability")
            detail = (" First empty filter stage: " + AVAILABILITY_STAGES[evidence["first_blocker"]]
                      + ". See Decision for cumulative catalogue counts. No preferences changed."
                      if evidence else "")
            if self.alternative_ready:
                prompt=(" Type alternatives to broaden only the dish name, not your other constraints." if plan.q else
                        " Type other cuisines to broaden only the cuisine filter; these are not equivalent dishes.")
                return "No matching dish under your current preferences." + detail + prompt + " Type negotiate to review possible budget or ETA changes."
            return "No matching dish under your current preferences." + detail + " Try a different dish, change the budget or ETA explicitly, or start a new search. Allergy and diet filters stay in effect during refinements." + (" Type negotiate to review possible changes." if not self.semantic_phrase and self.recommend_mode is None and not self.pareto_mode else "")
        rows=[f"{i}. {d['name']} at {d['restaurant_name']} | INR {d['subtotal_inr']} | "
              f"{d['eta_minutes']} min | tags: {', '.join(d['allergens']) or 'none listed'}"
              for i,d in enumerate(self.options,1)]
        note = (" | Related concept discovery; check dish details." if self.semantic_phrase else "")
        if self.pareto_mode:
            for i,d in enumerate(self.options):
                rows[i]+=" | Rating "+str(d["rating"])+" | "+", ".join(d["pareto_labels"])
            note=f" | Showing {len(self.options)} of {results['total']} non-dominated options from {results['eligible_total']} eligible dishes. ETA simulated. Balanced means smallest worst normalized trade-off."
        if self.graph_mode and self.semantic_phrase:
            for i,d in enumerate(self.options):
                paths=[" → ".join([p["edges"][0]["source"]["label"]]+[e["target"]["label"] for e in p["edges"]]) for p in d["graph_paths"] if p["edges"]]
                rows[i]+=" | Graph: "+"; ".join(paths)
            note=" | Graph discovery; curated concept links are inferred, not ingredient facts."
        if self.recommend_mode=="feedback":
            note=" | Explicit feedback ranking" if results["mode"]=="feedback" else " | No feedback yet; catalogue rating only."
        elif self.recommend_mode is not None:
            note = " | "+("Ranked using your recent simulated orders." if results["mode"]=="personalized"
                         else "Ranked by catalogue ratings; no order history used.")
        return f"Search: {self.filters}\n"+"\n".join(rows)+"\nReview filters. Type add 1 to select. Tags are not an allergy guarantee."+note
