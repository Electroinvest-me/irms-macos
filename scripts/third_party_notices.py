"""Collect installed dependency license texts for the distributable app."""
from importlib import metadata
import hashlib
from pathlib import Path
import re
import sys

out = Path('build/third-party')
out.mkdir(parents=True, exist_ok=True)
lines = ['IRMS Mac third-party notices', '',
         'Dependencies retain their respective licenses. This inventory covers',
         'the build environment, including development tools where present.',
         'SCinterface is not distributed with this application.', '']
for distribution in sorted(metadata.distributions(), key=lambda d: d.metadata['Name'].lower()):
    name = distribution.metadata['Name']
    safe = re.sub(r'[^A-Za-z0-9_.-]', '_', name)
    license_name = distribution.metadata.get('License-Expression') or distribution.metadata.get('License', '')
    license_name = license_name.splitlines()[0][:180] if license_name else 'See bundled license text / package metadata'
    lines.append(f'{name} {distribution.version}: {license_name}')
    for relative in distribution.files or []:
        p = Path(str(relative))
        if not re.match(r'(?i)^(licen[cs]e|copying|notice|copyright)', p.name):
            continue
        source = Path(distribution.locate_file(relative))
        if not source.is_file() or source.stat().st_size > 2_000_000:
            continue
        content = source.read_bytes()
        target = out / safe / (hashlib.sha256(content).hexdigest()[:12] + '-' + p.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

python_candidates = [Path(sys.base_prefix) / 'LICENSE',
                     Path(sys.base_prefix) / 'lib/python3.13/LICENSE.txt',
                     Path(sys.base_prefix) / 'share/doc/python3.13/LICENSE']
for source in python_candidates:
    if source.is_file():
        (out / 'PYTHON-LICENSE.txt').write_bytes(source.read_bytes())
        break
else:
    raise SystemExit('Python license not found in runtime; supply it before packaging')
lines.extend(['', 'Python runtime: Python Software Foundation license; see PYTHON-LICENSE.txt.',
              'Project source: MIT; see the application LICENSE file.'])
(out / 'THIRD_PARTY_NOTICES.txt').write_text('\n'.join(lines) + '\n')
print('Collected dependency notices and full available license texts.')
