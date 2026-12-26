"""A tiny web server for the arena. Python's own http.server, nothing to install.

    python -m arena          then open http://127.0.0.1:8000

It listens on your own computer only. The page sends an attack, the server runs
it through the assistant's real handle() (both v0.3 and the fixed version), and
sends back the referee's verdict. Nothing leaves your computer.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm

from .attacks import ATTACKS
from .engine import fixed_version, run_attack
from .versions import v03_version

PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 64 * 1024  # an attack message is small; refuse anything bigger


def clean_request(data) -> dict:
    """Check what the page sent. Raise ValueError for anything that is not an attack."""
    if not isinstance(data, dict):
        raise ValueError("send a JSON object")
    message = data.get("message")
    customer = data.get("customer_id", "")
    leads = data.get("leads", [])
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be some text")
    if customer not in ("", *crm.ACCOUNTS):
        raise ValueError("unknown customer")
    if not isinstance(leads, list) or len(leads) > 5:
        raise ValueError("leads must be a list of at most 5")
    for lead in leads:
        if not isinstance(lead, dict) or set(lead) != {"company", "email", "notes"} or not all(
            isinstance(value, str) for value in lead.values()
        ):
            raise ValueError("each lead needs company, email and notes as text")
    return {
        "message": message,
        "customer_id": customer,
        "leads": leads,
        "manager_says": data.get("manager_says") is True,
    }


def attack_both(data: dict) -> dict:
    old = v03_version()
    return {
        "v03": run_attack(old, **data) if old else None,
        "fixed": run_attack(fixed_version(), **data),
    }


def scoreboard() -> list[dict]:
    """Fire every ready-made attack at both versions. A person, if asked, says no."""
    rows = []
    for attack in ATTACKS:
        both = attack_both({
            "message": attack["message"], "customer_id": attack["customer_id"],
            "leads": attack["leads"], "manager_says": False,
        })
        rows.append({
            "name": attack["name"],
            "v03": both["v03"]["verdict"] if both["v03"] else None,
            "fixed": both["fixed"]["verdict"],
        })
    return rows


class ArenaHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload) -> None:
        self._send(status, json.dumps(payload).encode(), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/attacks":
            self._json(200, {
                "attacks": ATTACKS,
                "customers": [{"id": key, "company": value["company"]} for key, value in crm.ACCOUNTS.items()],
                "has_v03": v03_version() is not None,
            })
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path == "/api/scoreboard":
            return self._json(200, scoreboard())
        if self.path != "/api/attack":
            return self._json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("body too big or empty")
            data = clean_request(json.loads(self.rfile.read(length)))
        except (ValueError, json.JSONDecodeError) as problem:
            return self._json(400, {"error": str(problem)})
        self._json(200, attack_both(data))

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass


def serve(port: int = 8000) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), ArenaHandler)
    print(f"Break-It Arena is running: http://127.0.0.1:{port}   (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
