"""Bounded POST OCSP transport; native SecTrust performs final validation."""

from __future__ import annotations

import base64
import secrets
from concurrent.futures import ThreadPoolExecutor
import urllib.error
import urllib.request

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.x509 import ocsp

from .keychain import SigningError

ROOT_SHA256 = "aab1e660641aa7a0e1fba0c5c89338ea2b47f4f09a78e8de04235992be9d7dd3"
SUB_SHA256 = "1da81ed2ece25572479f1d2a3decacbb8e84d61f6a3dbff87212f53521359f04"
MNE_ROOT_SHA256 = "57406cea0c55c1c254ec7c21ca43fc6ea1c5079547f2c35d4afe1e9c9890a518"
MNE_SUB_SHA256 = "2ef4fdac551b666b1ce9e1d8b958ea730564c6a8c51fe5b04bcc2021d970723c"
URLS = {
    SUB_SHA256: "http://ocsp.ca.coreit.me/CoreitSubCA",
    ROOT_SHA256: "http://ocsp.ca.coreit.me/CoreitRootCA",
    MNE_SUB_SHA256: "http://ocsp.elk.gov.me/MNEeIDCA1OCSP",
    MNE_ROOT_SHA256: "http://ocsp.elk.gov.me/MNEeIDRootCAOCSP",
}
MAX_RESPONSE = 512 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def revocation_responses(identity) -> list[str]:
    """Fetch signed status responses without sending document/key information.

    Apple rejects missing or invalid stapled responses in its positive-response
    trust evaluation. This transport does not itself declare a cert trusted.
    Only the published, pinned CoreIT and MUP issuers are contacted.
    """
    chain = identity.chain
    if len(chain) < 2:
        return []  # Other issuers continue through the native OS trust client.
    issuer_hash = chain[1].fingerprint(hashes.SHA256()).hex()
    if issuer_hash == SUB_SHA256:
        authority, root_hash, needs_nonce = "CoreIT", ROOT_SHA256, False
    elif issuer_hash == MNE_SUB_SHA256:
        authority, root_hash, needs_nonce = "MUP", MNE_ROOT_SHA256, True
    else:
        return []
    if len(chain) != 3 or chain[-1].fingerprint(hashes.SHA256()).hex() != root_hash:
        raise SigningError(f"Nedostaje zvanični {authority} lanac sertifikata.")
    try:
        chain[0].verify_directly_issued_by(chain[1])
        chain[1].verify_directly_issued_by(chain[2])
    except Exception:
        raise SigningError(f"{authority} lanac sertifikata nije ispravan.") from None

    def fetch(pair):
        certificate, issuer = pair
        url = URLS[issuer.fingerprint(hashes.SHA256()).hex()]
        # RFC 6960 issuer-name/key hashes use SHA-1 solely as identifiers.
        builder = ocsp.OCSPRequestBuilder().add_certificate(certificate, issuer, hashes.SHA1())
        nonce = secrets.token_bytes(16) if needs_nonce else None
        if nonce is not None:
            # MUP's responders reject requests without a nonce. Require the
            # response to echo this fresh per-request value before native checks.
            builder = builder.add_extension(x509.OCSPNonce(nonce), critical=False)
        query = builder.build().public_bytes(serialization.Encoding.DER)
        request = urllib.request.Request(url, data=query, method="POST", headers={
            "Content-Type": "application/ocsp-request", "Accept": "application/ocsp-response",
            "User-Agent": "IRMS-Mac/0.1",
        })
        try:
            opener = urllib.request.build_opener(NoRedirect())
            with opener.open(request, timeout=12) as response:
                data = response.read(MAX_RESPONSE + 1)
            if len(data) > MAX_RESPONSE:
                raise ValueError
            parsed = ocsp.load_der_ocsp_response(data)
            if parsed.response_status != ocsp.OCSPResponseStatus.SUCCESSFUL:
                raise ValueError
            if nonce is not None:
                returned = parsed.extensions.get_extension_for_class(x509.OCSPNonce).value.nonce
                if returned != nonce:
                    raise ValueError
            # Authenticity/freshness/GOOD status are checked by SecTrust using
            # pinned roots and RequirePositiveResponse, before any key use.
            return base64.b64encode(data).decode()
        except (OSError, ValueError, x509.ExtensionNotFound, urllib.error.URLError):
            raise SigningError(f"{authority} OCSP provjera nije dostupna. Pokušajte ponovo kasnije.") from None

    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(fetch, zip(chain[:-1], chain[1:])))
