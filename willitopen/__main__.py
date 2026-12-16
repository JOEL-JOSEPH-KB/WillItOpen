import argparse
import json
import secrets
import sys
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .scan import scan


def page(report=None, token=""):
    template = Path(__file__).with_name("index.html").read_text(encoding="utf-8")
    return template.replace("__TOKEN__", token).replace(
        "__REPORT__", json.dumps(report, ensure_ascii=True).replace("<", "\\u003c"))


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, mime="text/plain"):
        body = content.encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; "
                         "script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/" or self.headers.get("Host") != self.server.address:
            return self.respond(404, "Not found")
        self.respond(200, page(token=self.server.token), "text/html")

    def do_POST(self):
        if (self.path not in {"/zip", "/folder"} or
                self.headers.get("Host") != self.server.address or
                self.headers.get("Origin") != "http://" + self.server.address or
                self.headers.get("X-Scan") != self.server.token):
            return self.respond(403, "Use the local scanner window.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 64_000_000:
                raise ValueError("Web input must be under 64 MB. Use the CLI for larger inputs.")
            body = self.rfile.read(size)
            source = body if self.path == "/zip" else json.loads(body)
            if self.path == "/folder" and not isinstance(source, dict):
                raise ValueError("Invalid folder.")
            result = scan(source)
        except Exception as exc:
            return self.respond(400, f"Could not scan input. {exc}")
        self.respond(200, json.dumps(result), "application/json")


def serve(browser=True):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.token = secrets.token_urlsafe(32)
        server.address = "127.0.0.1:" + str(server.server_port)
        url = "http://" + server.address + "/"
        print(url, flush=True)
        if browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description="Check portability without running project code.")
    parser.add_argument("source", nargs="?", help="ZIP or directory. Omit for local web UI.")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--html", type=Path, help="Write a new standalone interactive report")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings too")
    args = parser.parse_args()
    if not args.source:
        serve(not args.no_browser)
        return 0
    try:
        report = scan(args.source)
        if args.html:
            with args.html.open("x", encoding="utf-8") as f:
                f.write(page(report))
    except (ValueError, OSError, zipfile.BadZipFile, RuntimeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"{report['files']} files, {report['inspected']} text files inspected")
        for item in report["issues"]:
            msg = "{level} [{code}] {path}:{line} | {detail} | {fix}".format(**item)
            print("".join(c if c.isprintable() else "?" for c in msg))
        if report["omitted"]:
            print(f"{report['omitted']} further findings omitted.")
    return int(bool(report["omitted"]) or any(args.strict or r["level"] == "error"
                                              for r in report["issues"]))


if __name__ == "__main__":
    sys.exit(main())

