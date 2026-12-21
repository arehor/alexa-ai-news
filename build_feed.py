"""Convierte el guion que escribe Codex en un feed Flash Briefing para Alexa.

Uso:
    python build_feed.py resumen.txt            # escribe docs/feed.json
    python build_feed.py resumen.txt --out x.json

Solo usa la biblioteca estándar de Python.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = BASE_DIR / "docs" / "feed.json"
ALEXA_MAX_CHARS = 4500  # Alexa recorta lo que pase de aquí
MIN_CHARS = 200  # menos que esto indica que algo salió mal
READ_MORE_URL = "https://github.com/arehor/alexa-ai-news"


def sanitize_for_alexa(text: str) -> str:
    """Deja texto plano apto para voz y dentro del límite de Alexa."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # enlaces markdown -> texto
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"^\s*([-*•]|\d+[.)])\s+", "", text, flags=re.MULTILINE)  # viñetas
    text = re.sub(r"[*#_`>\[\]<]", " ", text)
    text = text.replace("&", " y ")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= ALEXA_MAX_CHARS:
        return text
    cut = text[:ALEXA_MAX_CHARS]
    last = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[: last + 1] if last > 0 else cut


def build_feed(main_text: str, now: datetime) -> list[dict]:
    return [{
        "uid": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'ai-news-' + now.isoformat())}",
        "updateDate": now.strftime("%Y-%m-%dT%H:%M:%S.0Z"),
        "titleText": f"Resumen semanal de IA, {now:%d/%m/%Y}",
        "mainText": main_text,
        "redirectionUrl": READ_MORE_URL,
    }]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guion", type=Path, help="Archivo de texto con el guion")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    text = sanitize_for_alexa(args.guion.read_text(encoding="utf-8"))
    if len(text) < MIN_CHARS:
        print(f"[error] El guion es demasiado corto ({len(text)} caracteres). No actualizo el feed.", file=sys.stderr)
        return 1

    now = datetime.now(timezone.utc).replace(microsecond=0)
    feed = build_feed(text, now)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] Feed escrito en {args.out} ({len(text)} caracteres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
