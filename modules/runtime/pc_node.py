"""One verified JS executable, shared by live video and announcements."""
from pathlib import Path

NODE = Path(__file__).resolve().parents[1] / 'runtime' / 'node'
