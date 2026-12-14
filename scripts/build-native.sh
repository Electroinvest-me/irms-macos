#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
IRMS_ARCH=$(uname -m)
IRMS_MIN_OS=${MACOSX_DEPLOYMENT_TARGET:-14.0}
mkdir -p build/native/public-ca
cp resources/public-ca/*.cer build/native/public-ca/
swiftc -O -target "$IRMS_ARCH-apple-macos$IRMS_MIN_OS" \
    -file-prefix-map "$(pwd)=/src/irms-macos" \
    -debug-prefix-map "$(pwd)=/src/irms-macos" \
    native/KeychainHelper.swift -o build/native/IRMSKeychain \
    -framework AppKit -framework PDFKit -framework Security
