"""Strict JSON parsing for untrusted request/model boundaries.

Reject ambiguity before schema validation. Error strings never contain input.
"""
import json
import math

MAX_JSON_DEPTH = 32
MAX_JSON_BYTES = 256 * 1024


class InvalidJSON(ValueError):
    pass


def _pairs(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise InvalidJSON("Duplicate JSON field")
        result[key] = value
    return result


def _constant(_):
    raise InvalidJSON("Non-finite number")


def _integer(value):
    if len(value) > 128:
        raise InvalidJSON("Number exceeds limit")
    return int(value)


def _float(value):
    result = float(value)
    if not math.isfinite(result):
        raise InvalidJSON("Non-finite number")
    return result


def strict_loads(raw, *, max_bytes=MAX_JSON_BYTES):
    try:
        if isinstance(raw, bytes):
            if len(raw)>max_bytes:
                raise InvalidJSON()
            raw=raw.decode("utf-8")
        if not isinstance(raw,str) or len(raw)>max_bytes or len(raw.encode("utf-8"))>max_bytes:
            raise InvalidJSON()
        value=json.loads(raw,object_pairs_hook=_pairs,parse_constant=_constant,
                         parse_int=_integer,parse_float=_float)
        stack=[(value,0)]
        while stack:
            item,depth=stack.pop()
            if depth>MAX_JSON_DEPTH:
                raise InvalidJSON()
            if isinstance(item,dict):
                stack.extend((key,depth+1) for key in item)
                stack.extend((val,depth+1) for val in item.values())
            elif isinstance(item,list):
                stack.extend((val,depth+1) for val in item)
            elif isinstance(item,str):
                # Reject isolated surrogate code points while accepting Unicode text.
                item.encode("utf-8")
        return value
    except (ValueError,UnicodeError,RecursionError,OverflowError,TypeError):
        raise InvalidJSON("Invalid or ambiguous JSON.") from None
