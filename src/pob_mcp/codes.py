"""Path of Building build codes: base64url(zlib(xml)) encoding, decoding and input sniffing."""

from __future__ import annotations

import base64
import binascii
import re
import zlib

MAX_XML_BYTES = 32 * 1024 * 1024
_CODE_CHARS = re.compile(r"^[A-Za-z0-9+/=_\-\s]+$")


class CodeError(ValueError):
    """Raised for malformed build codes."""


def encode(xml: str) -> str:
    """Encode build XML as a PoB share code (URL-safe base64 of zlib-deflated XML)."""
    return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii")


def decode(code: str) -> str:
    """Decode a PoB share code to XML, refusing oversized or non-PoB payloads."""
    text = re.sub(r"\s+", "", code.strip())
    if not text or not _CODE_CHARS.match(text):
        raise CodeError("Not a Path of Building build code")
    text = text.replace("+", "-").replace("/", "_")
    text += "=" * (-len(text) % 4)
    try:
        raw = base64.urlsafe_b64decode(text)
    except (binascii.Error, ValueError) as exc:
        raise CodeError(f"Invalid base64 in build code: {exc}") from exc
    inflater = zlib.decompressobj(47)
    try:
        xml = inflater.decompress(raw, MAX_XML_BYTES)
    except zlib.error as exc:
        raise CodeError(f"Build code is not valid zlib data: {exc}") from exc
    if inflater.unconsumed_tail:
        raise CodeError("Decoded build is too large")
    if not inflater.eof:
        raise CodeError("Build code contains incomplete compressed data")
    result = xml.decode("utf-8", "replace")
    if "<PathOfBuilding" not in result:
        raise CodeError("Decoded data is not a Path of Building build")
    return result


def looks_like_url(text: str) -> bool:
    """True when the input is a link rather than a code or XML."""
    stripped = text.strip()
    return bool(re.match(r"^(https?://|pob:)", stripped, re.I)) or bool(
        re.match(r"^[\w.-]+\.(gg|codes|in|ninja|com|co|tw)/\S+$", stripped, re.I)
    )


def looks_like_xml(text: str) -> bool:
    """True when the input is raw build XML."""
    return text.lstrip().startswith("<") and "<PathOfBuilding" in text
