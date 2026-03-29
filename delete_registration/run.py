#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import json
import sys
from pathlib import Path


def main() -> None:
    """Remove existing Adobe device credentials from the .adept directory."""
    tool_dir = Path(__file__).resolve().parent
    adept_dir = (tool_dir / "../.adept").resolve()

    # Guard: nothing to delete if credentials don't exist
    if not (adept_dir / "activation.xml").exists():
        json.dump(
            {"status": "error", "message": "No device credentials found to delete."},
            sys.stdout,
        )
        sys.exit(1)

    # Remove only the 3 known credential files; leave the directory and any
    # other contents (e.g. loans/) intact.
    for filename in ("device.xml", "devicesalt", "activation.xml"):
        (adept_dir / filename).unlink(missing_ok=True)

    json.dump(
        {"status": "ok", "message": "Device credentials deleted successfully."},
        sys.stdout,
    )


main()
