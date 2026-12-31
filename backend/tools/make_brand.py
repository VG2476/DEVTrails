"""Writes the bot's welcome sticker and profile photo from services/chat/brand.py. Run: python -m tools.make_brand"""
import gzip
import json
from pathlib import Path

from services.chat import brand

if __name__ == "__main__":
    assets = Path(__file__).resolve().parent.parent / "assets"
    (assets / "welcome.tgs").write_bytes(gzip.compress(json.dumps(brand.sticker(), separators=(",", ":")).encode(), 9, mtime=0))
    (assets / "bot-photo.jpg").write_bytes(brand.photo())
