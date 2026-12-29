"""Down-levels the Lua syntax extensions of PoB's patched LuaJIT to stock LuaJIT.

Path of Building ships a LuaJIT fork that accepts compound assignment
(``x += 1``, ``s ..= "a"``) and safe navigation (``a?.b``, ``a?.:m()``,
``a?[k]``) and leading ``#`` directives (such as ``#@ SimpleGraphic``).
The embedded LuaJIT used here does not, so sources containing those forms
are rewritten before they are compiled.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SAFE_FIELD = "__pobmcp_sn"
SAFE_METHOD = "__pobmcp_snm"

_KEYWORDS = frozenset(
    b"and break do else elseif end false for function goto if in local nil not or repeat return then true until while".split()
)
_STATEMENT_KEYWORDS = frozenset(b"end else elseif then do until local return break if for while repeat goto".split())
_COMPOUND = frozenset(b"..= += -= *= /= %= ^=".split())
_OPERATORS = (
    "...", "..=", "..", "==", "~=", "<=", ">=", "+=", "-=", "*=", "/=", "%=", "^=", "::",
    "+", "-", "*", "/", "%", "^", "#", "<", ">", "=", "(", ")", "{", "}", "[", "]", ";", ":", ",", ".", "?",
)
_BINARY = frozenset(b"+ - * / % ^ .. == ~= < <= > >= and or".split())
_NUMBER = re.compile(
    rb"0[xX][0-9a-fA-F]*(?:\.[0-9a-fA-F]*)?(?:[pP][+-]?\d+)?(?:ULL|LL|ull|ll|i)?"
    rb"|(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?(?:ULL|LL|ull|ll|i)?"
)
_NAME = re.compile(rb"[A-Za-z_][A-Za-z0-9_]*")
_LONG_OPEN = re.compile(rb"\[(=*)\[")
_CANDIDATE = re.compile(rb"\?[.:\[]|(?:[-+*/%^]|\.\.)=")
_OPEN = {b"(": b")", b"[": b"]", b"{": b"}"}
_CLOSE = {v: k for k, v in _OPEN.items()}
_UTF8_BOM = b"\xef\xbb\xbf"


@dataclass
class Token:
    kind: str
    text: bytes
    start: int
    end: int
    nl_before: bool


def _skip_long(src: bytes, pos: int, level: bytes) -> int:
    close = b"]" + level + b"]"
    end = src.find(close, pos)
    return len(src) if end < 0 else end + len(close)


def tokenize(src: bytes) -> list[Token]:
    """Split Lua source into tokens, dropping whitespace and comments."""
    tokens: list[Token] = []
    pos, n, newline = 0, len(src), False
    if src.startswith(_UTF8_BOM):
        pos = len(_UTF8_BOM)
    if src.startswith(b"#!", pos):
        end = src.find(b"\n", pos)
        pos = n if end < 0 else end
    while pos < n:
        ch = src[pos : pos + 1]
        if ch in b" \t\r\f\v":
            pos += 1
            continue
        if ch == b"\n":
            newline = True
            pos += 1
            continue
        if src.startswith(b"--", pos):
            long = _LONG_OPEN.match(src, pos + 2)
            if long:
                end = _skip_long(src, long.end(), long.group(1))
                newline = newline or b"\n" in src[pos:end]
                pos = end
            else:
                end = src.find(b"\n", pos)
                pos = n if end < 0 else end
            continue
        start = pos
        if ch in b"\"'":
            pos += 1
            while pos < n and src[pos : pos + 1] != ch:
                pos += 2 if src[pos : pos + 1] == b"\\" else 1
            pos += 1
            kind = "string"
        elif (long := _LONG_OPEN.match(src, pos)) is not None:
            pos = _skip_long(src, long.end(), long.group(1))
            kind = "string"
        elif (num := _NUMBER.match(src, pos)) is not None and (ch.isdigit() or src[pos + 1 : pos + 2].isdigit()):
            pos = num.end()
            kind = "number"
        elif (name := _NAME.match(src, pos)) is not None:
            pos = name.end()
            kind = "keyword" if name.group() in _KEYWORDS else "name"
        else:
            for op in _OPERATORS:
                if src.startswith(op.encode(), pos):
                    pos += len(op)
                    break
            else:
                pos += 1
            kind = "op"
        tokens.append(Token(kind, src[start:pos], start, pos, newline))
        newline = False
    return tokens


def _match_open(tokens: list[Token], close_index: int) -> int:
    want = _CLOSE[tokens[close_index].text]
    closer = tokens[close_index].text
    depth = 0
    for i in range(close_index, -1, -1):
        if tokens[i].text == closer:
            depth += 1
        elif tokens[i].text == want:
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("unbalanced brackets")


def _match_close(tokens: list[Token], open_index: int) -> int:
    opener = tokens[open_index].text
    want = _OPEN[opener]
    depth = 0
    for i in range(open_index, len(tokens)):
        if tokens[i].text == opener:
            depth += 1
        elif tokens[i].text == want:
            depth -= 1
            if depth == 0:
                return i
    raise ValueError("unbalanced brackets")


def _is_prefix_end(tok: Token) -> bool:
    return tok.kind == "name" or tok.text in (b")", b"]", b"}") or tok.kind == "string"


def prefix_start(tokens: list[Token], end: int) -> int:
    """Index of the first token of the prefix expression ending at ``end``."""
    j = end
    while True:
        tok = tokens[j]
        if tok.text in (b")", b"]", b"}"):
            j = _match_open(tokens, j)
            if j > 0 and _is_prefix_end(tokens[j - 1]) and not (tok.text == b")" and tokens[j].nl_before):
                j -= 1
                continue
            if tok.text == b"]" and j > 0:
                j -= 1
                continue
            return j
        if tok.kind == "string" and j > 0 and _is_prefix_end(tokens[j - 1]) and tokens[j - 1].kind != "string":
            j -= 1
            continue
        if tok.kind == "name" and j > 1 and tokens[j - 1].text in (b".", b":"):
            j -= 2
            continue
        return j


def _skip_function(tokens: list[Token], index: int) -> int:
    depth = 0
    for i in range(index, len(tokens)):
        text = tokens[i].text
        if tokens[i].kind == "keyword":
            if text in (b"function", b"if", b"do", b"repeat"):
                depth += 1
            elif text in (b"end", b"until"):
                depth -= 1
                if depth == 0:
                    return i
    raise ValueError("unterminated function")


def expression_end(tokens: list[Token], start: int) -> int:
    """Index one past the last token of the expression beginning at ``start``."""
    i, after_operand = start, False
    while i < len(tokens):
        tok = tokens[i]
        text = tok.text
        if after_operand:
            if text == b"?" and i + 1 < len(tokens) and tokens[i + 1].text in (b".", b":", b"["):
                i += 1
                if tokens[i].text == b"." and i + 1 < len(tokens) and tokens[i + 1].text in (b":", b"["):
                    i += 1
                continue
            if text in _OPEN and not (text == b"(" and tok.nl_before):
                i = _match_close(tokens, i) + 1
                continue
            if tok.kind == "string" and not tok.nl_before:
                i += 1
                continue
            if text in (b".", b":") or text in _BINARY:
                after_operand = False
                i += 1
                continue
            return i
        if tok.kind == "keyword" and text in _STATEMENT_KEYWORDS:
            return i
        if text in (b";", b",", b"=", b")", b"]", b"}"):
            return i
        if text == b"function":
            i = _skip_function(tokens, i) + 1
            after_operand = True
        elif text in _OPEN:
            i = _match_close(tokens, i) + 1
            after_operand = True
        elif text in (b"not", b"-", b"#"):
            i += 1
        else:
            i += 1
            after_operand = True
    return i


def _source_of(src: bytes, tokens: list[Token], first: int, last: int) -> bytes:
    return src[tokens[first].start : tokens[last].end]


def _rewrite_safe_nav(src: bytes, tokens: list[Token], q: int) -> bytes:
    base = _source_of(src, tokens, prefix_start(tokens, q - 1), q - 1)
    begin = tokens[prefix_start(tokens, q - 1)].start
    k = q + 1
    if tokens[k].text == b"." and k + 1 < len(tokens) and tokens[k + 1].text in (b":", b"["):
        k += 1
    sep = tokens[k].text
    if sep == b"[":
        close = _match_close(tokens, k)
        key = _source_of(src, tokens, k + 1, close - 1)
        new = SAFE_FIELD.encode() + b"(" + base + b", (" + key + b"))"
        return src[:begin] + new + src[tokens[close].end :]
    name = tokens[k + 1].text
    if sep == b".":
        new = SAFE_FIELD.encode() + b"(" + base + b', "' + name + b'")'
        return src[:begin] + new + src[tokens[k + 1].end :]
    arg = tokens[k + 2]
    if arg.text == b"(":
        close = _match_close(tokens, k + 2)
        inner = _source_of(src, tokens, k + 3, close - 1) if close > k + 3 else b""
        end = tokens[close].end
    elif arg.text == b"{":
        close = _match_close(tokens, k + 2)
        inner, end = _source_of(src, tokens, k + 2, close), tokens[close].end
    else:
        inner, end = arg.text, arg.end
    args = b", " + inner if inner else b""
    new = SAFE_METHOD.encode() + b"(" + base + b', "' + name + b'"' + args + b")"
    return src[:begin] + new + src[end:]


def _rewrite_compound(src: bytes, tokens: list[Token], op: int) -> bytes:
    lhs = _source_of(src, tokens, prefix_start(tokens, op - 1), op - 1)
    stop = expression_end(tokens, op + 1)
    rhs = _source_of(src, tokens, op + 1, stop - 1)
    binop = tokens[op].text[:-1]
    new = b"= " + lhs + b" " + binop + b" (" + rhs + b")"
    return src[: tokens[op].start] + new + src[tokens[stop - 1].end :]


def _comment_directive(src: bytes) -> tuple[bytes, bool]:
    offset = len(_UTF8_BOM) if src.startswith(_UTF8_BOM) else 0
    if src.startswith(b"#", offset) and not src.startswith(b"#!", offset):
        return src[:offset] + b"--" + src[offset:], True
    return src, False


def downlevel(src: bytes) -> bytes | None:
    """Return rewritten source, or None when no extension syntax is present."""
    src, changed = _comment_directive(src)
    if not _CANDIDATE.search(src):
        return src if changed else None
    while True:
        tokens = tokenize(src)
        for i, tok in enumerate(tokens):
            if tok.kind != "op":
                continue
            if tok.text == b"?" and i + 1 < len(tokens) and tokens[i + 1].text in (b".", b":", b"["):
                src = _rewrite_safe_nav(src, tokens, i)
                break
            if tok.text in _COMPOUND:
                src = _rewrite_compound(src, tokens, i)
                break
        else:
            return src if changed else None
        changed = True
