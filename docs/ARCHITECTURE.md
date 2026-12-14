# Architecture and protocol

IRMS Mac is an independent macOS companion. It implements the local signing
interface used by the public IRMS browser client. It does not include the
official Windows application's executable, assemblies, source or installer.

```mermaid
flowchart LR
  B[IRMS browser page] -->|origin-checked loopback API| A[IRMS Mac]
  A --> R[Native document review]
  R --> K[Security.framework opaque key reference]
  K --> C[Keychain or electronic ID via SCinterface]
  A -->|certificate status only| O[Issuer OCSP service]
  A -->|signed document| B
```

## Components

- `irms_mac/server.py`: bounded HTTP requests, loopback IPv4/IPv6 binding,
  exact Origin and Host checks, CORS/PNA preflight and one-request signing lock.
- `irms_mac/keychain.py`: public identity discovery and in-process native key
  operations via PyObjC. No private-key export operation is used.
- `native/KeychainHelper.swift`: public certificate enumeration, pinned trust
  evaluation, strict revocation checks and native PDF/XML review. It has no
  command that signs arbitrary bytes with a real user key. Its self-test uses
  a new disposable nonpersistent key.
- `irms_mac/ocsp.py`: issuer allowlist, bounded POST requests, current signed
  responses passed to SecTrust. MUP requires a fresh nonce and exact echo.
- `irms_mac/signing.py`: SHA-256 PAdES PDF and the portal's enveloped XML XAdES
  layout, including an unqualified `Signatures` wrapper.
- `irms_mac/app.py`: menu-bar controls, status and local PDF file/sign/save flow.

## Public browser contract

Port: `8984`. Allowed browser origin: `https://irms.tax.gov.me`.
API compatibility version: `1.0.0.10`; independent app version: `0.1.0`.

| Endpoint | Purpose |
|---|---|
| `GET /api/version` | Browser compatibility string |
| `GET /api/certificates` | Public signing-identity choices |
| `POST /api/fieldSign` | PDF input and signed PDF result |
| `POST /api/XmlXadesSign` | XML input and signed XML result |
| `GET /health` | Local status without a browser Origin |

Successful signing results use the double JSON encoding expected by the
portal. Errors return a bounded JSON message. Requests do not get logged.
Inputs are limited to 10 MB documents and a 15 MB JSON body. Timestamping and
multiple XML signatures are rejected rather than silently approximated.

## Validation boundaries

Eligibility checks include time, nonRepudiation/contentCommitment and key
strength. Portal policy acceptance is separate. App-local public anchors do
not modify OS trust. Native `kSecRevocationRequirePositiveResponse` remains
enabled. Missing or invalid status evidence blocks signing. OCSP requests
contain certificate identifiers, not the signed document or key.

PDF tests independently check integrity, full-file coverage and signature
profile. XML tests verify signatures with xmlsec and detect tampering. HTTP
tests cover origin/Host checks, request limits, preflight, response encoding
and cancellation. All test identities are generated temporarily.
