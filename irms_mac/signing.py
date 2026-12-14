"""PAdES PDF and IRMS's enveloped XAdES XML representation."""

from __future__ import annotations

import base64
import hashlib
import io
import uuid
from datetime import datetime, timezone

from asn1crypto import x509 as asn1_x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa, utils
from lxml import etree
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign import fields, signers
from pyhanko.stamp import TextStampStyle
from pyhanko_certvalidator.registry import SimpleCertificateStore

from .keychain import Identity, SigningError

DS = "http://www.w3.org/2000/09/xmldsig#"
XA = "http://uri.etsi.org/01903/v1.3.2#"
EXCLUSIVE = "http://www.w3.org/2001/10/xml-exc-c14n#"
XPATH = "http://www.w3.org/TR/1999/REC-xpath-19991116"
SHA256 = "http://www.w3.org/2001/04/xmlenc#sha256"


class KeychainPdfSigner(signers.Signer):
    def __init__(self, backend, identity: Identity, document: bytes):
        store = SimpleCertificateStore()
        for cert in identity.chain[1:]:
            store.register(asn1_x509.Certificate.load(cert.public_bytes(serialization.Encoding.DER)))
        super().__init__(
            signing_cert=asn1_x509.Certificate.load(identity.certificate.public_bytes(serialization.Encoding.DER)),
            cert_registry=store, embed_roots=False,
        )
        self.backend, self.identity, self.document = backend, identity, document

    async def async_sign_raw(self, data: bytes, digest_algorithm: str, dry_run=False) -> bytes:
        if dry_run:
            public = self.identity.certificate.public_key()
            size = (public.key_size + 7) // 8
            return bytes(size if isinstance(public, rsa.RSAPublicKey) else 2 * size + 10)
        return self.backend.sign(self.identity, data, digest_algorithm, self.document, "PDF")


def sign_pdf(document: bytes, identity: Identity, backend, request: dict) -> bytes:
    if not document.startswith(b"%PDF-"):
        raise SigningError("Datoteka nije PDF.")
    if request.get("IncludeTimestamp"):
        raise SigningError("Ovaj prototip još ne podržava vremenski žig.")
    try:
        writer = IncrementalPdfFileWriter(io.BytesIO(document))
        if writer.security_handler is not None:
            raise SigningError("Zaštićeni PDF prvo otključajte u Adobe-u.")
        field_name = f"IRMS_{uuid.uuid4().hex}"
        box = None
        if request.get("IsPdfSignatureVisual", False):
            # Keep the visual mark inside the first page, even on a small page.
            page_ref, _ = writer.find_page_for_modification(0)
            page = page_ref.get_object()
            media = page.get("/CropBox", page.get("/MediaBox", [0, 0, 595, 842]))
            if hasattr(media, "get_object"):
                media = media.get_object()
            left, bottom, right, top = map(float, media)
            width, height = min(180, right-left-10), min(45, top-bottom-10)
            x = max(left+5, min(float(request.get("XCoordinate", 390)), right-width-5))
            y = max(bottom+5, min(float(request.get("YCoordinate", 5)), top-height-5))
            box = (x, y, x+width, y+height)
        spec = fields.SigFieldSpec(sig_field_name=field_name, on_page=0, box=box)
        meta = signers.PdfSignatureMetadata(
            field_name=field_name, md_algorithm="sha256", name=identity.name,
            reason=str(request.get("Reason") or "Dokument")[:160],
            subfilter=fields.SigSeedSubFilter.PADES,
        )
        pdf_signer = signers.PdfSigner(
            meta, signer=KeychainPdfSigner(backend, identity, document),
            new_field_spec=spec,
            stamp_style=TextStampStyle(stamp_text="Digitalno potpisano\n%(ts)s"),
        )
        output = io.BytesIO()
        pdf_signer.sign_pdf(writer, output=output)
        return output.getvalue()
    except SigningError:
        raise
    except Exception:
        raise SigningError("PDF nije moguće potpisati. Provjerite dokument i sertifikat.") from None


def _node(parent, namespace: str, name: str, text: str | None = None, **attributes):
    element = etree.SubElement(parent, f"{{{namespace}}}{name}", **attributes)
    if text is not None:
        element.text = text
    return element


def _c14n(element, exclusive=True) -> bytes:
    return etree.tostring(element, method="c14n", exclusive=exclusive, with_comments=False)


def _digest(data: bytes) -> str:
    return base64.b64encode(hashlib.sha256(data).digest()).decode()


