import base64
import io
import json
import subprocess
from pathlib import Path

import pytest
import xmlsec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from lxml import etree
from pyhanko.pdf_utils.reader import PdfFileReader
from pyhanko.sign.validation import validate_pdf_signature
from pyhanko_certvalidator import ValidationContext

from conftest import make_backend
from irms_mac.keychain import SigningError
from irms_mac.signing import DS, sign_pdf, sign_xml


@pytest.mark.parametrize("visual", [False, True])
@pytest.mark.parametrize("elliptic", [False, True])
def test_pades_covers_complete_document_and_verifies(pdf, visual, elliptic):
    backend = make_backend(elliptic=elliptic)
    signed = sign_pdf(pdf, backend.identity, backend, {"IsPdfSignatureVisual": visual})
    reader = PdfFileReader(io.BytesIO(signed))
    signature = reader.embedded_signatures[0]
    cert = signature.signer_cert
    context = ValidationContext(trust_roots=[cert], allow_fetching=False, revocation_mode="soft-fail")
    status = validate_pdf_signature(signature, signer_validation_context=context)
    assert status.intact and status.valid
    assert status.coverage.name == "ENTIRE_FILE"
    assert signature.sig_object["/SubFilter"] == "/ETSI.CAdES.detached"
    assert backend.calls == [("PDF", pdf)]
    attrs = signature.signer_info["signed_attrs"]
    assert any(a["type"].native == "signing_certificate_v2" for a in attrs)


@pytest.mark.parametrize("xml", [
    b'<Request><Amount>10.50</Amount></Request>',
    b'<Request xmlns="urn:irms:test">\n <Amount>10.50</Amount>\n</Request>',
    b'<?xml version="1.0"?><a:Request xmlns:a="urn:irms:test"><a:X x="1">A&amp;B</a:X><!--comment--></a:Request>',
    '<Request>\r\n <Ime>ČćŠšŽž</Ime>\r\n</Request>'.encode(),
])
@pytest.mark.parametrize("elliptic", [False, True])
def test_xades_verified_by_independent_xmlsec_engine(xml, elliptic):
    backend = make_backend(elliptic=elliptic)
    signed = sign_xml(xml, backend.identity, backend, {})
    root = etree.fromstring(signed)
    wrapper = root[-1]
    assert etree.QName(wrapper).localname == "Signatures"
    assert not etree.QName(wrapper).namespace
    signature = root.find(f".//{{{DS}}}Signature")
    xmlsec.tree.add_ids(root, ["Id"])
    context = xmlsec.SignatureContext()
    context.key = xmlsec.Key.from_memory(
        backend.identity.certificate.public_bytes(serialization.Encoding.PEM), xmlsec.KeyFormat.CERT_PEM, None)
    context.verify(signature)
    assert backend.calls == [("XML", xml)]
    # Modifying the business data must invalidate the signature.
    root[0].text = "TAMPERED"
    context = xmlsec.SignatureContext()
    context.key = xmlsec.Key.from_memory(
        backend.identity.certificate.public_bytes(serialization.Encoding.PEM), xmlsec.KeyFormat.CERT_PEM, None)
    with pytest.raises(xmlsec.VerificationError):
        context.verify(signature)


def test_rejects_xml_external_entities_before_key_access(backend):
    xml = b'<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>'
    with pytest.raises(SigningError):
        sign_xml(xml, backend.identity, backend, {})
    assert not backend.calls


def test_rejects_preexisting_xml_signature(backend):
    with pytest.raises(SigningError):
        sign_xml(b'<r><Signatures/></r>', backend.identity, backend, {})
    assert not backend.calls


@pytest.mark.parametrize("xml", [
    b'<?before keep?><Request/>', b'<Request/><?after keep?>',
    b'<!--before--><Request/>', b'<Signatures/>',
])
def test_rejects_unsupported_xml_without_losing_content(backend, xml):
    with pytest.raises(SigningError):
        sign_xml(xml, backend.identity, backend, {})
    assert not backend.calls


def test_rejects_invalid_pdf_without_key_access(backend):
    with pytest.raises(SigningError):
        sign_pdf(b"not a pdf", backend.identity, backend, {})
    assert not backend.calls


@pytest.mark.parametrize("kwargs", [{"expired": True}, {"commitment": False}])
def test_ineligible_certificates(kwargs):
    assert not make_backend(**kwargs).identity.eligible()


def test_native_security_framework_signing_uses_disposable_key():
    helper = Path(__file__).parents[1] / "build/native/IRMSKeychain"
    result = subprocess.run([str(helper), "self-test"], check=True, capture_output=True)
    data = json.loads(result.stdout)
    key = serialization.load_der_public_key(base64.b64decode(data["public_key"]))
    key.verify(base64.b64decode(data["signature"]), base64.b64decode(data["message"]),
               padding.PKCS1v15(), hashes.SHA256())


@pytest.mark.parametrize("elliptic", [False, True])
def test_main_app_security_bridge_with_disposable_key(elliptic):
    import Security
    from cryptography.hazmat.primitives.asymmetric import ec
    from irms_mac.keychain import NativeBackend
    attributes = {
        Security.kSecAttrKeyType: Security.kSecAttrKeyTypeECSECPrimeRandom if elliptic else Security.kSecAttrKeyTypeRSA,
        Security.kSecAttrKeySizeInBits: 256 if elliptic else 2048,
        Security.kSecAttrIsPermanent: False,
    }
    key, error = Security.SecKeyCreateRandomKey(attributes, None)
    assert key is not None
    public = Security.SecKeyCopyPublicKey(key)
    encoded, error = Security.SecKeyCopyExternalRepresentation(public, None)
    if elliptic:
        verifier = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), bytes(encoded))
    else:
        verifier = serialization.load_der_public_key(bytes(encoded))
    message = b"IRMS disposable in-process Security.framework test"
    signature = NativeBackend._sec_sign(key, "ecdsa-sha256" if elliptic else "rsa-sha256", message)
    if elliptic:
        verifier.verify(signature, message, ec.ECDSA(hashes.SHA256()))
    else:
        verifier.verify(signature, message, padding.PKCS1v15(), hashes.SHA256())


def test_helper_has_no_real_private_key_signing_command():
    helper = Path(__file__).parents[1] / "build/native/IRMSKeychain"
    result = subprocess.run([str(helper), "sign"], input=b"{}", capture_output=True)
    assert result.returncode != 0
    assert "error" in json.loads(result.stdout)
