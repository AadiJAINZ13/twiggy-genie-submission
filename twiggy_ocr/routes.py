"""Opt-in, authenticated local-only OCR transport. No agent/cart access."""
import asyncio
from anyio import to_thread
from fastapi import HTTPException, Request
from twiggy_concurrency.limits import Admission
from .engine import MAX_BYTES, InvalidImage, OCRUnavailable, executable, recognize

admission = Admission(1)


async def scan(request: Request):
    program = executable()
    if not program:
        raise HTTPException(503, "Local OCR disabled or Tesseract unavailable. Type your dish manually.")
    if request.headers.get("content-type","").lower() != "image/png":
        raise HTTPException(415, "Only PNG menu images are accepted.")
    if request.headers.get("content-encoding","identity").lower() != "identity":
        raise HTTPException(415, "Compressed request bodies not accepted.")
    with admission.reserve():
        data = bytearray()
        try:
            async with asyncio.timeout(8):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > MAX_BYTES:
                        raise HTTPException(413, "Crop the PNG to 64 KiB or less.")
                    data.extend(chunk)
        except TimeoutError:
            raise HTTPException(408, "Image transfer timed out.") from None
        try:
            return await to_thread.run_sync(recognize, bytes(data), program)
        except InvalidImage as exc:
            raise HTTPException(422, str(exc)) from None
        except OCRUnavailable as exc:
            raise HTTPException(503, str(exc)) from None
