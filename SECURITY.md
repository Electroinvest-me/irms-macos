# Security and privacy

Report a security issue using GitHub's **Report a vulnerability** feature for
this repository. Do not publish a working exploit or private signing data in
a public issue. General bugs belong in Issues with sanitized details.

Never attach PIN, PUK, CAN, PFX/P12 files, private keys, personal certificates,
identity-card photos, government submissions, signed user PDFs, browser HARs
or cookies. Replace identities and documents with generated examples.

The application requires document review, native key access and positive
revocation evidence. It has no telemetry or request-body logging. SCinterface
and macOS have their own access prompts and caches. The project is a community
preview, not a certified product or a promise of complete security coverage.

The four bundled CA certificates are public trust material with pinned DER
hashes. A CA update requires provenance review, signature verification and an
explicit source change. Do not bypass trust or revocation checks to fix a bug.
