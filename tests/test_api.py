import base64
import http.client
import json
import pytest

from irms_mac.keychain import SigningError
from irms_mac import server


@pytest.fixture
def service(monkeypatch, backend):
    monkeypatch.setattr(server, "PORT", 0)
    app = server.Companion(backend)
    app.start()
    yield app
    app.stop()


def request(service, path, method="GET", body=None, origin=server.ORIGIN, host="localhost:8984", extra=None):
    port = service.servers[0].server_address[1]
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    headers = {"Host": host}
    if origin is not None:
        headers["Origin"] = origin
    if body is not None:
        body = json.dumps(body) if not isinstance(body, bytes) else body
        headers["Content-Type"] = "application/json"
    if extra:
        headers.update(extra)
    connection.request(method, path, body=body, headers=headers)
    response = connection.getresponse()
    value = response.read()
    status, headers = response.status, dict(response.headers)
    connection.close()
    return status, headers, json.loads(value) if value else None


def test_version_and_public_certificate_contract(service):
    status, headers, value = request(service, "/api/version")
    assert status == 200 and value == "1.0.0.10"
    assert headers["Access-Control-Allow-Origin"] == server.ORIGIN
    status, _, certificates = request(service, "/api/certificates?language=s")
    assert status == 200 and len(certificates) == 1
    assert {"Id", "IssuedTo", "Thumbprint"} <= certificates[0].keys()
    assert not {"private_key", "password", "Certificates"}.intersection(certificates[0])


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example", "https://irms.tax.gov.me.evil.example"])
def test_only_exact_official_origin_can_read_certificates(service, origin):
    status, headers, _ = request(service, "/api/certificates", origin=origin)
    assert status == 403
    assert "Access-Control-Allow-Origin" not in headers


def test_dns_rebinding_host_is_denied(service):
    assert request(service, "/api/version", host="evil.example:8984")[0] == 403


def test_browser_private_network_preflight(service):
    status, headers, _ = request(service, "/api/fieldSign", "OPTIONS", extra={
        "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
        "Access-Control-Request-Private-Network": "true"})
    assert status == 204
    assert headers["Access-Control-Allow-Private-Network"] == "true"
    assert headers["Access-Control-Allow-Origin"] == server.ORIGIN


def test_unexpected_preflight_headers_are_denied(service):
    assert request(service, "/api/fieldSign", "OPTIONS", extra={
        "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"})[0] == 403


def test_pdf_response_is_double_encoded(service, pdf):
    payload = {"SigningCertificateThumbprint": service.backend.identity.thumbprint,
               "SigningFileStream": base64.b64encode(pdf).decode(), "IncludeTimestamp": False}
    status, _, response = request(service, "/api/fieldSign", "POST", body=payload)
    assert status == 200
    assert isinstance(response, str)
    signed = base64.b64decode(json.loads(response)["SignedFileStream"])
    assert signed.startswith(pdf)


def test_xml_response_is_double_encoded(service):
    payload = {"SigningCertificateThumbprint": service.backend.identity.thumbprint,
               "XmlContent": "<Request><Amount>10</Amount></Request>", "ReturnDoc": True}
    status, _, response = request(service, "/api/XmlXadesSign", "POST", body=payload)
    assert status == 200 and isinstance(response, str)
    assert "<Signatures" in json.loads(response)["SignedXmlContent"]


def test_rejection_never_returns_a_signature(service, pdf, monkeypatch):
    def reject(*_):
        raise SigningError("Potpisivanje je otkazano.")
    monkeypatch.setattr(service.backend, "sign", reject)
    status, _, response = request(service, "/api/fieldSign", "POST", body={
        "SigningCertificateThumbprint": service.backend.identity.thumbprint,
        "SigningFileStream": base64.b64encode(pdf).decode()})
    assert status == 400 and response == {"Message": "Potpisivanje je otkazano."}


def test_overlapping_signing_request_is_rejected(service):
    service.signing_lock.acquire()
    try:
        assert request(service, "/api/fieldSign", "POST", body={})[0] == 409
    finally:
        service.signing_lock.release()


@pytest.mark.parametrize("payload", [
    {}, {"SigningCertificateThumbprint": "0"*40, "SigningFileStream": "%%%"},
    {"SigningCertificateThumbprint": "0"*40, "SigningFileStream": "AA=="},
])
def test_invalid_request_never_uses_key(service, payload):
    assert request(service, "/api/fieldSign", "POST", body=payload)[0] == 400
    assert service.backend.calls == []


def test_oversized_content_length_denied_before_read(service):
    status, _, _ = request(service, "/api/fieldSign", "POST", body=b"{}", extra={"Content-Length": str(server.MAX_BODY+1)})
    assert status == 413
    assert service.backend.calls == []
