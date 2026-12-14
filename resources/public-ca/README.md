# Public CA material

These are certification-authority certificates, not personal signing
certificates. No user identities, PINs, CANs or private keys are included.
The app pins the SHA-256 digest of each DER certificate and scopes trust to
its own evaluation. Installing the app does not modify global Keychain trust.

| File | SHA-256 of DER |
|---|---|
| `CoreitRootCA.cer` | `aab1e660641aa7a0e1fba0c5c89338ea2b47f4f09a78e8de04235992be9d7dd3` |
| `CoreitSubCA.cer` | `1da81ed2ece25572479f1d2a3decacbb8e84d61f6a3dbff87212f53521359f04` |
| `MNEeIDRootCA.cer` | `57406cea0c55c1c254ec7c21ca43fc6ea1c5079547f2c35d4afe1e9c9890a518` |
| `MNEeIDCA1.cer` | `2ef4fdac551b666b1ce9e1d8b958ea730564c6a8c51fe5b04bcc2021d970723c` |

CoreIT sources, linked by its [support page](https://ca.coreit.me/podrska/):
[root](https://ca.coreit.me/CoreitRootCA.cer),
[intermediate](https://ca.coreit.me/CoreitSubCA.cer).

MUP source, linked by its [official software page](https://www.gov.me/clanak/preuzmite-software-i-uputstva):
[MNE eID public CA archive](https://wapi.gov.me/download/602de4c5-ad09-4b42-9226-fc121396de27?version=1.0).
The archive's PEM certificates were normalized to DER here. Root
self-signatures and intermediate-to-root signatures were verified. Trust
provenance is the official HTTPS publication, not self-signature alone.

OCSP endpoints are restricted to the pinned issuers. CoreIT uses POST;
MUP POST additionally requires a fresh nonce. Response signatures, freshness,
certificate matching and non-revoked status are checked by native SecTrust.
Expired or unavailable evidence must not be treated as successful validation.
