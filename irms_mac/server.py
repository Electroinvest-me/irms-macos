"""Loopback-only IRMS API adapter. Every signature has native user approval."""

from __future__ import annotations

import base64
import binascii
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import __version__
from .keychain import NativeBackend, SigningError
from .signing import sign_pdf, sign_xml

ORIGIN = "https://irms.tax.gov.me"
PORT = 8984
API_VERSION = "1.0.0.10"
MAX_DOCUMENT = 10 * 1024 * 1024
MAX_BODY = 15 * 1024 * 1024
HOSTS = {f"localhost:{PORT}", f"127.0.0.1:{PORT}", f"[::1]:{PORT}"}


class Companion:
    def __init__(self, backend=None):
        self.backend = backend if backend is not None else NativeBackend()
        self.signing_lock = threading.Lock()
        self.servers = []
        self.last_status = "Spreman za vezu s IRMS portalom."

    def certificates(self) -> list[dict]:
        return [identity.api_value() for identity in self.backend.identities()]

    def sign(self, path: str, payload: dict) -> dict:
        if not isinstance(payload, dict):
            raise SigningError("Neispravan JSON zahtjev.")
        thumbprint = payload.get("SigningCertificateThumbprint")
        if not isinstance(thumbprint, str) or len(thumbprint) != 40:
            raise SigningError("Izaberite sertifikat za potpisivanje.")
        try:
            int(thumbprint, 16)
        except ValueError:
            raise SigningError("Neispravan identifikator sertifikata.") from None
        if path == "/api/fieldSign":
            encoded = payload.get("SigningFileStream")
            if not isinstance(encoded, str):
                raise SigningError("Nedostaje PDF dokument.")
            try:
                document = base64.b64decode(encoded, validate=True)
            except (ValueError, binascii.Error):
                raise SigningError("Neispravan PDF zapis.") from None
        elif path == "/api/XmlXadesSign":
            xml = payload.get("XmlContent")
            if not isinstance(xml, str):
                raise SigningError("Nedostaje XML dokument.")
            document = xml.encode("utf-8")
        else:
            raise SigningError("Nepodržana operacija.")
        if not 0 < len(document) <= MAX_DOCUMENT:
            raise SigningError("Dokument mora imati najviše 10 MB.")
        identity = next((i for i in self.backend.identities()
                         if i.thumbprint == thumbprint.upper() and i.eligible()), None)
        if identity is None:
            raise SigningError("Izabrani važeći sertifikat nije dostupan u Keychain-u.")
        if path == "/api/fieldSign":
            result = sign_pdf(document, identity, self.backend, payload)
            return {"SignedFileStream": base64.b64encode(result).decode()}
        result = sign_xml(document, identity, self.backend, payload)
        return {"SignedXmlContent": result.decode("utf-8")}

    def start(self):
        app = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "IRMSMac"
            sys_version = ""

            def setup(self):
                super().setup()
                self.connection.settimeout(30)

            def log_message(self, *_):
                # No certificate subjects, request bodies or documents in logs.
                pass

            def _host_allowed(self):
                return len(self.headers.get_all("Host", [])) == 1 and self.headers.get("Host", "").lower() in HOSTS

            def _origin_allowed(self):
                return len(self.headers.get_all("Origin", [])) == 1 and self.headers.get("Origin") == ORIGIN

            def _json(self, status: int, value, *, cors=True):
                data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                if cors and self._origin_allowed():
                    self.send_header("Access-Control-Allow-Origin", ORIGIN)
                    self.send_header("Vary", "Origin")
                self.end_headers()
                self.wfile.write(data)

            def _authorized(self):
                if not self._host_allowed() or not self._origin_allowed():
                    self._json(403, {"Message": "Pristup je dozvoljen samo IRMS portalu."}, cors=False)
                    return False
                return True

            def do_OPTIONS(self):
                if not self._authorized():
                    return
                if self.headers.get("Access-Control-Request-Method", "") not in {"GET", "POST"}:
                    self._json(405, {"Message": "Metod nije podržan."})
                    return
                requested = {h.strip().lower() for h in self.headers.get("Access-Control-Request-Headers", "").split(",") if h.strip()}
                if not requested <= {"content-type"}:
                    self._json(403, {"Message": "Zaglavlja nisu podržana."})
                    return
                self.send_response(204)
                self.send_header("Access-Control-Allow-Origin", ORIGIN)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Access-Control-Max-Age", "300")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self):
                path = urlsplit(self.path).path
                if path == "/health" and self._host_allowed() and not self.headers.get("Origin"):
                    self._json(200, {"app": "IRMS Mac (nezavisni prototip)",
                                     "version": __version__, "apiCompatibility": API_VERSION,
                                     "busy": app.signing_lock.locked()}, cors=False)
                    return
                if not self._authorized():
                    return
                try:
                    if path == "/api/version":
                        self._json(200, API_VERSION)
                    elif path == "/api/certificates":
                        self._json(200, app.certificates())
                    else:
                        self._json(404, {"Message": "Nepostojeća operacija."})
                except SigningError as error:
                    self._json(503, {"Message": str(error)})
                except Exception:
                    self._json(500, {"Message": "Lokalni servis nije mogao obraditi zahtjev."})

            def do_POST(self):
                if not self._authorized():
                    return
                path = urlsplit(self.path).path
                if path not in {"/api/fieldSign", "/api/XmlXadesSign"}:
                    self._json(404, {"Message": "Nepostojeća operacija."})
                    return
                if self.headers.get_content_type() != "application/json" or self.headers.get("Transfer-Encoding"):
                    self._json(415, {"Message": "Očekivan je JSON zahtjev."})
                    self.close_connection = True
                    return
                try:
                    lengths = self.headers.get_all("Content-Length", [])
                    if len(lengths) != 1:
                        raise ValueError
                    length = int(lengths[0])
                    if not 0 < length <= MAX_BODY:
                        raise ValueError
                except ValueError:
                    self._json(413, {"Message": "Zahtjev je prevelik ili neispravan."})
                    self.close_connection = True
                    return
                if not app.signing_lock.acquire(blocking=False):
                    self._json(409, {"Message": "Drugi dokument već čeka potvrdu potpisa."})
                    self.close_connection = True
                    return
                try:
                    body = self.rfile.read(length)
                    if len(body) != length:
                        raise SigningError("Nepotpun zahtjev.")
                    payload = json.loads(body)
                    app.last_status = "Dokument čeka pregled i potvrdu potpisa."
                    result = app.sign(path, payload)
                    # The shipped portal parses successful signing responses twice.
                    self._json(200, json.dumps(result, ensure_ascii=False, separators=(",", ":")))
                    app.last_status = "Potpis vraćen IRMS portalu. Podnošenje provjerite na portalu."
                except (json.JSONDecodeError, UnicodeDecodeError):
                    self._json(400, {"Message": "Neispravan JSON zahtjev."})
                except SigningError as error:
                    app.last_status = str(error)
                    self._json(400, {"Message": str(error)})
                except Exception:
                    app.last_status = "Potpisivanje nije uspjelo."
                    self._json(500, {"Message": app.last_status})
                finally:
                    app.signing_lock.release()

        class IPv6Server(ThreadingHTTPServer):
            address_family = socket.AF_INET6

            def server_bind(self):
                self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                super().server_bind()

        try:
            self.servers.append(ThreadingHTTPServer(("127.0.0.1", PORT), Handler))
            try:
                self.servers.append(IPv6Server(("::1", PORT), Handler))
            except OSError:
                # IPv4 localhost remains usable if the host has IPv6 disabled.
                pass
            for server in self.servers:
                server.daemon_threads = True
                threading.Thread(target=server.serve_forever, daemon=True).start()
        except OSError:
            for server in self.servers:
                server.server_close()
            self.servers.clear()
            raise SigningError("Port 8984 je zauzet. Zatvorite drugu aplikaciju za potpisivanje.") from None

    def stop(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()
        self.servers.clear()

