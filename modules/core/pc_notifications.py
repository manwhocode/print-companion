"""Local events. Subscribers queue delivery, never wait on a network or Klipper."""
import logging


class Notifications:
    def __init__(self, enabled):
        self.enabled = enabled
        self.listeners = {}

    def on(self, name, listener):
        self.listeners.setdefault(name, []).append(listener)

    def publish(self, name, payload):
        if not self.enabled():
            return
        for listener in self.listeners.get(name, ()):
            try:
                listener(payload)
            except Exception:
                logging.warning('Notification subscriber unavailable for %s', name)

    def observe(self, rows):
        if rows:
            self.publish('print.errors', rows)
