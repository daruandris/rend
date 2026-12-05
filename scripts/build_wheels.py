"""Package precompiled Windows x64 RSR executables as separate Rend wheels."""

import argparse
import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "avx2": "avx2",
    "avx2fma": "avx2_fma",
    "avx512f": "avx512f",
    "avx512full": "avx512_full",
}
PROJECT_FILES = (
    "setup.py",
    "README.md",
    "LICENSE.MD",
    "COMMERCIAL.md",
    "OUTPUT-LICENSE.md",
    "THIRD_PARTY_NOTICES.txt",
    "THIRD_PARTY/LICENSE.RUST-STDLIB.txt",
    "THIRD_PARTY/PYTHON-DEPENDENCY-NOTICES.txt",
)


def verify_windows_x64(exe):
    with exe.open("rb") as stream:
        dos_header = stream.read(64)
        if len(dos_header) == 64 and dos_header[:2] == b"MZ":
            stream.seek(struct.unpack_from("<I", dos_header, 60)[0])
            pe_header = stream.read(26)
            if len(pe_header) == 26 and pe_header[:6] == b"PE\0\0\x64\x86":
                flags = struct.unpack_from("<H", pe_header, 22)[0]
                if flags & 0x0002 and not flags & 0x2000 and pe_header[24:] == b"\x0b\x02":
                    return
    raise ValueError(f"Expected a Windows x64 executable: {exe}")


def build_wheel(exe, variant, output, *, no_isolation):
    with tempfile.TemporaryDirectory(prefix="rend-wheel-") as directory:
        source = Path(directory)
        for name in PROJECT_FILES:
            target = source / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        base_version = tomllib.loads(pyproject)["project"]["version"]
        if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", base_version) is None:
            raise ValueError(f"Expected a release version x.y.z: {base_version}")
        version = f"{base_version}+{variant}"
        pyproject = pyproject.replace(f'version = "{base_version}"', f'version = "{version}"', 1)
        if tomllib.loads(pyproject)["project"]["version"] != version:
            raise ValueError("Could not set the staged wheel version")
        (source / "pyproject.toml").write_text(pyproject, encoding="utf-8")

        package = source / "src" / "rend"
        shutil.copytree(
            ROOT / "src" / "rend",
            package,
            ignore=shutil.ignore_patterns("_bin", "__pycache__", "*.pyc"),
        )
        binary = package / "_bin" / "rsr.exe"
        binary.parent.mkdir()
        shutil.copyfile(exe, binary)
        with binary.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        notices = source / "THIRD_PARTY_NOTICES.txt"
        notices.write_text(
            f"Packaged RSR executable SHA-256 ({variant}): {digest}\n\n"
            + notices.read_text(encoding="utf-8"),
            encoding="utf-8",
        )

        staged_dist = source / "dist"
        command = [sys.executable, "-m", "build", "--wheel", "--outdir", str(staged_dist)]
        if no_isolation:
            command.append("--no-isolation")
        subprocess.run(command, cwd=source, check=True)
        wheel = staged_dist / f"rend-{version}-py3-none-win_amd64.whl"
        return Path(shutil.copyfile(wheel, output / wheel.name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--all", action="store_true", help="Build all four CPU variants")
    selection.add_argument("--variant", choices=PROFILES, help="Build one CPU variant")
    parser.add_argument("--bin-dir", type=Path, default=ROOT / "binaries")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument(
        "--no-isolation", action="store_true", help="Use installed build dependencies"
    )
    args = parser.parse_args()

    variants = PROFILES if args.all else (args.variant,)
    executables = {variant: args.bin_dir / PROFILES[variant] / "rsr.exe" for variant in variants}
    for exe in executables.values():
        try:
            verify_windows_x64(exe)
        except (OSError, ValueError) as error:
            parser.error(str(error))

    args.out.mkdir(parents=True, exist_ok=True)
    for variant, exe in executables.items():
        wheel = build_wheel(exe, variant, args.out, no_isolation=args.no_isolation)
        with wheel.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        wheel.with_suffix(".whl.sha256").write_text(f"{digest}  {wheel.name}\n", encoding="ascii")
        print(wheel)


if __name__ == "__main__":
    main()
