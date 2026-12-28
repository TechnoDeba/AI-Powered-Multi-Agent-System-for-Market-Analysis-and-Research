"""Checks a running installation from the outside. Only needs Python.

    python scripts/smoke_test.py https://your-address
    python scripts/smoke_test.py https://localhost --own-certificate   (Docker on this computer)
    python scripts/smoke_test.py http://localhost:8000 --api-only      (backend without website)

Add --research to run one real research task as well (needs the market data provider).
It creates one account, smoke-<random>@example.com.
"""

import argparse
import json
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


class Site:
    def __init__(self, address: str, own_certificate: bool):
        self.address = address.rstrip("/")
        self.context = ssl.create_default_context()
        if own_certificate:  # Caddy's certificate for localhost is not known to Python
            self.context.check_hostname = False
            self.context.verify_mode = ssl.CERT_NONE
        self.token = None

    def ask(self, method, path, body=None, form=None):
        headers, data = {}, None
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
        request = urllib.request.Request(self.address + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=120, context=self.context) as answer:
                return answer.status, answer.headers, answer.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("address")
    parser.add_argument("--own-certificate", action="store_true")
    parser.add_argument("--api-only", action="store_true")
    parser.add_argument("--research", action="store_true")
    options = parser.parse_args()
    site = Site(options.address, options.own_certificate)
    failed = []

    def check(name, right):
        print(("ok      " if right else "FAILED  ") + name)
        if not right:
            failed.append(name)

    status, headers, body = site.ask("GET", "/health")
    check("health: API and database answer", status == 200 and json.loads(body)["database"] == "ok")
    check("security headers", headers.get("X-Content-Type-Options") == "nosniff")
    if site.address.startswith("https"):
        check("HTTPS is enforced", "max-age" in (headers.get("Strict-Transport-Security") or ""))
    if not options.api_only:
        for path in ("/", "/history"):
            status, _headers, body = site.ask("GET", path)
            check(f"website: {path}", status == 200 and b'id="root"' in body)

    status, _headers, _body = site.ask("GET", "/api/v1/watchlist")
    check("closed without login", status == 401)
    account = {"email": f"smoke-{secrets.token_hex(5)}@example.com", "password": secrets.token_urlsafe(16) + "a1A"}
    status, _headers, _body = site.ask("POST", "/api/v1/auth/register", body=account)
    check("register", status == 201)
    status, _headers, body = site.ask("POST", "/api/v1/auth/login",
                                      form={"username": account["email"], "password": account["password"]})
    check("login", status == 200)
    if status == 200:
        site.token = json.loads(body)["access_token"]
        status, _headers, _body = site.ask("POST", "/api/v1/watchlist", body={"ticker": "INFY", "market": "NSE"})
        check("save a stock", status in (201, 503) if not options.research else status == 201)
        status, _headers, body = site.ask("GET", "/api/v1/research/overview")
        check("dashboard figures", status == 200 and json.loads(body)["total"] == 0)
        if options.research:
            check_research(site, check)

    print(f"\n{len(failed)} check(s) failed" if failed else "\nEverything works")
    return 1 if failed else 0


def check_research(site, check):
    started = time.time()
    status, _headers, body = site.ask("POST", "/api/v1/research", body={"query": "Analyse Apple over 1 year"})
    check("start research", status == 202)
    if status != 202:
        return
    path = f"/api/v1/research/{json.loads(body)['task_id']}"
    task = json.loads(body)
    while task["status"] in ("pending", "running") and time.time() - started < 120:
        time.sleep(1.5)
        task = json.loads(site.ask("GET", path)[2])
    check(f"research finished: {task['status']} after {time.time() - started:.0f} s", task["status"] == "completed")
    check("PDF report", site.ask("GET", path + "/report.pdf")[2][:5] == b"%PDF-")
    check("Markdown report", site.ask("GET", path + "/report.md")[2][:1] == b"#")


if __name__ == "__main__":
    sys.exit(main())
