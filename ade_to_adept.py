#!/usr/bin/env python3
"""
Convert macOS Adobe Digital Editions activation data to libgourou .adept format.

Reads:
  - activation.dat from ~/Library/Application Support/Adobe/Digital Editions/
    (or a provided path)
  - Device key from macOS Keychain (or provided via --device-key)

Produces:
  - .adept/device.xml
  - .adept/devicesalt
  - .adept/activation.xml

Two modes of operation:

1. WITH --device-key (recommended): Uses the real device key from macOS Keychain.
   The original PKCS12 and fingerprint are preserved exactly as registered with
   Adobe's servers. This produces a .adept that is an exact mirror of the ADE
   registration.

   To get the device key, run on your Mac:
     security find-generic-password -s "Digital Editions" -a "DeviceKey" -w

2. WITHOUT --device-key (fallback): Generates a fresh device key and reconstructs
   a new PKCS12. The fingerprint will differ from what Adobe has on file. This
   works for offline DRM removal but may fail when contacting Adobe's servers
   for ACSM fulfillment.
"""

import argparse
import hashlib
import os
import platform
import socket
import sys
import locale
from base64 import b64decode, b64encode
from pathlib import Path

try:
    import xml.etree.ElementTree as ET
except ImportError:
    print("ERROR: xml.etree.ElementTree not available", file=sys.stderr)
    sys.exit(1)

try:
    from cryptography.hazmat.primitives.serialization import (
        pkcs12,
        BestAvailableEncryption,
    )
    from cryptography.hazmat.primitives.serialization import load_der_private_key
    from cryptography import x509
    from cryptography.hazmat.backends import default_backend
except ImportError:
    print(
        "ERROR: 'cryptography' package required. Install with: pip install cryptography",
        file=sys.stderr,
    )
    sys.exit(1)


ADEPT_NS = "http://ns.adobe.com/adept"
DEVICE_KEY_SIZE = 16
DEVICE_SERIAL_LEN = 10  # 10 bytes = 20 hex chars


def find_activation_dat() -> Path | None:
    """Find activation.dat on macOS."""
    home = Path.home()
    ade_dir = home / "Library" / "Application Support" / "Adobe" / "Digital Editions"
    activation = ade_dir / "activation.dat"
    if activation.exists():
        return activation
    return None


def extract_field(root: ET.Element, section: str, field: str) -> str | None:
    """Extract a text field from activation.dat."""
    for elem in root:
        elem_tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if elem_tag == section:
            for child in elem:
                child_tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if child_tag == field:
                    return child.text.strip() if child.text else None
    return None


def extract_field_attr(
    root: ET.Element, section: str, field: str, attr: str
) -> str | None:
    """Extract an attribute from a field."""
    for elem in root:
        elem_tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if elem_tag == section:
            for child in elem:
                child_tag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if child_tag == field:
                    return child.attrib.get(attr)
    return None


def build_device_xml(serial: str, fingerprint: str) -> str:
    """Build device.xml content matching libgourou format."""
    hostname = socket.gethostname()
    sysname = platform.system()
    release = platform.release()
    loc = locale.getlocale()[0] or "en_US"

    return f"""<?xml version="1.0"?>
<adept:deviceInfo xmlns:adept="{ADEPT_NS}">
  <adept:deviceClass>Desktop</adept:deviceClass>
  <adept:deviceSerial>{serial}</adept:deviceSerial>
  <adept:deviceName>{hostname}</adept:deviceName>
  <adept:deviceType>standalone</adept:deviceType>
  <adept:version name="hobbes" value="10.0.4" />
  <adept:version name="clientOS" value="{sysname} {release}" />
  <adept:version name="clientLocale" value="{loc}" />
  <adept:fingerprint>{fingerprint}</adept:fingerprint>
</adept:deviceInfo>
"""


def rebuild_pkcs12(
    private_key_der: bytes, certificate_der: bytes, device_key: bytes
) -> bytes:
    """Create a new PKCS12 encrypted with base64(deviceKey) as password."""
    priv_key = load_der_private_key(
        private_key_der, password=None, backend=default_backend()
    )
    cert = x509.load_der_x509_certificate(certificate_der, default_backend())

    return pkcs12.serialize_key_and_certificates(
        name=None,
        key=priv_key,
        cert=cert,
        cas=None,
        encryption_algorithm=BestAvailableEncryption(b64encode(device_key)),
    )


