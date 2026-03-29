#!/usr/bin/env -S uv run
# /// script
# dependencies = []
# ///

import json
import shutil
import sys
from pathlib import Path


def main() -> None:
    """Upload pre-existing Adobe device credentials to the plugin's .adept directory."""
    params = json.load(sys.stdin)

    tool_dir = Path(__file__).resolve().parent
    adept_dir = (tool_dir / "../.adept").resolve()

    # Guard: refuse to overwrite existing credentials
    if (adept_dir / "activation.xml").exists():
        json.dump(
            {
                "status": "error",
                "message": "Device credentials already exist. Use delete_registration to remove them first.",
            },
            sys.stdout,
        )
        sys.exit(1)

    # Map of param key -> (source path from params, target filename in adept_dir)
    files = [
        ("device_xml", "device.xml"),
        ("devicesalt", "devicesalt"),
        ("activation_xml", "activation.xml"),
    ]

    # Validate all input files exist and are non-empty
    for param_key, _target_name in files:
        src = params[param_key]
        if not Path(src).is_file() or Path(src).stat().st_size == 0:
            json.dump(
                {
                    "status": "error",
                    "message": f"Input file is missing or empty: {param_key} ({src})",
                },
                sys.stdout,
            )
            sys.exit(1)

    adept_dir.mkdir(parents=True, exist_ok=True)

    # Copy each credential file into the adept directory
    for param_key, target_name in files:
        shutil.copy2(params[param_key], adept_dir / target_name)

    json.dump(
        {"status": "ok", "message": "Device credentials uploaded successfully."},
        sys.stdout,
    )


main()
