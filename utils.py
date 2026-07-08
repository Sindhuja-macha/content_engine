"""utils.py — File savers only. HTTP helpers live in api_client.py."""
from pathlib import Path


def save_image(data: bytes, filename: str) -> str:
    """Save raw image bytes to generated/. Returns path string."""
    path = Path("generated") / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)


def save_video(data: bytes, filename: str) -> str:
    """Save raw video/GIF bytes to generated/. Returns path string."""
    path = Path("generated") / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)
