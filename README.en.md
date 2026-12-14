# IRMS Mac — Montenegro digital signatures on macOS

IRMS Mac is a free, open-source macOS menu-bar companion for the Montenegro Tax Administration's **IRMS portal**. It supports PDF PAdES and the portal's XML XAdES signing interface, using macOS Keychain identities and electronic ID smart cards through the official **SCinterface CryptoTokenKit middleware**.

[Download for Apple Silicon](https://github.com/Electroinvest-me/irms-macos/releases/latest) · [Project website](https://irms.electroinvest.me/en/) · [Local-language installation guide](docs/SCINTERFACE.md) · [Crnogorski / srpski](README.md)

Developed and published by **[Electroinvest](https://electroinvest.me/)**, a software company from Montenegro. This is an **independent open-source project**, not an official government or cryptovision application. The initial release is a community preview. A MUP electronic ID workflow was successfully completed on an Apple Silicon Mac; other cards, readers, operating-system versions and portal forms may behave differently.

## Quick start

1. Download the arm64 ZIP from [GitHub Releases](https://github.com/Electroinvest-me/irms-macos/releases/latest), extract it, and move **IRMS Mac.app** to **Applications**. Python is included.
2. Download and install **SCinterface Middleware for macOS** from the [official MUP software page](https://www.gov.me/clanak/preuzmite-software-i-uputstva). Activate the electronic ID first if necessary, following MUP instructions.
3. Connect a compatible PC/SC reader and insert the card. If requested, enter the **CAN printed on the card**, not the signing PIN. The signing identity should have **POTPIS** in its name.
4. Start IRMS Mac. Allow **Local Network Access / Apps on device** for `https://irms.tax.gov.me` when your browser asks.
5. Review and approve each signing request. Enter the card PIN only in the system prompt. To sign an attachment beforehand, choose **IRMS → Potpiši PDF fajl…** and upload the newly saved PDF to IRMS.

The download is **ad-hoc signed, not Apple Developer ID notarized**. See [first-launch instructions](docs/USAGE.md). The package targets macOS 14+ on Apple Silicon; the end-to-end workflow was tested on macOS 27.2. An Intel binary is not provided. Timestamping and multiple XML signatures are not implemented.

## Privacy and trust

Private key bytes stay in the card or macOS Security.framework. The app uses opaque native key references, requires document review, binds only to IPv4/IPv6 loopback, checks the exact IRMS origin and Host, and does not log documents or request bodies. Revocation evidence is required before signing. Pinned public MUP/CoreIT CA material is scoped to the app; system trust settings are unchanged. MUP OCSP replies must echo a fresh request nonce.

The repository contains no personal certificates, PINs, CANs, private keys, identity-card images or real government submissions. Test keys are generated temporarily. The four bundled certificates are public certification-authority certificates, with [documented provenance and fingerprints](resources/public-ca/README.md).

Not every fiscalization PFX certificate is accepted for IRMS signing. The official guidance distinguishes authentication policies from signing policies. The portal remains responsible for accepting certificates and submissions.

## Development

```sh
uv sync --frozen --group dev
sh scripts/build-native.sh
uv run --frozen pytest -q
sh scripts/build.sh
```

Use macOS, Python 3.13 and Xcode Command Line Tools. The output is `dist/IRMS Mac.app`. See [architecture](docs/ARCHITECTURE.md), [contribution guidance](CONTRIBUTING.md), and [security reporting](SECURITY.md).

Source code is [MIT licensed](LICENSE). SCinterface is downloaded separately from MUP and remains subject to its vendor's license. Bundled dependencies retain their respective licenses.
