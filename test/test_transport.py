"""Tests exercise the Python subprocess/JSON transport with a fake Popen."""

import io
import json
from threading import Event

import pytest

from rend.regressor import SymbolicRegressor


class FakeStdin:
    def __init__(self):
        self.data = ""
        self.closed = False

    def write(self, text):
        self.data += text

    def close(self):
        self.closed = True


class FakeProcess:
    def __init__(self, lines, *, returncode=0, stderr="", stderr_stream=None):
        self.stdin = FakeStdin()
        self.stdout = io.StringIO("\n".join(lines) + "\n")
        self.returncode = returncode
        self.stderr_text = stderr
        self.stderr_stream = stderr_stream
        self.killed = False

    def wait(self):
        if self.stderr_stream and self.stderr_text:
            self.stderr_stream.write(self.stderr_text)
            self.stderr_stream.flush()
        return self.returncode

    def poll(self):
        return self.returncode if not self.killed else -9

    def kill(self):
        self.killed = True
        self.returncode = -9


def bridge(tmp_path, monkeypatch, messages, **kwargs):
    import rend.regressor as module

    binary = tmp_path / ("rsr.exe" if module.sys.platform == "win32" else "rsr")
    binary.write_text("fake executable; never invoked", encoding="utf-8")
    created = []

    def spawn(*args, **kw):
        fake = FakeProcess(messages, stderr_stream=kw["stderr"], **kwargs)
        created.append(fake)
        return fake

    monkeypatch.setattr(module.subprocess, "Popen", spawn)
    regressor = SymbolicRegressor()
    regressor.binary_path = binary  # Simulate the installed wheel.
    return regressor, created


def test_missing_rust_executable_is_clean_error(tmp_path):
    regressor = SymbolicRegressor()
    regressor.binary_path = tmp_path / "missing-rsr"
    with pytest.raises(FileNotFoundError, match="Rust executable"):
        list(regressor.fit_stream_solid([], {}))


def test_valid_protocol_and_weight_mask_sent_without_rust(tmp_path, monkeypatch):
    final = {"type": "final", "pareto_front": []}
    reg, created = bridge(tmp_path, monkeypatch, [json.dumps(final)])
    rows = [
        {
            "test_type": "planar",
            "tag": "a",
            "stretches": [1.2, 1.0, 0.91],
            "stresses": [0.4],
            "weight": 3.0,
        },
        {"test_type": "shear", "tag": "fs", "stretches": [-0.2], "stresses": [-0.1], "weight": 1.0},
    ]
    assert list(reg.fit_stream_solid(rows, {"generations": 1})) == [final]
    request = json.loads(created[0].stdin.data)
    assert request["solid_data"] == rows
    assert request["generations"] == 1
    assert created[0].stdin.closed


@pytest.mark.parametrize(
    "messages,expected",
    [
        (["not json"], "Invalid Rust JSON"),
        (["[]"], "Unexpected Rust response"),
        ([json.dumps({"other": "nothing"})], "Unexpected Rust response"),
        ([json.dumps({"type": "verbose", "g": 1})], "no final response"),
    ],
)
def test_malformed_engine_stream_fails_in_controlled_way(tmp_path, monkeypatch, messages, expected):
    reg, _ = bridge(tmp_path, monkeypatch, messages)
    with pytest.raises(RuntimeError, match=expected):
        list(reg.fit_stream_solid([], {"generations": 1}))


def test_nonzero_exit_is_propagated_with_stderr(tmp_path, monkeypatch):
    reg, _ = bridge(
        tmp_path,
        monkeypatch,
        [json.dumps({"type": "final", "pareto_front": []})],
        returncode=9,
        stderr="out of memory",
    )
    with pytest.raises(RuntimeError, match="code 9") as error:
        list(reg.fit_stream_solid([], {}))
    assert "out of memory" in str(error.value)


def test_nonfatal_stderr_is_an_event(tmp_path, monkeypatch):
    reg, _ = bridge(
        tmp_path,
        monkeypatch,
        [json.dumps({"type": "final", "pareto_front": []})],
        stderr="diagnostic",
    )
    messages = list(reg.fit_stream_solid([], {}))
    assert messages[-1] == {"type": "stderr", "msg": "diagnostic"}


def test_nan_request_never_reaches_rust_as_invalid_json(tmp_path, monkeypatch):
    reg, created = bridge(
        tmp_path, monkeypatch, [json.dumps({"type": "final", "pareto_front": []})]
    )
    with pytest.raises(ValueError, match="Out of range float values"):
        list(reg.fit_stream_solid([{"weight": float("nan")}], {}))
    assert created[0].stdin.data == ""


def test_interrupt_stops_the_process_and_unblocks_its_reader(tmp_path, monkeypatch):
    from rend import regressor as module

    stopped = Event()
    message = {"type": "log", "msg": "search started"}

    class BlockingStdout(io.StringIO):
        def __iter__(self):
            yield json.dumps(message)
            assert stopped.wait(timeout=5), "Reader never released by process shutdown"

    process = FakeProcess([], returncode=None)
    process.stdout = BlockingStdout()
    original_kill = process.kill

    def kill():
        original_kill()
        stopped.set()

    monkeypatch.setattr(process, "kill", kill)
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: process)
    binary = tmp_path / "rsr"
    binary.touch()
    bridge = SymbolicRegressor()
    bridge.binary_path = binary

    with pytest.raises(KeyboardInterrupt), bridge.events([], {}) as events:
        assert events.get(timeout=5) == message
        raise KeyboardInterrupt

    assert process.killed and process.stdin.closed and process.stdout.closed
