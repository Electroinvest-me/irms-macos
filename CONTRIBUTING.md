# Contributing

Use a small issue or pull request describing the concrete behavior, expected
result, macOS/browser versions and validation. Keep user identities out of
examples. Tests must generate disposable keys and synthetic documents.

```sh
uv sync --frozen --group dev
sh scripts/build-native.sh
uv run --frozen pytest -q
python3 scripts/check_public_tree.py
```

Do not add Windows vendor binaries, SCinterface installers, real certificates,
PINs, CANs, signed submissions or network captures. The official middleware is
downloaded separately from MUP. Explain any change to trust evaluation,
revocation, document review, origin checks or supported signature formats.

Public releases are built from a clean source directory without a developer's
home path. Run the source and binary privacy review before uploading assets.
Keep application version and portal API compatibility version separate.
