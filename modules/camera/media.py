"""Camera authentication and asynchronous print error handling for the U1 port."""
from http.cookies import SimpleCookie
import json
import logging
import os
import queue
import secrets
import socketserver
import threading
import time

COOKIE = "b3pc_media"
ENDPOINT = "/print-companion/camera/"
TELEGRAM = {"telegram_settings", "telegram_pair", "telegram_connect", "telegram_test"}


class Sessions:
    def __init__(self):
        self.lock = threading.Lock()
        self.pending = {}
        self.live = {}

    def issue(self):
        ticket, proof = secrets.token_hex(32), secrets.token_hex(24)
        with self.lock:
            self.pending[ticket] = (time.monotonic() + 30, proof)
            if len(self.pending) > 32:
                self.pending.pop(next(iter(self.pending)))
        return {"ticket": ticket, "proof": proof}

    def redeem(self, ticket, scheme):
        with self.lock:
            until, proof = self.pending.pop(ticket, (0, ""))
            if until <= time.monotonic() or scheme not in ("http", "https"):
                return None
            session = secrets.token_hex(32)
            self.live[session] = (time.monotonic() + 900, scheme)
            if len(self.live) > 32:
                self.live.pop(next(iter(self.live)))
        cookie = COOKIE + "=" + session + "; HttpOnly; SameSite=Strict; Max-Age=900; Path=" + ENDPOINT
        return proof, cookie + ("; Secure" if scheme == "https" else "")

    def valid(self, headers):
        try:
            jar = SimpleCookie(headers.get("Cookie", ""))
            with self.lock:
                until, scheme = self.live.get(jar[COOKIE].value, (0, ""))
            return time.monotonic() < until and scheme == headers.get("X-Companion-Scheme")
        except Exception:
            return False


sessions = Sessions()


def admit(handler, action):
    headers = handler.headers
    scheme = headers.get("X-Companion-Scheme")
    if scheme not in ("http", "https") or headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
        return False
    if handler.command == "POST":
        if headers.get("Origin") != scheme + "://" + headers.get("Host", ""):
            return False
        if headers.get_content_type() != "application/json":
            return False
    if action.startswith(("telegram_", "voice_", "advisor_")) and scheme != "https":
        return False
    if action == "session" and handler.command == "POST":
        result = sessions.redeem(headers.get("X-Companion-Ticket", ""), scheme)
        if result:
            proof, cookie = result
            handler.send_response(204)
            handler.send_header("Set-Cookie", cookie)
            handler.send_header("X-Companion-Proof", proof)
            handler.send_header("Cache-Control", "no-store")
            handler.end_headers()
            return None
        return False
    return sessions.valid(headers)


def settings(gallery, action, payload, headers=None):
    if headers is None and action in ("pc_snapshot","pc_prepare"):
        from proposals import plans, PLAYER
        from advisor import context
        if action == "pc_prepare":
            return plans.prepare("local-socket",payload["action"],payload["before"])
        snapshot = {}
        if payload["control"] is True:
            player = plans.player()
            snapshot["before"] = {k:player.get(k) for k in ("currentJob", *PLAYER.values())}
        if payload["status"] is True:
            snapshot["readings"] = context(plans.moon.api)
        return snapshot
    if action in ("advisor_ask","advisor_finish"):
        from advisor import ask
        from proposals import question, plans
        owner = "local-socket"
        if headers is not None:
            jar = SimpleCookie(headers["Cookie"])
            owner = "https:" + jar[COOKIE].value
        return question(owner,payload,ask) if action == "advisor_ask" else plans.finish(owner,payload)
    if action.startswith("voice_notify_"):
        import announcements
        return announcements.handle(action, payload)
    if action.startswith("voice_public_"):
        import voice
        return voice.configure(action, payload)
    if action not in TELEGRAM or not isinstance(payload, dict) or payload.get("gptEnabled"):
        raise ValueError("Unsupported Telegram operation")
    if action == "telegram_settings":
        payload = {**payload, "gptEnabled": False}
    return gallery.change(action, payload)


def setup_socket(gallery):
    """Private local setup on printers whose Nginx serves only HTTP."""
    class Setup(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(8)
            try:
                req = json.loads(self.rfile.readline(16384))
                value = settings(gallery, req["action"], req["payload"])
                reply = {"ok": True, "value": value}
            except Exception:
                reply = {"ok": False}
            self.wfile.write(json.dumps(reply).encode() + b"\n")

    path = gallery.folder / "pair.sock"
    if path.is_socket():
        path.unlink()
    server = socketserver.UnixStreamServer(str(path), Setup)
    os.chmod(path, 0o600)
    threading.Thread(target=server.serve_forever, daemon=True, name="b3-pair").start()
    return server


class Alerts:
    """Only newly recorded, live U1 events. Never replay imported history."""
    def __init__(self, gallery):
        self.gallery = gallery
        self.sender = gallery.telegram
        self.pending = queue.Queue(maxsize=12)
        self.seen = {}

    def observe(self, rows):
        if not rows:
            return
        cfg = self.sender.config()
        if not cfg.get("errorsEnabled"):
            return
        now = time.time()
        self.seen = {k:v for k,v in self.seen.items() if v > now}
        for row in rows:
            if row.get("source") not in ("observed", "u1") or not 0 <= now - row["time"] <= 90:
                continue
            key = (row["jobId"], row["code"], row.get("message", "") if row["code"] == "PRINT_MESSAGE" else "")
            if key in self.seen:
                continue
            try:
                self.pending.put_nowait((cfg["revision"], dict(row)))
            except queue.Full:
                logging.warning("Print error notification queue full")
                break
            self.seen[key] = now + 30

    def deliver(self, revision, row):
        def active():
            cfg = self.sender.config()
            if (cfg.get("revision") == revision and cfg.get("errorsEnabled")
                    and 0 <= time.time() - row["time"] <= 120):
                return cfg
        if not active():
            return
        try:
            photo = self.gallery.capture("error", row.get("filename", ""))
        except Exception:
            photo = None
        cfg = active()
        if not cfg:
            return
        caption = ("⚠ U1 · " + row["code"] + "\n" + row.get("message", ""))[:700]
        if photo:
            self.sender.send({**cfg, "caption":caption}, photo)
        else:
            self.sender.call(cfg["botToken"], "sendMessage",
                             {"chat_id":cfg["chatId"], "text":caption + "\n" + row.get("filename", "")[:250]})

    def run(self):
        while True:
            try:
                self.deliver(*self.pending.get())
            except Exception:
                logging.warning("Telegram alert failed. See local print error log.")
