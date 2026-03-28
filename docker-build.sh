#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE_NAME="plugin-libgourou-builder"

echo "Building inside Docker..."
docker build --pull --no-cache --platform linux/amd64 -f "$SCRIPT_DIR/Dockerfile.build" -t "$IMAGE_NAME" "$SCRIPT_DIR"

echo "Extracting binaries..."
CONTAINER=$(docker create "$IMAGE_NAME")
mkdir -p "$SCRIPT_DIR/bin"
docker cp "$CONTAINER:/build/bin/." "$SCRIPT_DIR/bin/"
docker rm "$CONTAINER" > /dev/null

echo "Done. Binaries in bin/:"
ls -la "$SCRIPT_DIR/bin/"
