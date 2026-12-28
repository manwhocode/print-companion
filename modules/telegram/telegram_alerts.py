"""Private Telegram delivery. The optional gallery supplies a fresh image when available."""
import logging
import queue
import time


class Alerts:
    """Only newly recorded, live U1 events. Never replay imported history."""
    def __init__(self, services):
        self.services = services
        self.sender = services.telegram
        self.pending = queue.Queue(maxsize=12)
        self.seen = {}

    def observe(self, rows):
        if not rows or not self.services.enabled('telegram'):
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
            if not self.services.enabled('telegram') or not self.services.enabled('notifications'):
                return
            cfg = self.sender.config()
            if (cfg.get("revision") == revision and cfg.get("errorsEnabled")
                    and 0 <= time.time() - row["time"] <= 120):
                return cfg
        if not active():
            return
        try:
            photo = (self.services.gallery.capture("error", row.get("filename", ""))
                     if self.services.enabled("camera") else None)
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