def sign_xml(document: bytes, identity: Identity, backend, request: dict) -> bytes:
    if request.get("IncludeTimestamp"):
        raise SigningError("Ovaj prototip još ne podržava vremenski žig.")
    # Do not let XML resolve local files, network entities, XInclude or DTDs.
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False,
                             remove_blank_text=False, huge_tree=False)
    try:
        text = document.decode("utf-8").replace("\r\n", "\n").replace("\r", "")
        root = etree.fromstring(text.encode(), parser)
    except (ValueError, etree.XMLSyntaxError, UnicodeError):
        raise SigningError("Neispravan UTF-8 XML dokument.") from None
    if root.getroottree().docinfo.doctype or any(isinstance(n, etree._Entity) for n in root.iter()):
        raise SigningError("XML sa DTD-om ili entitetima nije podržan.")
    if root.getprevious() is not None or root.getnext() is not None:
        raise SigningError("XML s instrukcijama ili komentarima izvan korijenskog elementa nije podržan.")
    if root.tag in {"Signatures", f"{{{DS}}}Signature"}:
        raise SigningError("Očekivan je izvorni XML dokument, bez postojećeg potpisa.")
    if root.xpath(".//ds:Signature | .//*[local-name()='Signatures']", namespaces={"ds": DS}):
        raise SigningError("XML već sadrži potpis. Višestruki XML potpisi još nisu podržani.")
    # The Windows API hashes the original root using inclusive C14N 1.0 and
    # appends an UNQUALIFIED Signatures wrapper excluded by the XPath below.
    document_digest = _digest(_c14n(root, exclusive=False))
    wrapper = etree.SubElement(root, "Signatures", nsmap={None: ""})
    ident = uuid.uuid4().hex
    signature = _node(wrapper, DS, "Signature", Id=f"Signature{ident}")
    # Match the namespace bindings of Windows while keeping canonicalization
    # independent of the document's default namespace.
    # Recreate with explicit ds prefix, which is included in canonical bytes.
    wrapper.remove(signature)
    signature = etree.SubElement(wrapper, f"{{{DS}}}Signature", nsmap={"ds": DS}, Id=f"Signature{ident}")
    info = _node(signature, DS, "SignedInfo")
    _node(info, DS, "CanonicalizationMethod", Algorithm=EXCLUSIVE)
    method = ("http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"
              if identity.algorithm == "rsa" else "http://www.w3.org/2001/04/xmldsig-more#ecdsa-sha256")
    _node(info, DS, "SignatureMethod", Algorithm=method)

    def reference(uri: str, *, kind: str | None = None, content=False):
        ref = _node(info, DS, "Reference", URI=uri)
        if kind:
            ref.set("Type", kind)
        transforms = _node(ref, DS, "Transforms")
        if content:
            _node(transforms, DS, "Transform", Algorithm=f"{DS}enveloped-signature")
            transform = _node(transforms, DS, "Transform", Algorithm=XPATH)
            _node(transform, DS, "XPath", "not(ancestor-or-self::Signatures)")
        else:
            _node(transforms, DS, "Transform", Algorithm=EXCLUSIVE)
        _node(ref, DS, "DigestMethod", Algorithm=SHA256)
        return _node(ref, DS, "DigestValue")

    # Reference order is not semantically significant, but follow Windows.
    key_digest = reference(f"#KeyInfo{ident}")
    properties_digest = reference(f"#SignedProperties{ident}", kind="http://uri.etsi.org/01903#SignedProperties")
    content_digest = reference("", content=True)
    content_digest.text = document_digest
    value = _node(signature, DS, "SignatureValue", Id=f"SignatureValue{ident}")
    key_info = _node(signature, DS, "KeyInfo", Id=f"KeyInfo{ident}")
    x509_data = _node(key_info, DS, "X509Data")
    for cert in identity.chain:
        _node(x509_data, DS, "X509Certificate",
              base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode())
    obj = _node(signature, DS, "Object")
    properties = etree.SubElement(obj, f"{{{XA}}}QualifyingProperties", nsmap={None: XA},
                                  Target=f"#Signature{ident}")
    signed_properties = _node(properties, XA, "SignedProperties", Id=f"SignedProperties{ident}")
    signature_properties = _node(signed_properties, XA, "SignedSignatureProperties")
    _node(signature_properties, XA, "SigningTime",
          datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"))
    signing_cert = _node(signature_properties, XA, "SigningCertificateV2")
    cert_digest = _node(_node(signing_cert, XA, "Cert"), XA, "CertDigest")
    _node(cert_digest, DS, "DigestMethod", Algorithm=SHA256)
    _node(cert_digest, DS, "DigestValue", _digest(identity.certificate.public_bytes(serialization.Encoding.DER)))
    key_digest.text = _digest(_c14n(key_info))
    properties_digest.text = _digest(_c14n(signed_properties))
    raw = backend.sign(identity, _c14n(info), "sha256", document, "XML")
    if identity.algorithm == "ecdsa":
        r, s = utils.decode_dss_signature(raw)
        width = (identity.certificate.public_key().key_size + 7) // 8
        raw = r.to_bytes(width, "big") + s.to_bytes(width, "big")
    value.text = base64.b64encode(raw).decode()
    return etree.tostring(root, encoding="utf-8", xml_declaration=True, pretty_print=False)
