"""Bounded PNG intake and optional offline English Tesseract OCR."""
import os
import shutil
import struct
import subprocess
import unicodedata
import zlib

MAX_BYTES = 65536
MAX_PIXELS = 1_500_000
MAX_SIDE = 2000
MAX_TEXT = 3000
SIGNATURE = b"\x89PNG\r\n\x1a\n"


class InvalidImage(ValueError):
    pass


class OCRUnavailable(RuntimeError):
    pass


def executable():
    # Disabled by default and not exposed on public deployments or containers.
    if (os.getenv("TWIGGY_ENABLE_LOCAL_OCR") != "1"
            or os.getenv("TWIGGY_PUBLIC_ORIGIN") or os.getenv("TWIGGY_CONTAINER") == "1"):
        return None
    return shutil.which("tesseract")


def clean_png(data):
    """Accept bounded, non-interlaced 8-bit PNG; discard ancillary metadata."""
    if len(data) > MAX_BYTES or not data.startswith(SIGNATURE):
        raise InvalidImage("Choose a cropped PNG up to 64 KiB.")
    offset = len(SIGNATURE)
    parts = [SIGNATURE]
    header = palette = pixels = ended = False
    colour = None
    compressed = bytearray()
    while offset + 12 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 12 + size
        if end > len(data):
            raise InvalidImage("Incomplete PNG.")
        payload = data[offset+8:end-4]
        if zlib.crc32(kind + payload) != struct.unpack_from(">I", data, end-4)[0]:
            raise InvalidImage("Invalid PNG checksum.")
        if not header and kind != b"IHDR":
            raise InvalidImage("Missing PNG header.")
        if kind == b"IHDR":
            if header or size != 13:
                raise InvalidImage("Invalid PNG header.")
            width, height, depth, colour, compression, filtering, interlace = struct.unpack(">IIBBBBB", payload)
            if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE and width*height <= MAX_PIXELS
                    and depth == 8 and colour in (0,2,3,4,6) and compression == filtering == interlace == 0):
                raise InvalidImage("Use a non-interlaced 8-bit PNG, at most 2,000 pixels per side and 1.5 megapixels.")
            header = True
        elif kind == b"PLTE":
            if palette or pixels or not 3 <= size <= 768 or size%3 or colour in (0,4):
                raise InvalidImage("Invalid PNG palette.")
            palette = True
        elif kind == b"IDAT":
            if colour == 3 and not palette:
                raise InvalidImage("Missing PNG palette.")
            pixels = True
            compressed.extend(payload)
        elif kind == b"IEND":
            if size or not pixels or end != len(data):
                raise InvalidImage("Invalid PNG ending.")
            ended = True
        elif kind in (b"acTL",b"fcTL",b"fdAT") or not (kind[0] & 32):
            raise InvalidImage("Animated or unsupported PNG.")
        if kind in (b"IHDR", b"PLTE", b"IDAT", b"IEND"):
            parts.append(data[offset:end])
        offset = end
        if ended:
            break
    if not ended:
        raise InvalidImage("Incomplete PNG.")
    # Limit inflated scanlines before handing the input to a native decoder.
    stride = 1 + width * {0:1,2:3,3:1,4:2,6:4}[colour]
    expected = stride * height
    try:
        inflater = zlib.decompressobj()
        raw = inflater.decompress(compressed, expected+1)
    except zlib.error:
        raise InvalidImage("Invalid compressed PNG.") from None
    if (len(raw)!=expected or not inflater.eof or inflater.unused_data
            or any(raw[i]>4 for i in range(0,expected,stride))):
        raise InvalidImage("Invalid PNG scanlines.")
    return b"".join(parts)


def recognize(data, program):
    cleaned = clean_png(data)
    if not program:
        raise OCRUnavailable("Local OCR is unavailable. Type your dish name manually.")
    try:
        result = subprocess.run([program, "stdin", "stdout", "-l", "eng", "--psm", "6"],
                                input=cleaned, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=12, check=True, env={**{k:v for k,v in os.environ.items() if k.upper() in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","TESSDATA_PREFIX","LANG","LC_ALL")}, "OMP_THREAD_LIMIT":"1"})
    except (OSError, subprocess.SubprocessError):
        raise OCRUnavailable("Local OCR failed or timed out. Try a clearer crop or type manually.") from None
    output = result.stdout.decode("utf-8", errors="replace")
    output = "".join(c for c in output if c in "\n\t" or not unicodedata.category(c).startswith("C")).strip()
    return {"text":output[:MAX_TEXT],"truncated":len(output)>MAX_TEXT,
            "engine":"tesseract","language":"eng"}
