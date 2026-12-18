"""Opt-in public Alexa client. Outbound only. No local skill HTTP listener."""
import asyncio
import hashlib
import hmac
import json
import re
import threading
import time

from b3_moon import Moonraker
from u1_public_voice import PUBLIC_BROKER, PUBLIC_SKILL, settings
from u1_voice_control import ROOT, Voice, config

PUBLIC = ROOT / "public"
LOCK = threading.Lock()
_enabled = lambda: True
ACTIONS = {"voice_public_" + op for op in ("state", "start", "check", "approve", "disconnect")}


def configure(action, payload, root=PUBLIC):
    if action not in ACTIONS or not isinstance(payload, dict) or payload.get("broker", PUBLIC_BROKER) != PUBLIC_BROKER:
        raise ValueError("Invalid Alexa configuration")
    if action == "voice_public_start":
        from pc_print_common import websocket_client
        websocket_client()
    with LOCK:
        if config(root).get("broker", PUBLIC_BROKER) != PUBLIC_BROKER:
            raise ValueError("Unexpected broker")
        return settings(action, payload, root)


def linked_key(root=PUBLIC):
    if not _enabled():
        return None
    cfg = config(root)
    if (cfg.get("enabled") is True and not cfg.get("revoking") and cfg.get("broker") == PUBLIC_BROKER
            and cfg.get("skillId") == PUBLIC_SKILL and re.fullmatch("[0-9a-f]{64}", cfg.get("userHash", ""))
            and re.fullmatch("[0-9a-f]{64}", cfg.get("key", ""))):
        return cfg["key"]
    return None


def link_id(key):
    return hashlib.sha256(("b3-voice:" + key).encode()).hexdigest()


def validate_link(ident, root=PUBLIC):
    key = linked_key(root)
    if not key or not hmac.compare_digest(link_id(key), ident):
        raise PermissionError("Alexa disconnected")


class VoiceMoon(Moonraker):
    def __init__(self, key, deadline, root):
        self.ident, self.deadline, self.root = link_id(key), deadline, root

    def relay(self, operation, payload, request_id=None, timeout=30, expires_at=None):
        validate_link(self.ident, self.root)
        remaining = self.deadline - time.time()
        if remaining <= 0:
            raise TimeoutError("Voice request expired")
        return super().relay(operation, payload, request_id, min(remaining, timeout),
                             min(expires_at or self.deadline, self.deadline))

    def api(self, path, payload=None, timeout=8):
        if payload is not None:
            validate_link(self.ident, self.root)
            payload["value"]["b3VoiceLink"] = self.ident
        remaining = self.deadline - time.time()
        if remaining <= 0:
            raise TimeoutError("Voice request expired")
        return super().api(path, payload, min(remaining, timeout))


def dispatch(raw, key, root=PUBLIC):
    if not isinstance(raw, str) or len(raw.encode()) > 65536:
        return None
    try:
        msg = json.loads(raw)
        ident, deadline = msg["id"], msg["deadline"]
        if (not isinstance(ident, str) or not 1 <= len(ident) <= 128 or type(deadline) is not int
                or not time.time() * 1000 < deadline <= time.time() * 1000 + 6000):
            return None
        if key != linked_key(root):
            return None
        body = json.dumps({**msg["envelope"], "companionDeadline":deadline},
                          separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()
        # This is the existing local Voice contract. TLS and the paired key authenticate
        # the WebSocket connection. This HMAC does not authenticate a remote signature.
        sig = hmac.new(key.encode(), body, hashlib.sha256).hexdigest()
        voice = Voice(VoiceMoon(key, deadline / 1000, root), root)
        result = voice.receive(body, sig, allow_pairing=False)
        if key == linked_key(root) and time.time() * 1000 < deadline:
            return dict(id=ident, result=result)
    except Exception:
        pass  # Neither echo private requests nor retry an uncertain command.
    return None


async def serve(socket, key, root=PUBLIC):
    if socket.selected_subprotocol != "u1-voice":
        raise ValueError("Invalid WebSocket protocol")
    last_pong = last_ping = time.monotonic()
    future = socket.read_message()
    try:
        while key == linked_key(root):
            ready, _ = await asyncio.wait([future], timeout=2)
            if ready:
                raw = future.result()
                if raw is None:
                    return
                if raw == "pong":
                    last_pong = time.monotonic()
                else:
                    reply = await asyncio.to_thread(dispatch, raw, key, root)
                    if reply is not None:
                        await socket.write_message(json.dumps(reply, ensure_ascii=False))
                future = socket.read_message()
            now = time.monotonic()
            if now - last_pong > 55:
                return
            if now - last_ping >= 25:
                await socket.write_message("ping")
                last_ping = now
    finally:
        socket.close()


async def run():
    delay = 1
    while True:
        try:
            key = linked_key()
            if not key:
                await asyncio.sleep(3)
                continue
            from pc_print_common import websocket_client
            websocket_connect = websocket_client()
            socket = await websocket_connect(PUBLIC_BROKER.replace("https:", "wss:") + "/socket",
                subprotocols=["u1-voice", "token." + key], connect_timeout=8, max_message_size=65536)
            try:
                await serve(socket, key)
            finally:
                socket.close()
            delay = 1
        except Exception:
            delay = min(delay * 2, 60)
        await asyncio.sleep(delay)


def start(enabled=lambda: True):
    global _enabled
    _enabled = enabled
    from pc_print_common import websocket_client
    try:
        websocket_client()
    except RuntimeError as error:
        import logging
        logging.warning('%s. Alexa skill listener unavailable.', error)
        return
    threading.Thread(target=lambda: asyncio.run(run()), name="b3-alexa", daemon=True).start()
