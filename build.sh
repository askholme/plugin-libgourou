#!/usr/bin/env bash
set -e

# Change to the plugin root (the directory containing this script).
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Extract source from tarball if libgourou/ directory doesn't exist.
if [ ! -d "$SCRIPT_DIR/libgourou" ]; then
    echo "Extracting libgourou.tgz..."
    tar xzf "$SCRIPT_DIR/libgourou.tgz" -C "$SCRIPT_DIR"
fi

cd "$SCRIPT_DIR/libgourou"

# Create export header stubs (the cmake branch needs these but only generates
# them via CMake's GenerateExportHeader).
cat > include/libgourou_export.h << 'EOF'
#ifndef LIBGOUROU_EXPORT_H
#define LIBGOUROU_EXPORT_H
#define LIBGOUROU_EXPORT
#define LIBGOUROU_NO_EXPORT
#endif
EOF
cp include/libgourou_export.h utils/gourou_utils_export.h

# Fetch pugixml and updfparser if not already present.
if [ ! -d lib/pugixml ]; then
    git clone --depth 1 -b latest https://github.com/zeux/pugixml.git lib/pugixml
fi
if [ ! -d lib/updfparser ]; then
    git clone --depth 1 https://github.com/SamuelMarks/updfparser.git lib/updfparser
    cd lib/updfparser && make BUILD_STATIC=1 BUILD_SHARED=0 && cd ../..
fi

# Compile libgourou (manual build — the Makefile doesn't match this branch).
mkdir -p obj
CXXFLAGS="-Wall -fPIC -I./include -I./lib/pugixml/src/ -I./lib/updfparser/include -O2"

for f in src/libgourou.cpp src/user_drm.cpp src/device.cpp src/fulfillment_item.cpp src/loan_token.cpp src/bytearray.cpp; do
    base=$(basename "$f" .cpp)
    g++ $CXXFLAGS -c "$f" -o "obj/$base.o"
done
g++ $CXXFLAGS -c lib/pugixml/src/pugixml.cpp -o obj/pugixml.o

ar crs libgourou.a obj/*.o lib/updfparser/libupdfparser.a

# Build CLI utilities.
cd utils
UTIL_CXXFLAGS="-Wall -fPIC -I../include -I../lib/pugixml/src/ -I../lib/updfparser/include -I. -I/usr/local/include -O2"
UTIL_LDFLAGS="-L.. -lgourou -L../lib/updfparser -lupdfparser -L/usr/local/lib -Wl,-Bstatic -lcurl -lzip -lssl -lcrypto -lz -Wl,-Bdynamic -lpthread -ldl"

g++ $UTIL_CXXFLAGS -c drmprocessorclientimpl.cpp -o drmprocessorclientimpl.o
g++ $UTIL_CXXFLAGS -c utils_common.cpp -o utils_common.o

for util in acsmdownloader adept_activate adept_remove; do
    g++ $UTIL_CXXFLAGS -c "$util.cpp" -o "$util.o"
    g++ "$util.o" drmprocessorclientimpl.o utils_common.o $UTIL_LDFLAGS -o "$util"
done
cd ..

# Copy binaries to plugin bin directory.
mkdir -p "$SCRIPT_DIR/bin"
cp utils/adept_activate utils/acsmdownloader utils/adept_remove "$SCRIPT_DIR/bin/"

echo "Build successful: adept_activate, acsmdownloader, adept_remove placed in bin/."
