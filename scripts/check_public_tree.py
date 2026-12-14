"""A deterministic source gate; not a claim of exhaustive secret detection."""
from pathlib import Path
import hashlib
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CA = {
    'CoreitRootCA.cer': 'aab1e660641aa7a0e1fba0c5c89338ea2b47f4f09a78e8de04235992be9d7dd3',
    'CoreitSubCA.cer': '1da81ed2ece25572479f1d2a3decacbb8e84d61f6a3dbff87212f53521359f04',
    'MNEeIDRootCA.cer': '57406cea0c55c1c254ec7c21ca43fc6ea1c5079547f2c35d4afe1e9c9890a518',
    'MNEeIDCA1.cer': '2ef4fdac551b666b1ce9e1d8b958ea730564c6a8c51fe5b04bcc2021d970723c',
}
forbidden = {'.pfx', '.p12', '.key', '.pem', '.pdf', '.har', '.saz', '.pcap', '.log'}
patterns = [re.compile(rb'-----BEGIN (?:RSA |EC |ENCRYPTED )?PRIVATE KEY-----'),
            re.compile(rb'gh[pousr]_[A-Za-z0-9]{30,}'),
            re.compile(rb'/' + rb'Users/[^/\s]+/'),
            re.compile(rb'https://irms\.tax\.gov\.me/[^\s"<>]*case-management/\d+')]
tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
failures = []
for name in filter(None, tracked):
    path = ROOT / name
    if path.is_symlink():
        failures.append((name, 'source symlink'))
        continue
    if path.suffix.lower() in forbidden or name.startswith(('comparison/', 'research/')):
        failures.append((name, 'private/test artifact type'))
        continue
    data = path.read_bytes()
    if path.suffix.lower() == '.cer':
        expected = CA.get(path.name)
        if path.parent != ROOT / 'resources/public-ca' or hashlib.sha256(data).hexdigest() != expected:
            failures.append((name, 'unapproved certificate'))
    elif any(p.search(data) for p in patterns):
        failures.append((name, 'sensitive source pattern'))
if failures:
    for name, reason in failures:
        print(f'FAIL {name}: {reason}')
    raise SystemExit(1)
print(f'Public source gate passed ({len(list(filter(None, tracked)))} tracked files).')
