"""Serve the upstream Wisecow fortune and cowsay output over HTTP or HTTPS."""
import os
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class WisecowHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            self.respond(200, "ok\n")
            return
        if self.path != "/":
            self.respond(404, "Not found\n")
            return

        try:
            fortune = subprocess.check_output(["fortune"], timeout=3)
            cow = subprocess.check_output(["cowsay"], input=fortune, timeout=3)
        except (OSError, subprocess.SubprocessError) as error:
            self.log_error("Could not generate a fortune: %s", error)
            self.respond(503, "Fortune unavailable\n")
            return
        self.respond(200, cow.decode("utf-8", errors="replace"))

    def respond(self, status, message):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    with ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "4499"))), WisecowHandler) as server:
        certificate = os.getenv("TLS_CERT")
        key = os.getenv("TLS_KEY")
        if bool(certificate) != bool(key):
            raise SystemExit("Set both TLS_CERT and TLS_KEY to enable HTTPS")
        if certificate:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(certificate, key)
            server.socket = context.wrap_socket(server.socket, server_side=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
