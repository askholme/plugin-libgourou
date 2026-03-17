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
    """Download and decrypt an EPUB from an ACSM file."""
    params = json.load(sys.stdin)
    acsm_path = params["acsm_file"]

    # Resolve binary paths relative to this tool's directory
    tool_dir = Path(__file__).resolve().parent
    plugin_dir = tool_dir.parent

    acsmdownloader = (plugin_dir / "bin" / "acsmdownloader").resolve()
    adept_remove = (plugin_dir / "bin" / "adept_remove").resolve()

    for binary in (acsmdownloader, adept_remove):
        if not binary.exists() or not os.access(binary, os.X_OK):
            sys.stderr.write(f"Binary not found or not executable: {binary}\n")
            sys.exit(1)

    # Check device credentials
    adept_dir = (plugin_dir / ".adept").resolve()
    activation_xml = adept_dir / "activation.xml"
    if not activation_xml.exists():
        sys.stderr.write("Device is not registered. Run register_device first.\n")
        sys.exit(1)

    device_xml = adept_dir / "device.xml"
    devicesalt = adept_dir / "devicesalt"

    # Set up output directory
    output_dir = Path("/tmp/plugin-libgourou")
    output_dir.mkdir(parents=True, exist_ok=True)

    drm_epub = output_dir / "book_drm.epub"
    clean_epub = output_dir / "book.epub"

    # Step 1: Fulfill ACSM to get DRM'd EPUB
    result = subprocess.run(
        [
            str(acsmdownloader),
            "-f",
            acsm_path,
            "-d",
            str(device_xml),
            "-a",
            str(activation_xml),
            "-k",
            str(devicesalt),
            "-o",
            str(drm_epub),
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)

    # Step 2: Strip DRM from the downloaded EPUB
    result = subprocess.run(
        [
            str(adept_remove),
            "-f",
            str(drm_epub),
            "-d",
            str(device_xml),
            "-a",
            str(activation_xml),
            "-k",
            str(devicesalt),
            "-o",
            str(clean_epub),
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        sys.stderr.buffer.write(result.stderr)
        sys.exit(result.returncode)

    # Step 3: Remove intermediate DRM'd file
    drm_epub.unlink(missing_ok=True)

    json.dump(
        {
            "status": "ok",
            "file": "book.epub",
            "message": "Book downloaded and decrypted successfully.",
        },
        sys.stdout,
    )


main()
