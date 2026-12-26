"""Explicit retry allowlist; no inferred safety from verbs or model output."""
import asyncio
import httpx

READ_ONLY=frozenset(("search_restaurants","get_menu","search_dishes","recommend_dishes",
    "suggest_alternatives","feedback_recommend","what_if_compare","negotiation_options",
    "pareto_search","graph_search","semantic_search","get_search_memory","plan_meal",
    "compare_cart","get_cart","get_order_status"))
TRANSIENT_CODES=frozenset((500,502,503,504))
TRANSIENT_ERRORS=(httpx.TransportError,TimeoutError,ConnectionError)
READ_TIMEOUT=8
WRITE_TIMEOUT=12
RETRY_DELAY=.15

def transient_result(result):
    data=result.structuredContent
    return bool(result.isError and isinstance(data,dict) and type(data.get("status")) is int
                and data["status"] in TRANSIENT_CODES)

async def dispatch_with_policy(send,name,args,on_retry,on_uncertain):
    """At most one retry per read call. Unknown tools never become retryable."""
    read=name in READ_ONLY
    for attempt in range(2 if read else 1):
        try:
            async with asyncio.timeout(READ_TIMEOUT if read else WRITE_TIMEOUT):
                result=await send(name,**args)
        except asyncio.CancelledError:
            if not read:
                on_uncertain(name,args)
            raise
        except TRANSIENT_ERRORS:
            if not read:
                on_uncertain(name,args)
                raise
            if attempt:
                raise
        except Exception:
            if not read:
                on_uncertain(name,args)
            raise
        else:
            if not transient_result(result):
                return result
            if not read:
                on_uncertain(name,args)
                return result
            if attempt:
                return result
        on_retry()
        await asyncio.sleep(RETRY_DELAY)
