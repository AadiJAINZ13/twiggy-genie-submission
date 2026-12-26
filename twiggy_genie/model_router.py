"""Bounded, same-provider search-parser failover; no tool or checkout authority."""
import asyncio
import os
import re
from time import perf_counter

# At most two model requests per search, each bounded by wall-clock timeout.
ATTEMPT_LIMIT = 2
ATTEMPT_SECONDS = 12
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")
MODEL_ERRORS = {"model_not_found", "model_decommissioned", "model_permission_blocked",
                "json_validate_failed", "unsupported_response_format"}


def candidates():
    first = os.getenv("GENIE_MODEL", "")
    # Set only by trusted startup config, never by chat input.
    backups = os.getenv("TWIGGY_MODEL_BACKUPS", "").split(",")
    result = []
    for model in [first, *backups]:
        model = model.strip()
        if MODEL_ID.fullmatch(model) and model not in result:
            result.append(model)
    return result[:ATTEMPT_LIMIT]


def can_failover(error):
    if error.code == "insufficient_quota":
        return False
    if error.category in {"rate_limit", "rate_limit_cooldown", "timeout", "network",
                          "provider_server", "invalid_json_or_envelope", "invalid_schema"}:
        return True
    return error.category == "provider_rejected" and (
        error.status == 404 or error.code in MODEL_ERRORS)


async def routed_plan(text, report, transport=None):
    from .planner import model_plan, ProviderUnavailable
    models = candidates()
    report.clear()
    report.update(attempts=[], selected_model=None, recovered=False)
    if not models:
        raise ProviderUnavailable("configuration")
    for index, model in enumerate(models):
        telemetry = {"request_started": False}
        attempt = {"model": model, "outcome": "interrupted", "status": None}
        report["attempts"].append(attempt)
        started = perf_counter()
        try:
            async with asyncio.timeout(ATTEMPT_SECONDS):
                kwargs = {"telemetry": telemetry}
                if len(models) > 1:
                    kwargs["model_override"] = model
                result = await model_plan(text, transport, **kwargs)
        except TimeoutError:
            error = ProviderUnavailable("timeout")
        except ProviderUnavailable as caught:
            error = caught
        else:
            attempt["outcome"] = "schema_valid"
            report["selected_model"] = model
            report["recovered"] = index > 0
            return result
        finally:
            attempt.update(telemetry)
            attempt["duration_ms"] = round((perf_counter()-started)*1000, 1)
        attempt.update(outcome=error.category, status=error.status)
        if index+1 == len(models) or not can_failover(error):
            raise error
