# SPDX-FileCopyrightText: 2026 Daru András
# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

"""Streaming JSON bridge to the precompiled Rust search executable."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from contextlib import contextmanager, suppress
from pathlib import Path
from queue import Queue
from threading import Lock, Thread


class SymbolicRegressor:
    """Internal transport. User-facing configuration lives in MaterialRegressor."""

    def __init__(self):
        filename = "rsr.exe" if sys.platform == "win32" else "rsr"
        self.binary_path = Path(__file__).resolve().parent / "_bin" / filename
        self._process_lock = Lock()
        self._process = None
        self._stopped = False

    @contextmanager
    def events(self, solid_data, request_config):
        queue = Queue()

        def read():
            try:
                for message in self.fit_stream_solid(solid_data, request_config):
                    queue.put(message)
            except Exception as exc:
                queue.put(exc)
            finally:
                queue.put(None)

        reader = Thread(target=read, name="rend-search-reader")
        try:
            reader.start()
            yield queue
        finally:
            with self._process_lock:
                self._stopped = True
                if self._process is not None and self._process.poll() is None:
                    self._process.kill()
            if reader.ident is not None:
                reader.join()

    def fit_stream_solid(self, solid_data: list[dict], request_config: dict):
        if not self.binary_path.is_file():
            raise FileNotFoundError(f"Rust executable not found: {self.binary_path}")
        request = dict(request_config, solid_data=solid_data)
        # Let Python handle the terminal interrupt, then stop Rust from the owner.
        process_group = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if sys.platform == "win32"
            else {"start_new_session": True}
        )
        with tempfile.TemporaryFile(mode="w+t", encoding="utf-8") as stderr:
            with self._process_lock:
                if self._stopped:
                    return
                process = subprocess.Popen(
                    [str(self.binary_path)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=stderr,
                    encoding="utf-8",
                    bufsize=1,
                    **process_group,
                )
                self._process = process
            found_final = False
            try:
                assert process.stdin is not None and process.stdout is not None
                process.stdin.write(json.dumps(request, allow_nan=False) + "\n")
                process.stdin.close()
                for raw_line in process.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        message = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise RuntimeError(
                            f"Invalid Rust JSON message: {line[:400]} ({exc})"
                        ) from exc
                    if not isinstance(message, dict) or not isinstance(message.get("type"), str):
                        raise RuntimeError(f"Unexpected Rust response: {line[:400]}")
                    found_final |= message["type"] == "final"
                    yield message
                code = process.wait()
                stderr.seek(0)
                detail = stderr.read().strip()
                if code != 0 or not found_final:
                    raise RuntimeError(
                        f"Rust exited with code {code}; {detail or 'no final response received'}"
                    )
                if detail:
                    # Informative diagnostics printed to Rust stderr, not Python warnings.
                    yield {"type": "stderr", "msg": detail}
            finally:
                with self._process_lock:
                    if process.poll() is None:
                        process.kill()
                    self._process = None
                process.wait()
                if process.stdin and not process.stdin.closed:
                    with suppress(BrokenPipeError):
                        process.stdin.close()
                if process.stdout:
                    process.stdout.close()