def build_activation_xml(
    raw_xml: str,
    old_pkcs12_b64: str,
    new_pkcs12_b64: str,
    new_fingerprint: str,
    old_fingerprint: str,
) -> str:
    """Rebuild activation.xml from the raw activation.dat XML string.

    Uses string replacement to preserve the exact namespace prefix structure
    that libgourou requires (adept: prefixes on elements). Python's ElementTree
    mangles namespace prefixes during serialization, which breaks libgourou's
    XPath queries like '//adept:pkcs12'.
    """
    result = raw_xml

    if old_pkcs12_b64:
        result = result.replace(old_pkcs12_b64, new_pkcs12_b64)

    if old_fingerprint and new_fingerprint != old_fingerprint:
        result = result.replace(old_fingerprint, new_fingerprint)

    return result


def main():
    parser = argparse.ArgumentParser(
        description="Convert macOS ADE activation data to libgourou .adept format"
    )
    parser.add_argument(
        "-i",
        "--input",
        help="Path to activation.dat (auto-detected on macOS if not specified)",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=".adept",
        help="Output directory (default: .adept)",
    )
    parser.add_argument(
        "-k",
        "--device-key",
        help=(
            "Device key as hex string from macOS Keychain. "
            "Get it with: security find-generic-password "
            '-s "Digital Editions" -a "DeviceKey" -w'
        ),
    )
    args = parser.parse_args()

    # Find activation.dat
    if args.input:
        activation_path = Path(args.input)
    else:
        activation_path = find_activation_dat()

    if activation_path is None or not activation_path.exists():
        print(
            "ERROR: activation.dat not found. Specify path with -i.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Reading: {activation_path}")

    # Read raw XML to preserve namespace prefixes for libgourou compatibility
    raw_xml = activation_path.read_text(encoding="utf-8")

    # Parse activation.dat for field extraction
    ET.register_namespace("adept", ADEPT_NS)
    ET.register_namespace("", ADEPT_NS)
    tree = ET.parse(activation_path)
    root = tree.getroot()

    # Extract essential fields
    user_uuid = extract_field(root, "credentials", "user")
    pkcs12_b64 = extract_field(root, "credentials", "pkcs12")
    license_cert_b64 = extract_field(root, "credentials", "licenseCertificate")
    private_key_b64 = extract_field(root, "credentials", "privateLicenseKey")
    username = extract_field(root, "credentials", "username")
    username_method = extract_field_attr(root, "credentials", "username", "method")
    device_uuid = extract_field(root, "activationToken", "device")
    orig_fingerprint = extract_field(root, "activationToken", "fingerprint")

    if not all([user_uuid, private_key_b64, license_cert_b64]):
        print(
            "ERROR: activation.dat is missing required fields "
            "(user, privateLicenseKey, licenseCertificate)",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"User: {username} ({username_method})")
    print(f"User UUID: {user_uuid}")
    print(f"Device UUID: {device_uuid}")

    # Decode the private key and certificate
    private_key_der = b64decode(private_key_b64)
    license_cert_der = b64decode(license_cert_b64)

    # Validate: private key should be valid RSA DER
    try:
        priv_key = load_der_private_key(
            private_key_der, password=None, backend=default_backend()
        )
        print(f"Private key: RSA-{priv_key.key_size}")
    except Exception as e:
        print(f"ERROR: Cannot parse privateLicenseKey: {e}", file=sys.stderr)
        sys.exit(1)

    # Validate: certificate matches the key
    try:
        cert = x509.load_der_x509_certificate(license_cert_der, default_backend())
        cert_pub = cert.public_key().public_numbers()
        priv_pub = priv_key.private_numbers().public_numbers
        if cert_pub.n != priv_pub.n:
            print(
                "WARNING: licenseCertificate does not match privateLicenseKey!",
                file=sys.stderr,
            )
        else:
            print("Certificate matches private key: OK")
    except Exception as e:
        print(f"WARNING: Cannot validate certificate: {e}", file=sys.stderr)

    # --- Determine device key and mode ---
    if args.device_key:
        # Mode 1: Real device key provided -- use original PKCS12 and fingerprint
        device_key = bytes.fromhex(args.device_key)
        if len(device_key) != DEVICE_KEY_SIZE:
            print(
                f"ERROR: Device key must be {DEVICE_KEY_SIZE} bytes "
                f"({DEVICE_KEY_SIZE * 2} hex chars), got {len(device_key)}",
                file=sys.stderr,
            )
            sys.exit(1)

        # Verify the key decrypts the original PKCS12
        try:
            test_key, test_cert, _ = pkcs12.load_key_and_certificates(
                b64decode(pkcs12_b64), b64encode(device_key), default_backend()
            )
            print(f"Device key verified: decrypts original PKCS12 OK")
        except Exception as e:
            print(
                f"ERROR: Device key does not decrypt the PKCS12: {e}",
                file=sys.stderr,
            )
            sys.exit(1)

        # Use original fingerprint and original PKCS12 (no reconstruction needed)
        fingerprint = orig_fingerprint
        activation_xml = raw_xml  # activation.dat used as-is
        print(f"Using original fingerprint: {fingerprint}")
        print("Mode: exact mirror of ADE registration")
    else:
        # Mode 2: No device key -- generate fresh key and reconstruct PKCS12
        print()
        print("WARNING: No --device-key provided. Generating fresh device key.")
        print("The fingerprint will differ from what Adobe has on file.")
        print("This works for offline DRM removal but may fail for ACSM fulfillment.")
        print("To get the real key, run on your Mac:")
        print(
            '  security find-generic-password -s "Digital Editions" -a "DeviceKey" -w'
        )
        print()

        device_key = os.urandom(DEVICE_KEY_SIZE)
        serial = os.urandom(DEVICE_SERIAL_LEN).hex()

        h = hashlib.sha1()
        h.update(serial.encode("ascii"))
        h.update(device_key)
        fingerprint = b64encode(h.digest()).decode("ascii")

        print(f"New device serial: {serial}")
        print(f"New fingerprint: {fingerprint}")

        # Rebuild PKCS12 with new device key
        print("Rebuilding PKCS12 with new device key...")
        new_pkcs12 = rebuild_pkcs12(private_key_der, license_cert_der, device_key)
        new_pkcs12_b64 = b64encode(new_pkcs12).decode("ascii")

        # Verify
        try:
            pkcs12.load_key_and_certificates(
                new_pkcs12, b64encode(device_key), default_backend()
            )
            print("PKCS12 verification: OK")
        except Exception as e:
            print(f"ERROR: New PKCS12 verification failed: {e}", file=sys.stderr)
            sys.exit(1)

        # Build activation.xml with replaced PKCS12 and fingerprint
        activation_xml = build_activation_xml(
            raw_xml, pkcs12_b64, new_pkcs12_b64, fingerprint, orig_fingerprint
        )

    # Build device.xml (serial is arbitrary, never sent to server)
    serial = os.urandom(DEVICE_SERIAL_LEN).hex()
    device_xml = build_device_xml(serial, fingerprint)

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Write files
    device_xml_path = output_dir / "device.xml"
    devicesalt_path = output_dir / "devicesalt"
    activation_xml_path = output_dir / "activation.xml"

    device_xml_path.write_text(device_xml)
    devicesalt_path.write_bytes(device_key)
    activation_xml_path.write_text(activation_xml)

    print()
    print(f"Output written to: {output_dir}/")
    print(f"  device.xml      ({device_xml_path.stat().st_size} bytes)")
    print(f"  devicesalt      ({devicesalt_path.stat().st_size} bytes)")
    print(f"  activation.xml  ({activation_xml_path.stat().st_size} bytes)")
    print()
    print("Usage with libgourou:")
    print(
        f"  acsmdownloader -d {device_xml_path} -a {activation_xml_path} "
        f"-k {devicesalt_path} -f book.acsm"
    )
    print()
    print(
        "Or copy the .adept directory to the working directory of the "
        "libgourou binaries."
    )


if __name__ == "__main__":
    main()
