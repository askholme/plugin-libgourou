#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import subprocess
import sys
from pathlib import Path


BINARIES = ["adept_activate", "acsmdownloader", "adept_remove"]


def binaries_ready() -> bool:
    """Return True if all required binaries exist and are executable."""
    bin_dir = Path("bin")
    return all(
        (bin_dir / name).is_file() and (bin_dir / name).stat().st_mode & 0o111
        for name in BINARIES
    )


def main() -> None:
    # Ensure the .adept directory exists for credential storage.
    Path(".adept").mkdir(exist_ok=True)

    if binaries_ready():
        print("Binaries ready.")
        sys.exit(0)

    # Attempt to compile from source.
    result = subprocess.run(["./build.sh"], capture_output=True, text=True)
    if result.returncode == 0:
        print("Binaries compiled successfully.")
        sys.exit(0)
    else:
        print("Build failed:")
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        sys.exit(1)


main()
