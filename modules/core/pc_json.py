"""Durable private JSON storage shared by optional modules."""
import json
from pc_storage import atomic as write_bytes


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    write_bytes(path, json.dumps(value, ensure_ascii=False, allow_nan=False).encode())
