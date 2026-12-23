"""Tiny ElevenLabs helper for the promo. Reads ELEVENLABS_API_KEY from backend/.env, never prints it."""
import json, pathlib, sys
import httpx

ROOT = pathlib.Path(__file__).resolve().parents[3]
API = "https://api.elevenlabs.io"


def key(name: str = "ELEVENLABS_PROMO_KEY") -> str:
    """The promo key (ELEVENLABS_PROMO_KEY) first, else the backend's ELEVENLABS_API_KEY."""
    env = {}
    for line in (ROOT / "backend" / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"')
    found = env.get(name) or env.get("ELEVENLABS_API_KEY")
    if not found:
        sys.exit("No ElevenLabs key in backend/.env")
    return found


def client(timeout: float = 180, key_name: str = "ELEVENLABS_PROMO_KEY") -> httpx.Client:
    return httpx.Client(base_url=API, headers={"xi-api-key": key(key_name)}, timeout=timeout)
