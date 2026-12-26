"""Observe each authorized dispatch attempt, including read retries."""
from time import perf_counter
from twiggy_genie.agent import Genie
from twiggy_genie.orchestrator import owner_name
from .metrics import MAX_TOOL_ATTEMPTS


class LiveGenie(Genie):
    async def _dispatch_once(self, name, **kwargs):
        self.router.authorize(name)
        self.events.put_nowait({"tool": name, "agent": owner_name(name), "state": "running"})
        started = perf_counter()
        state = "failed"
        try:
            result = await super()._dispatch_once(name, **kwargs)
            state = "failed" if result.isError or not isinstance(result.structuredContent or {}, dict) else "done"
            return result
        finally:
            self.events.put_nowait({"tool": name, "agent": owner_name(name), "state": state})
            if hasattr(self, "turn_timings"):
                if len(self.turn_timings) < MAX_TOOL_ATTEMPTS:
                    self.turn_timings.append((name, state, (perf_counter()-started)*1000))
                else:
                    self.dropped_attempts = getattr(self, "dropped_attempts", 0)+1
