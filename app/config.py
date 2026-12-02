import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_PATH = ROOT / "data" / "fixtures" / "topics.json"

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


ZHIHU_ACCESS_SECRET = _env("ZHIHU_ACCESS_SECRET")
ZHIHU_USE_ZHIDA = _env("ZHIHU_USE_ZHIDA", "0") in {"1", "true", "TRUE", "yes"}
OPENAI_API_KEY = _env("OPENAI_API_KEY")
OPENAI_BASE_URL = _env("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
OPENAI_MODEL = _env("OPENAI_MODEL", "gpt-4o-mini")
HOST = _env("HOST", "127.0.0.1")
PORT = int(_env("PORT", "8787"))
