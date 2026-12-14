from datetime import datetime, timedelta, timezone
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.x509.oid import NameOID, ObjectIdentifier
from irms_mac.keychain import Identity


class DisposableBackend:
    """Only generated test keys; never reads the user's Keychain."""
    def __init__(self, key, certificate):
        self.key = key
        self.identity = Identity(certificate, (certificate,))
        self.calls = []

    def identities(self):
        return [self.identity]

    def sign(self, identity, data, digest, document, kind):
        self.calls.append((kind, document))
        algorithm = {"sha256": hashes.SHA256, "sha384": hashes.SHA384, "sha512": hashes.SHA512}[digest]()
        if isinstance(self.key, rsa.RSAPrivateKey):
            return self.key.sign(data, padding.PKCS1v15(), algorithm)
        return self.key.sign(data, ec.ECDSA(algorithm))


def make_backend(elliptic=False, expired=False, commitment=True, policy=True):
    key = ec.generate_private_key(ec.SECP256R1()) if elliptic else rsa.generate_private_key(65537, 2048)
    now = datetime.now(timezone.utc)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "IRMS disposable TEST certificate")])
    builder = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now-timedelta(days=2))
        .not_valid_after(now+timedelta(days=-1 if expired else 2))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=commitment,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=False, crl_sign=False, encipher_only=None, decipher_only=None), critical=True))
    if policy:
        builder = builder.add_extension(x509.CertificatePolicies([
            x509.PolicyInformation(ObjectIdentifier("1.3.6.1.4.1.53673.1.1.1.1.1"), None)
        ]), critical=False)
    return DisposableBackend(key, builder.sign(key, hashes.SHA256()))


@pytest.fixture
def backend():
    return make_backend()


@pytest.fixture
def pdf():
    # A small real PDF generated without using the production signing code.
    from pyhanko.pdf_utils.writer import PdfFileWriter
    from pyhanko.pdf_utils import generic
    import io
    writer = PdfFileWriter()
    stream = generic.StreamObject(stream_data=b"BT /F1 12 Tf 20 100 Td (Disposable IRMS test) Tj ET")
    font = generic.DictionaryObject({generic.pdf_name("/Type"): generic.pdf_name("/Font"),
        generic.pdf_name("/Subtype"): generic.pdf_name("/Type1"),
        generic.pdf_name("/BaseFont"): generic.pdf_name("/Helvetica")})
    resources = generic.DictionaryObject({generic.pdf_name("/Font"): generic.DictionaryObject({
        generic.pdf_name("/F1"): writer.add_object(font)})})
    from pyhanko.pdf_utils.writer import PageObject
    page = PageObject(contents=writer.add_object(stream), media_box=(0, 0, 595, 842), resources=resources)
    writer.insert_page(page)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()
