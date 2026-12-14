import pytest
from irms_mac.keychain import Identity, NativeBackend, SigningError
from irms_mac import ocsp


def test_unknown_issuer_does_not_trigger_arbitrary_aia_requests(backend):
    assert ocsp.revocation_responses(backend.identity) == []


def test_broken_coreit_chain_is_rejected_before_network(backend, monkeypatch):
    from cryptography.hazmat.primitives import hashes
    cert = backend.identity.certificate
    monkeypatch.setattr(ocsp, "SUB_SHA256", cert.fingerprint(hashes.SHA256()).hex())
    identity = Identity(cert, (cert, cert))
    with pytest.raises(SigningError, match="zvanični CoreIT lanac"):
        ocsp.revocation_responses(identity)


def test_ocsp_failure_never_calls_native_signer(backend, monkeypatch):
    calls = []
    native = NativeBackend()
    monkeypatch.setattr(native, "_call", lambda *args: calls.append(args))
    def unavailable(_):
        raise SigningError("OCSP unavailable")
    monkeypatch.setattr(ocsp, "revocation_responses", unavailable)
    with pytest.raises(SigningError, match="OCSP unavailable"):
        native.sign(backend.identity, b"cms attributes", "sha256", b"document", "PDF")
    assert calls == []


def test_native_review_rejection_never_accesses_private_key(backend, monkeypatch):
    native = NativeBackend()
    monkeypatch.setattr(ocsp, "revocation_responses", lambda _: [])
    monkeypatch.setattr(native, "_call", lambda *_: {"approved": False})
    accessed = []
    monkeypatch.setattr(native, "_sign_in_process", lambda *_: accessed.append(True))
    with pytest.raises(SigningError, match="nije odobreno"):
        native.sign(backend.identity, b"attributes", "sha256", b"document", "PDF")
    assert accessed == []


def test_native_check_forwards_revocation_evidence_without_signing(backend, monkeypatch):
    native = NativeBackend()
    calls = []
    monkeypatch.setattr(ocsp, "revocation_responses", lambda _: ["test-response"])
    def checked(command, payload):
        calls.append((command, payload))
        return {"trustedAndNotRevoked": True}
    monkeypatch.setattr(native, "_call", checked)
    assert native.check(backend.identity)
    assert calls == [("check", {"thumbprint": backend.identity.thumbprint, "ocsp": ["test-response"]})]


@pytest.fixture
def mne_transport(monkeypatch):
    """Generated chain and signed OCSP replies; no real card/network access."""
    import io
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    from cryptography.x509 import ocsp as protocol

    now = datetime.now(timezone.utc)
    keys = [ec.generate_private_key(ec.SECP256R1()) for _ in range(3)]
    names = [x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
             for name in ["Test leaf", "Test intermediate", "Test root"]]
    certificates = []
    for index in range(3):
        issuer = min(index + 1, 2)
        certificates.append(x509.CertificateBuilder().subject_name(names[index])
            .issuer_name(names[issuer]).public_key(keys[index].public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30))
            .add_extension(x509.BasicConstraints(ca=index > 0, path_length=None), critical=True)
            .sign(keys[issuer], hashes.SHA256()))
    leaf, intermediate, root = certificates
    sub_hash = intermediate.fingerprint(hashes.SHA256()).hex()
    root_hash = root.fingerprint(hashes.SHA256()).hex()
    monkeypatch.setattr(ocsp, "MNE_SUB_SHA256", sub_hash)
    monkeypatch.setattr(ocsp, "MNE_ROOT_SHA256", root_hash)
    monkeypatch.setattr(ocsp, "URLS", {
        sub_hash: "http://ocsp.test/leaf", root_hash: "http://ocsp.test/intermediate",
    })

    class Transport:
        mode = "match"

        def __init__(self):
            self.nonces = []

        def open(self, request, timeout):
            assert request.get_method() == "POST"
            assert request.full_url in ocsp.URLS.values()
            query = protocol.load_der_ocsp_request(request.data)
            nonce = query.extensions.get_extension_for_class(x509.OCSPNonce).value.nonce
            assert len(nonce) == 16
            self.nonces.append(nonce)
            index = 0 if query.serial_number == leaf.serial_number else 1
            assert query.serial_number == certificates[index].serial_number
            issuer = index + 1
            builder = (protocol.OCSPResponseBuilder().add_response(
                certificates[index], certificates[issuer], query.hash_algorithm,
                protocol.OCSPCertStatus.GOOD, now - timedelta(minutes=1),
                now + timedelta(minutes=5), None, None)
                .responder_id(protocol.OCSPResponderEncoding.HASH, certificates[issuer]))
            if self.mode != "missing":
                echoed = nonce if self.mode == "match" else bytes(16)
                builder = builder.add_extension(x509.OCSPNonce(echoed), critical=False)
            data = builder.sign(keys[issuer], hashes.SHA256()).public_bytes(serialization.Encoding.DER)
            return io.BytesIO(data)

    transport = Transport()
    monkeypatch.setattr(ocsp.urllib.request, "build_opener", lambda *_: transport)
    return Identity(leaf, tuple(certificates)), transport


def test_mne_ocsp_uses_fresh_nonce_for_each_chain_certificate(mne_transport):
    identity, transport = mne_transport
    responses = ocsp.revocation_responses(identity)
    assert len(responses) == 2
    assert len(set(transport.nonces)) == 2


@pytest.mark.parametrize("mode", ["wrong", "missing"])
def test_mne_ocsp_rejects_unbound_nonce_response(mne_transport, mode):
    identity, transport = mne_transport
    transport.mode = mode
    with pytest.raises(SigningError, match="MUP OCSP"):
        ocsp.revocation_responses(identity)


def test_mne_ocsp_requires_pinned_root_before_network(mne_transport):
    identity, transport = mne_transport
    incomplete = Identity(identity.certificate, identity.chain[:2])
    with pytest.raises(SigningError, match="zvanični MUP lanac"):
        ocsp.revocation_responses(incomplete)
    assert transport.nonces == []
