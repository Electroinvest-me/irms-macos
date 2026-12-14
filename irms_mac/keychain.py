"""Public certificate discovery and opaque native signing, without key export."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import ExtensionOID, NameOID

class SigningError(Exception):
    """A safe, user-facing error, containing no document contents or key data."""


@dataclass(frozen=True)
class Identity:
    certificate: x509.Certificate
    chain: tuple[x509.Certificate, ...]

    @property
    def thumbprint(self) -> str:
        # SHA-1 is the legacy certificate IDENTIFIER in the IRMS API; signatures
        # and content digests use SHA-256 or stronger.
        return self.certificate.fingerprint(hashes.SHA1()).hex().upper()

    @property
    def name(self) -> str:
        names = self.certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
        return names[0].value if names else "Sertifikat"

    @property
    def algorithm(self) -> str:
        public = self.certificate.public_key()
        if isinstance(public, rsa.RSAPublicKey) and public.key_size >= 2048:
            return "rsa"
        if isinstance(public, ec.EllipticCurvePublicKey) and public.key_size >= 256:
            return "ecdsa"
        raise SigningError("Tip ili jačina ključa nije podržana.")

    def eligible(self) -> bool:
        now = datetime.now(timezone.utc)
        if not self.certificate.not_valid_before_utc <= now <= self.certificate.not_valid_after_utc:
            return False
        try:
            usage = self.certificate.extensions.get_extension_for_oid(ExtensionOID.KEY_USAGE).value
            if not usage.content_commitment:
                return False
            constraints = self.certificate.extensions.get_extension_for_oid(ExtensionOID.BASIC_CONSTRAINTS).value
            if constraints.ca:
                return False
            self.algorithm
        except (x509.ExtensionNotFound, SigningError):
            return False
        return True

    def api_value(self) -> dict:
        return {"Id": self.thumbprint, "IssuedTo": self.name, "Thumbprint": self.thumbprint,
                "ValidFrom": self.certificate.not_valid_before_utc.isoformat(),
                "ValidTo": self.certificate.not_valid_after_utc.isoformat()}


def helper_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "IRMSKeychain"
    return Path(__file__).resolve().parents[1] / "build/native/IRMSKeychain"


class NativeBackend:
    def __init__(self, helper: Path | None = None, source="https://irms.tax.gov.me"):
        self.helper = helper or helper_path()
        if source not in {"https://irms.tax.gov.me", "local-file"}:
            raise ValueError("Unrecognised signing source")
        self.source = source

    def _call(self, command: str, payload: dict | None = None) -> object:
        try:
            result = subprocess.run(
                [str(self.helper), command],
                input=json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None,
                capture_output=True, timeout=600 if command == "review" else 30,
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
            )
            response = json.loads(result.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            raise SigningError("Veza s macOS Keychain-om nije uspjela.") from None
        if result.returncode or isinstance(response, dict) and "error" in response:
            raise SigningError(response.get("error", "Potpisivanje nije uspjelo."))
        return response

    def identities(self) -> list[Identity]:
        entries = self._call("list")
        found = []
        for entry in entries:
            try:
                chain = tuple(x509.load_der_x509_certificate(base64.b64decode(c, validate=True))
                              for c in entry["Certificates"])
                identity = Identity(chain[0], chain)
                if identity.eligible():
                    found.append(identity)
            except (ValueError, KeyError, IndexError):
                continue
        return found

    def sign(self, identity: Identity, data: bytes, digest: str, document: bytes, kind: str) -> bytes:
        if digest not in {"sha256", "sha384", "sha512"}:
            raise SigningError("Algoritam sažetka nije podržan.")
        if not identity.eligible():
            raise SigningError("Sertifikat nije važeći ili nema odgovarajuću namjenu.")
        from .ocsp import revocation_responses
        response = self._call("review", {
            "thumbprint": identity.thumbprint,
            "algorithm": f"{identity.algorithm}-{digest}",
            "document": base64.b64encode(document).decode(), "kind": kind,
            "origin": self.source,
            "ocsp": revocation_responses(identity),
        })
        if response.get("approved") is not True:
            raise SigningError("Potpisivanje nije odobreno.")
        return self._sign_in_process(identity, data, digest)

    @staticmethod
    def _sec_sign(key, algorithm: str, data: bytes) -> bytes:
        import Security
        algorithms = {
            "rsa-sha256": Security.kSecKeyAlgorithmRSASignatureMessagePKCS1v15SHA256,
            "rsa-sha384": Security.kSecKeyAlgorithmRSASignatureMessagePKCS1v15SHA384,
            "rsa-sha512": Security.kSecKeyAlgorithmRSASignatureMessagePKCS1v15SHA512,
            "ecdsa-sha256": Security.kSecKeyAlgorithmECDSASignatureMessageX962SHA256,
            "ecdsa-sha384": Security.kSecKeyAlgorithmECDSASignatureMessageX962SHA384,
            "ecdsa-sha512": Security.kSecKeyAlgorithmECDSASignatureMessageX962SHA512,
        }
        native_algorithm = algorithms[algorithm]
        if not Security.SecKeyIsAlgorithmSupported(key, Security.kSecKeyOperationTypeSign, native_algorithm):
            raise SigningError("Ključ ne podržava izabrani algoritam.")
        signature, error = Security.SecKeyCreateSignature(key, native_algorithm, data, None)
        if signature is None:
            raise SigningError("Keychain nije odobrio potpisivanje.")
        return bytes(signature)

    def _sign_in_process(self, identity: Identity, data: bytes, digest: str) -> bytes:
        # Use opaque OS key references in THIS app, not a privileged helper
        # accepting arbitrary signing bytes from other local processes. Another
        # executable needs its own Keychain authorization. No key bytes leave
        # Security.framework, and no export API is called.
        import Security
        import hashlib
        query = {Security.kSecClass: Security.kSecClassIdentity,
                 Security.kSecMatchLimit: Security.kSecMatchLimitAll,
                 Security.kSecReturnRef: True}
        status, identities = Security.SecItemCopyMatching(query, None)
        if status != Security.errSecSuccess:
            raise SigningError("Keychain nije dostupan za potpisivanje.")
        for candidate in identities:
            status, certificate = Security.SecIdentityCopyCertificate(candidate, None)
            if status != Security.errSecSuccess:
                continue
            der = bytes(Security.SecCertificateCopyData(certificate))
            if hashlib.sha1(der).hexdigest().upper() != identity.thumbprint:
                continue
            status, key = Security.SecIdentityCopyPrivateKey(candidate, None)
            if status != Security.errSecSuccess or key is None:
                raise SigningError("Privatni ključ nije dostupan.")
            return self._sec_sign(key, f"{identity.algorithm}-{digest}", data)
        raise SigningError("Izabrani sertifikat više nije dostupan.")

    def check(self, identity: Identity) -> bool:
        from .ocsp import revocation_responses
        response = self._call("check", {"thumbprint": identity.thumbprint, "ocsp": revocation_responses(identity)})
        return response.get("trustedAndNotRevoked") is True

