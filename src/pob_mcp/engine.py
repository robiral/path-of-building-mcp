"""Embedded Path of Building engine: LuaJIT (lupa) runtime confined to one worker thread."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
import zlib
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import paths
from .luasyntax import downlevel

log = logging.getLogger("pob_mcp.engine")

LUA_THREAD_STACK = 64 * 1024 * 1024


class PobError(RuntimeError):
    """Raised when the PoB engine rejects a call."""


MAX_INFLATE = 256 * 1024 * 1024


def _deny_attributes(obj: Any, name: Any, is_setting: bool) -> Any:
    raise AttributeError("Python attribute access from Lua is disabled")


def _inflate(data: bytes):
    try:
        inflater = zlib.decompressobj(47)
        out = inflater.decompress(bytes(data), MAX_INFLATE)
        if inflater.unconsumed_tail:
            return None, b"decompressed data too large"
        return out
    except zlib.error as exc:
        return None, str(exc).encode()


def _deflate(data: bytes, gzip: Any = None):
    compressor = zlib.compressobj(9, zlib.DEFLATED, 31 if gzip else 15)
    return compressor.compress(bytes(data)) + compressor.flush()


def _posix(path: Path) -> bytes:
    return str(path).replace("\\", "/").encode()


def _pin_data_dirs() -> None:
    """Make relative data-directory settings absolute while the launch directory is still current: boot changes it."""
    for name in ("POB_MCP_HOME", "POB_BUILDS_DIR"):
        value = os.environ.get(name)
        if value:
            os.environ[name] = str(Path(value).expanduser().resolve())


class PobEngine:
    """Owns one headless PoB instance. All Lua access happens on a single worker thread."""

    def __init__(self, pob_root: Path | None = None):
        root = pob_root or paths.find_pob_root()
        if root is None:
            raise PobError(
                "Path of Building source not found. Run `pob-mcp setup` or set POB_PATH to a PoB Community checkout."
            )
        self.pob_root = Path(root).resolve()
        self.base_cwd = Path.cwd()
        _pin_data_dirs()
        self.home = paths.home_dir().resolve()
        self.user = paths.user_dir().resolve()
        self.builds = paths.builds_dir().resolve()
        self.logs: deque[str] = deque(maxlen=400)
        self._src_cache: dict[tuple[str, float], bytes | None] = {}
        old = threading.stack_size(LUA_THREAD_STACK)
        try:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pob-lua")
            self._boot_future: Future = self._executor.submit(self._boot)
        finally:
            threading.stack_size(old)
        self._lua = None
        self._call = None
        self.boot_seconds: float | None = None

    def _load_source(self, path: bytes):
        file = Path(path.decode("utf-8", "replace"))
        if not file.is_absolute():
            file = Path.cwd() / file
        try:
            key = (str(file), file.stat().st_mtime)
        except OSError:
            return None
        if key not in self._src_cache:
            self._src_cache[key] = downlevel(file.read_bytes())
        return self._src_cache[key]

    def _log(self, text: bytes) -> None:
        line = text.decode("utf-8", "replace")
        self.logs.append(line)
        log.debug("pob: %s", line)

    def _boot(self) -> None:
        from lupa import luajit21

        started = time.monotonic()
        src = self.pob_root / "src"
        os.chdir(src)
        lua = luajit21.LuaRuntime(
            encoding=None,
            unpack_returned_tuples=True,
            register_eval=False,
            register_builtins=False,
            attribute_filter=_deny_attributes,
        )
        g = lua.globals()
        g[b"python"] = None
        g[b"POBMCP_SRC"] = _posix(src)
        g[b"POBMCP_RUNTIME"] = _posix(self.pob_root / "runtime")
        g[b"POBMCP_USER"] = _posix(self.user)
        g[b"POBMCP_SANDBOX"] = _posix(self.home)
        g[b"POBMCP_SHIM"] = _posix(paths.LUA_DIR / "utf8_shim.lua")
        g[b"POBMCP_API_DIR"] = _posix(paths.LUA_DIR / "api")
        g[b"POBMCP_LOG"] = self._log
        g[b"POBMCP_INFLATE"] = _inflate
        g[b"POBMCP_DEFLATE"] = _deflate
        g[b"POBMCP_MAKEDIR"] = lambda p: os.makedirs(p.decode(), exist_ok=True) or True
        g[b"POBMCP_LOADSRC"] = self._load_source
        lua.execute((paths.LUA_DIR / "host.lua").read_bytes())
        lua.execute(b'dofile(POBMCP_API_DIR .. "/init.lua")')
        self._call = lua.eval(b"POBMCP.call")
        self._lua = lua
        self.boot_seconds = time.monotonic() - started
        log.info("PoB engine ready in %.2fs", self.boot_seconds)

    def wait_ready(self, timeout: float | None = None) -> None:
        """Block until the engine has booted (re-raising any boot failure)."""
        self._boot_future.result(timeout)

    def _invoke(self, method: str, args: dict[str, Any]) -> Any:
        payload = json.dumps(args, ensure_ascii=False).encode()
        raw = self._call(method.encode(), payload)
        reply = json.loads(raw.decode("utf-8", "replace"))
        if not reply.get("ok"):
            raise PobError(reply.get("error") or "unknown PoB error")
        return reply.get("result")

    def call(self, method: str, **args: Any) -> Any:
        """Run an API method synchronously on the Lua thread."""
        self.wait_ready()
        clean = {k: v for k, v in args.items() if v is not None}
        return self._executor.submit(self._invoke, method, clean).result()

    async def acall(self, method: str, **args: Any) -> Any:
        """Async wrapper around :meth:`call` for MCP handlers."""
        await asyncio.wrap_future(self._boot_future)
        clean = {k: v for k, v in args.items() if v is not None}
        return await asyncio.wrap_future(self._executor.submit(self._invoke, method, clean))

    def resolve_path(self, path: str) -> Path:
        """Resolve a user-supplied path against the directory the server was started from."""
        candidate = Path(path).expanduser()
        return candidate if candidate.is_absolute() else self.base_cwd / candidate

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
