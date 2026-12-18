"""Media tickets, private socket and authenticated integration actions."""
from http.cookies import SimpleCookie
import json
import os
import secrets
import socketserver
import threading
import time

COOKIE = "b3pc_media"
ENDPOINT = "/print-companion/camera/"
TELEGRAM = {"telegram_state", "telegram_settings", "telegram_pair", "telegram_connect", "telegram_test"}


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


def settings(services, action, payload, headers=None, *, web_token=None):
    if not isinstance(action, str) or not isinstance(payload, dict):
        raise ValueError("Invalid request")
    local = headers is None and web_token is None
    if local and action == "module_status":
        return services.state()
    if local and action == "module_switch":
        return services.change_switch(payload)
    if not local and action in ("pc_snapshot", "pc_prepare"):
        raise ValueError("Local operation")
    if action.startswith(("pc_", "advisor_")):
        name = "assistant"
    elif action.startswith("voice_"):
        name = "voice"
    elif action in TELEGRAM:
        name = "telegram"
    else:
        raise ValueError("Unsupported operation")
    if services is not None and not services.enabled(name):
        raise ValueError("Module unavailable")
    if local and action in ("pc_snapshot","pc_prepare"):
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
    if action in ("advisor_bot_start","advisor_bot_state","advisor_bot_stop"):
        if local or (action!="advisor_bot_stop" and not services.enabled("telegram")):
            raise ValueError("Enable Telegram using HTTPS")
        from pc_bot_chat import chat
        return chat.settings(services.bot, action, payload)
    if action in ("advisor_ask","advisor_finish"):
        from advisor import ask
        from proposals import question, plans
        owner = "local-socket" if local else "https:" + (web_token or "")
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
    return services.change(action, payload)


def setup_socket(services):
    """Private local setup on printers whose Nginx serves only HTTP."""
    class Setup(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(8)
            try:
                req = json.loads(self.rfile.readline(16384))
                value = settings(services, req["action"], req["payload"])
                reply = {"ok": True, "value": value}
            except Exception:
                reply = {"ok": False}
            self.wfile.write(json.dumps(reply).encode() + b"\n")

    path = services.folder / "pair.sock"
    if path.is_socket():
        path.unlink()
    server = socketserver.UnixStreamServer(str(path), Setup)
    os.chmod(path, 0o600)
    threading.Thread(target=server.serve_forever, daemon=True, name="b3-pair").start()
    return server
