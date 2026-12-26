"""Bound incoming request bodies for the unified single-port service."""
import asyncio
from collections import Counter
from starlette.responses import JSONResponse
from .json_boundary import strict_loads, InvalidJSON

MAX_BODY = 65536
BODY_SECONDS = 8
SINGLE_HEADERS=frozenset((b"host",b"authorization",b"x-session",b"origin",b"x-genie",
                           b"content-type",b"content-length",b"content-encoding",b"transfer-encoding"))


class BoundedHTTP:
    def __init__(self, app, limit=MAX_BODY, *, require_typed_body=False, body_seconds=BODY_SECONDS):
        self.app = app
        self.limit = limit
        self.require_typed_body = require_typed_body
        self.body_seconds = body_seconds

    @staticmethod
    def is_json(media):
        return media==b"application/json" or (media.startswith(b"application/") and media.endswith(b"+json"))

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secure_send(message):
            if message["type"] == "http.response.start":
                headers=list(message.get("headers",[]))
                present={key.lower() for key,_ in headers}
                for key,value in ((b"x-content-type-options",b"nosniff"),
                                  (b"x-frame-options",b"DENY"),
                                  (b"referrer-policy",b"no-referrer"),
                                  (b"cache-control",b"no-store")):
                    if key not in present:
                        headers.append((key,value))
                message={**message,"headers":headers}
            await send(message)

        async def reject(status):
            detail={413:"Request body exceeds limit.",408:"Request body timed out.",
                    422:"Invalid or ambiguous JSON.",415:"Unsupported content type or encoding."}.get(status,"Invalid request framing.")
            await JSONResponse({"detail":detail},status_code=status)(scope,receive,secure_send)

        raw_headers=[(k.lower(),v) for k,v in scope.get("headers",[])]
        counts=Counter(k for k,_ in raw_headers)
        if any(counts[key]>1 for key in SINGLE_HEADERS):
            return await reject(400)
        if counts[b"content-length"] and counts[b"transfer-encoding"]:
            return await reject(400)
        lengths=[v for k,v in raw_headers if k==b"content-length"]
        if lengths:
            if len(lengths)!=1 or not lengths[0].isdigit():
                return await reject(400)
            try:
                declared=int(lengths[0])
            except ValueError:
                return await reject(400)
            if declared>self.limit:
                return await reject(413)
        else:
            declared=None
        if any(k.lower()==b"content-encoding" and v.lower()!=b"identity" for k,v in scope.get("headers",[])):
            return await JSONResponse({"detail":"Unsupported content encoding."},415)(scope,receive,secure_send)
        body=bytearray()
        rejection=None
        try:
            async with asyncio.timeout(self.body_seconds):
                while True:
                    message=await receive()
                    if message["type"]=="http.disconnect":
                        return
                    if message["type"]!="http.request":
                        rejection=400
                        break
                    chunk=message.get("body",b"")
                    if len(body)+len(chunk)>self.limit:
                        rejection=413
                        break
                    body.extend(chunk)
                    if not message.get("more_body",False):
                        break
        except TimeoutError:
            return await reject(408)
        if rejection is not None:
            return await reject(rejection)
        if declared is not None and len(body)!=declared:
            return await reject(400)
        media=next((v.split(b";",1)[0].strip().lower() for k,v in raw_headers if k==b"content-type"),b"")
        image_route=media==b"image/png" and scope.get("path")=="/account/menu-ocr"
        if body and self.require_typed_body and not image_route and not self.is_json(media):
            return await reject(415)
        if body and self.is_json(media):
            try:
                strict_loads(bytes(body),max_bytes=self.limit)
            except InvalidJSON:
                return await reject(422)
        replayed=False

        async def replay():
            nonlocal replayed
            if not replayed:
                replayed=True
                return {"type":"http.request","body":bytes(body),"more_body":False}
            return await receive()

        return await self.app(scope,replay,secure_send)
