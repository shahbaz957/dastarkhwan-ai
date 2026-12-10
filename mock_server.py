#!/usr/bin/env python3
"""Zero-dependency mock backend for Dastarkhwan AI (Day 1).
Serves contracts/fixtures/*.json so Abdullah/Ali Hamza/Faizan/Shahbaz build without waiting for the real backend. Web-only; no mobile.
Run:  python3 mock_server.py        (port 8000, override with PORT=9000)
Real backend replaces this behind the SAME endpoints/fields. Contract wins.
"""
import json, os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

FIX = Path(__file__).parent / "contracts" / "fixtures"
def fixture(name):
    return json.loads((FIX / name).read_text())

class H(BaseHTTPRequestHandler):
    def _send(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: return {}
    def do_OPTIONS(self): self._send({})
    def do_GET(self):
        p = self.path.rstrip("/") or "/"
        if p == "/menu": self._send(fixture("menu.json"))
        elif p.startswith("/orders/"): self._send(fixture("order_status.json"))
        elif p == "/admin/queue": self._send(fixture("admin_queue.json"))
        elif p == "/admin/reservations": self._send(fixture("admin_reservations.json"))
        elif p == "/admin/analytics": self._send(fixture("admin_analytics.json"))
        elif p == "/admin/inventory": self._send(fixture("admin_inventory.json"))
        elif p == "/admin/inventory/alerts": self._send(fixture("admin_inventory_alerts.json"))
        elif p == "/admin/advance-pickups": self._send(fixture("admin_advance_pickups.json"))
        elif p == "/admin/failures": self._send(fixture("admin_failures.json"))
        elif p == "/admin/daily-summary": self._send(fixture("admin_daily_summary.json"))
        elif p == "/health": self._send({"ok": True, "mock": True})
        else: self._send({"error": "not found", "path": p}, 404)
    def do_POST(self):
        p = self.path.rstrip("/") or "/"; b = self._body()
        if p == "/chat":
            msg = str(b.get("message", "")).lower()
            if "deal 2" in msg or "deal do" in msg:
                r = fixture("chat_deal.json")
            elif any(k in msg for k in ("complaint", "help", "insaan", "human")):
                r = fixture("chat_handoff.json")
            elif "karahi chahiye" in msg and "half" not in msg and "full" not in msg:
                r = fixture("chat_clarify.json")
            else:
                r = fixture("chat_order.json")
            r["session_id"] = b.get("session_id", r["session_id"])
            self._send(r)
        elif p == "/orders/confirm": self._send(fixture("order_confirm.json"))
        elif p == "/reservations": self._send(fixture("reservation_create.json"))
        elif p == "/feedback": self._send(fixture("feedback.json"))
        elif p == "/admin/analytics/query": self._send(fixture("admin_analytics_query.json"))
        elif p == "/admin/purchase-orders": self._send(fixture("admin_purchase_order.json"))
        elif p.startswith("/admin/inventory/") and p.endswith("/adjust"): self._send({"ok": True, "ingredient_id": p.split("/")[3], "adjusted": b})
        elif p.startswith("/orders/") and p.endswith("/cancel"): self._send(fixture("order_cancel.json"))
        else: self._send({"error": "not found", "path": p}, 404)
    def do_PATCH(self):
        p = self.path.rstrip("/") or "/"; b = self._body()
        if p.startswith("/admin/orders/"):
            r = fixture("admin_order_patch.json"); r.update({k: v for k, v in b.items() if k in ("status", "eta_minutes")}); r["can_cancel"]=r["can_change"]=r["status"] in ("placed","accepted"); self._send(r)
        elif p.startswith("/admin/handoffs/"):
            r = fixture("admin_handoff_patch.json"); r["handoff_id"] = p.rsplit("/",1)[-1]
            if "action" in b: r["action"] = b["action"]; r["status"] = b["action"] + "d" if b["action"] in ("approve","reject") else "modified"
            self._send(r)
        elif p.startswith("/admin/purchase-orders/"):
            r = fixture("admin_purchase_order.json"); r["purchase_order_id"] = p.rsplit("/",1)[-1]
            if "status" in b: r["status"] = b["status"]
            self._send(r)
        elif p.startswith("/admin/menu/"):
            r = fixture("admin_menu_patch.json"); r["id"] = p.rsplit("/", 1)[-1]
            if "available" in b: r["available"] = b["available"]
            self._send(r)
        else: self._send({"error": "not found", "path": p}, 404)
    def log_message(self, *a): pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"mock backend on http://localhost:{port}  (GET /health)")
    HTTPServer(("0.0.0.0", port), H).serve_forever()
