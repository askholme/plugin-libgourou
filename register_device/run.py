#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> None:
    """Register an Adobe device using adept_activate."""
    params = json.load(sys.stdin)
    username = params["username"]
    password = params["password"]

    # Resolve binary path relative to this tool's directory
    tool_dir = Path(__file__).parent
    binary = (tool_dir / "../bin/adept_activate").resolve()

    if not binary.exists() or not os.access(binary, os.X_OK):
        json.dump(
            {
                "status": "error",
                "message": f"Binary not found or not executable: {binary}",
            },
            sys.stdout,
        )
        sys.exit(1)

    # Adept credentials directory at plugin root
    adept_dir = (tool_dir / "../.adept").resolve()

    # If already registered, refuse to avoid hitting Adobe's device limit
    if (adept_dir / "activation.xml").exists():
        json.dump(
            {
                "status": "error",
                "message": "Device credentials already exist. Use delete_registration to remove them first.",
            },
            sys.stdout,
        )
        sys.exit(1)

    adept_dir.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [str(binary), "-u", username, "-p", password, "-O", str(adept_dir), "-r"],
        capture_output=True,
    )

    if result.returncode != 0:
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)

    json.dump(
        {"status": "ok", "message": "Device registered successfully."}, sys.stdout
    )


main()
