"""Run the documented Rend examples and keep their evidence for write-up."""

import argparse
import ast
import csv
import importlib.metadata
import importlib.util
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp


WRAPPER = Path(__file__).resolve().parents[1]
EXAMPLES = WRAPPER / "examples"
DEFAULT_OUTPUT = WRAPPER / "results" / "example_workflows"


@dataclass(frozen=True)
class Job:
    name: str
    script: str
    csv_file: str
    input_name: str | None = None
    max_generations: int | None = None
    uniform_weights: bool = False


JOBS = (
    Job("treloar", "treloar.py", "treloar.csv", max_generations=5000),
    Job("fiber_composit", "fiber_composit.py", "fiber_composit.csv", max_generations=3000),
    Job(
        "reinforced_membran",
        "reinforced_membran.py",
        "reinforced_membran.csv",
        max_generations=1200,
    ),
    Job(
        "reinforced_membran_uniform",
        "reinforced_membran.py",
        "reinforced_membran.csv",
        max_generations=1200,
        uniform_weights=True,
    ),
    Job("soft_elastometer", "soft_elastometer.py", "elastomer.csv"),
    Job("foam", "foam.py", "foam.csv", max_generations=1200),
    Job("foam_mid", "foam.py", "foam_mid.csv", "foam.csv", max_generations=1200),
    Job("soft_beam", "soft_beam.py", "bcc.csv"),
)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def runtime():
    spec = importlib.util.find_spec("rend")
    if spec is None or spec.origin is None:
        raise ValueError("Rend is missing from this Python environment.")
    package = Path(spec.origin).parent
    binary = package / "_bin" / ("rsr.exe" if os.name == "nt" else "rsr")
    if not binary.is_file():
        raise ValueError(f"Rend's Rust executable is missing: {binary}")
    try:
        version = importlib.metadata.version("rend")
    except importlib.metadata.PackageNotFoundError:
        version = None
    return {
        "python": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "rend_version": version,
        "rend_binary": str(binary),
    }


def write_status(attempt, record):
    path = attempt / "run.json"
    staging = attempt / "run.json.tmp"
    staging.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    staging.replace(path)


def research_script(script, job):
    """Apply the recorded overrides to an archived copy of the tutorial."""
    source = script.read_text(encoding="utf-8")
    if job.max_generations is None:
        return source

    overrides = {"max_generations": str(job.max_generations)}
    if job.uniform_weights:
        overrides["edge_weighting"] = "None"
    lines = source.splitlines(keepends=True)
    edits = {}
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.keyword) and node.arg in overrides:
            if node.arg in edits:
                raise ValueError(f"{script.name}: multiple {node.arg} arguments")
            edits[node.arg] = node
    if edits.keys() != overrides.keys():
        raise ValueError(f"{script.name}: missing arguments for the recorded configuration")
    for name, node in sorted(edits.items(), key=lambda item: item[1].lineno, reverse=True):
        first_line = node.lineno - 1
        indent = " " * node.col_offset
        lines[first_line : node.end_lineno] = [f"{indent}{name}={overrides[name]},\n"]
    return "".join(lines)


def run_job(job, output, environment):
    script = EXAMPLES / job.script
    source = EXAMPLES / "data" / job.csv_file
    job_dir = output / job.name

    job_dir.mkdir(parents=True, exist_ok=True)
    prefix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
    attempt = Path(mkdtemp(prefix=prefix, dir=job_dir))
    snapshot = attempt / job.script
    input_csv = attempt / (job.input_name or job.csv_file)
    snapshot.write_text(research_script(script, job), encoding="utf-8")
    shutil.copyfile(source, input_csv)
    with input_csv.open(encoding="utf-8-sig", newline="") as stream:
        counts = Counter((row["TestType"], row["Tag"]) for row in csv.DictReader(stream))
    command = [sys.executable, "-u", str(snapshot)]
    record = {
        "job": job.name,
        "runtime": environment,
        "command": command,
        "original_script": str(script),
        "original_csv": str(source),
        "generation_cap_override": job.max_generations,
        "uniform_weights_override": job.uniform_weights,
        "rows": sum(counts.values()),
        "curves": [
            {"mode": mode, "tag": tag, "rows": count}
            for (mode, tag), count in sorted(counts.items())
        ],
        "status": "running",
        "started_at": utc_now(),
    }
    write_status(attempt, record)
    print(f"[run] {job.name} · {attempt / 'console.log'}", flush=True)
    started = time.monotonic()
    try:
        with (attempt / "console.log").open("wb") as console:
            with subprocess.Popen(
                command,
                cwd=attempt,
                stdout=console,
                stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            ) as process:
                try:
                    while True:
                        try:
                            exit_code = process.wait(timeout=0.1)
                            break
                        except subprocess.TimeoutExpired:
                            continue  # Let Windows dispatch Ctrl+C while waiting.
                except KeyboardInterrupt:
                    # The example receives the console Ctrl+C on Windows too.
                    if os.name != "nt" and process.poll() is None:
                        process.send_signal(signal.SIGINT)
                    process.wait()
                    raise
        if exit_code == 130:
            raise KeyboardInterrupt
        reports = list((attempt / "results").glob("*/result.html"))
        record["exit_code"] = exit_code
        if exit_code == 0 and len(reports) == 1:
            record.update(status="completed", report=reports[0].relative_to(attempt).as_posix())
        else:
            record.update(
                status="failed",
                error=f"Exit code {exit_code}; found {len(reports)} report(s).",
            )
    except KeyboardInterrupt:
        record["status"] = "interrupted"
        raise
    except OSError as exc:
        record.update(status="failed", error=str(exc))
    finally:
        record.update(finished_at=utc_now(), elapsed_seconds=round(time.monotonic() - started, 3))
        record["artifacts"] = sorted(
            p.relative_to(attempt).as_posix()
            for p in (attempt / "results").rglob("*")
            if p.is_file()
        )
        write_status(attempt, record)
    completed = record["status"] == "completed"
    print(
        f"[{record['status']}] {job.name} · {record.get('report', record.get('error'))}", flush=True
    )
    return completed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--only", nargs="+", choices=[job.name for job in JOBS])
    parser.add_argument(
        "--dry-run", action="store_true", help="List selected commands without running them."
    )
    args = parser.parse_args(argv)
    output = args.output_dir.resolve()
    jobs = [job for job in JOBS if args.only is None or job.name in args.only]
    print(f"Output directory: {output}", flush=True)
    if args.dry_run:
        for job in jobs:
            filename = job.input_name or job.csv_file
            settings = [f"up to {job.max_generations} generations"] if job.max_generations else []
            if job.uniform_weights:
                settings.append("uniform weights")
            suffix = f" ({', '.join(settings)})" if settings else ""
            print(
                f"{job.name}: copy data/{job.csv_file} as {filename}; python {job.script}{suffix}"
            )
        return 0
    try:
        environment = runtime()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    failed = []
    try:
        for job in jobs:
            if not run_job(job, output, environment):
                failed.append(job.name)
    except KeyboardInterrupt:
        print("Interrupted.")
        return 130
    if failed:
        print("Failed jobs: " + ", ".join(failed), file=sys.stderr)
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
