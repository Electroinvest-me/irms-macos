#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export MACOSX_DEPLOYMENT_TARGET=${MACOSX_DEPLOYMENT_TARGET:-14.0}
sh scripts/build-native.sh
.venv/bin/python scripts/third_party_notices.py
.venv/bin/python -m PyInstaller --noconfirm --clean --windowed \
    --name "IRMS Mac" --osx-bundle-identifier "me.electroinvest.irmsmac" \
    --target-arch "$(uname -m)" \
    --add-binary "build/native/IRMSKeychain:." \
    --add-data "UPUTSTVO.txt:." \
    --add-data "resources/public-ca:public-ca" \
    --add-data "LICENSE:." \
    --add-data "build/third-party:third-party" \
    --collect-data pyhanko --collect-data pyhanko_certvalidator \
    --hidden-import irms_mac.app --hidden-import irms_mac.server \
    --hidden-import AppKit --hidden-import Foundation \
    --hidden-import Security \
    launch.py
.venv/bin/python - <<'PY'
import plistlib
from pathlib import Path
p = Path('dist/IRMS Mac.app/Contents/Info.plist')
info = plistlib.loads(p.read_bytes())
info.update(LSMinimumSystemVersion='14.0', CFBundleShortVersionString='0.1.0',
            CFBundleVersion='1', NSHumanReadableCopyright='Copyright 2026 Electroinvest. MIT license.')
p.write_bytes(plistlib.dumps(info))
PY
codesign --force --sign - --timestamp=none "dist/IRMS Mac.app"
codesign --verify --deep --strict "dist/IRMS Mac.app"

