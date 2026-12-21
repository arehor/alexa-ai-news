"""Genera un feed Flash Briefing de Alexa con un resumen semanal de noticias de IA en español.

Uso:
    python generate_feed.py                # escribe docs/feed.json
    python generate_feed.py --out otra.json

Si ANTHROPIC_API_KEY está definida, Claude redacta el resumen en español.
Si no, el script genera un resumen básico con los titulares (útil para probar).
"""

from __future__ import annotations

import argparse
import email.utils
import json
import re
import sys
import uuid
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SOURCES_FILE = BASE_DIR / "sources.json"
DEFAULT_OUT = BASE_DIR / "docs" / "feed.json"

DAYS_BACK = 7
MAX_ITEMS_FOR_PROMPT = 40
ALEXA_MAX_CHARS = 4500  # límite de Alexa por item; dejamos margen abajo
TARGET_MAX_CHARS = 4000
MODEL = "claude-opus-5-5"

ATOM_NS = "{http://www.w3.org/2005/Atom}"
USER_AGENT = "Mozilla/5.0 (compatible; ai-news-briefing/1.0)"


# ---------------------------------------------------------------------------
# Lectura de fuentes RSS / Atom
# ---------------------------------------------------------------------------

def _parse_date(text: str | None) -> datetime | None:
    if not text:
        return None
    text = text.strip()
    try:
        dt = email.utils.parsedate_to_datetime(text)  # RSS (RFC 822)
    except (TypeError, ValueError):
        dt = None
    if dt is None:
        try:
            dt = datetime.fromisoformat(text.replace("Z", "+00:00"))  # Atom (ISO 8601)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _clean(text: str | None, limit: int = 400) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def parse_feed(xml_bytes: bytes, source_name: str) -> list[dict]:
    root = ET.fromstring(xml_bytes)
    items: list[dict] = []

    # RSS 2.0
    for it in root.iter("item"):
        items.append({
            "source": source_name,
            "title": _clean(it.findtext("title"), 200),
            "link": (it.findtext("link") or "").strip(),
            "summary": _clean(it.findtext("description")),
            "date": _parse_date(it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date")),
        })

    # Atom
    for entry in root.iter(f"{ATOM_NS}entry"):
        link_el = entry.find(f"{ATOM_NS}link[@rel='alternate']")
        if link_el is None:
            link_el = entry.find(f"{ATOM_NS}link")
        items.append({
            "source": source_name,
            "title": _clean(entry.findtext(f"{ATOM_NS}title"), 200),
            "link": link_el.get("href", "") if link_el is not None else "",
            "summary": _clean(entry.findtext(f"{ATOM_NS}summary") or entry.findtext(f"{ATOM_NS}content")),
            "date": _parse_date(entry.findtext(f"{ATOM_NS}published") or entry.findtext(f"{ATOM_NS}updated")),
        })

    return [i for i in items if i["title"]]


def fetch_source(name: str, url: str) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return parse_feed(resp.read(), name)


def collect_news(sources: list[dict], now: datetime) -> list[dict]:
    cutoff = now - timedelta(days=DAYS_BACK)
    news: list[dict] = []
    seen: set[str] = set()
    for src in sources:
        try:
            items = fetch_source(src["name"], src["url"])
        except Exception as exc:  # una fuente caída no debe romper el resumen
            print(f"[aviso] No se pudo leer {src['name']}: {exc}", file=sys.stderr)
            continue
        recent = [i for i in items if i["date"] and i["date"] >= cutoff]
        print(f"[ok] {src['name']}: {len(recent)} noticias de los últimos {DAYS_BACK} días")
        for item in recent:
            key = item["title"].lower()
            if key not in seen:
                seen.add(key)
                news.append(item)
    news.sort(key=lambda i: i["date"], reverse=True)
    return news[:MAX_ITEMS_FOR_PROMPT]


# ---------------------------------------------------------------------------
# Redacción del resumen
# ---------------------------------------------------------------------------

PROMPT = """Eres el locutor de un resumen semanal de noticias de inteligencia artificial que Alexa leerá en voz alta, en español neutro.

Debajo tienes las noticias publicadas en los últimos 7 días por varias fuentes. Escribe el guion del resumen:
- Elige las 5 a 7 novedades más importantes para alguien que sigue la IA (lanzamientos de modelos, productos, investigación, regulación, negocio). Agrupa noticias repetidas.
- Empieza con una frase corta de bienvenida que diga que es el resumen semanal de IA.
- Para cada novedad, dos o tres frases claras: qué pasó y por qué importa.
- Cierra con una frase breve de despedida.
- Texto plano para leer en voz alta: sin viñetas, sin markdown, sin URLs, sin emojis, sin símbolos raros. Escribe los números y siglas de forma que se puedan pronunciar.
- Máximo {max_chars} caracteres en total.
- Responde solo con el guion.

Noticias:
{news}
"""


def _format_news(news: list[dict]) -> str:
    lines = []
    for i, n in enumerate(news, 1):
        lines.append(f"{i}. [{n['source']}, {n['date']:%Y-%m-%d}] {n['title']}. {n['summary']}")
    return "\n".join(lines)


def summarize_with_claude(news: list[dict]) -> str:
    import anthropic

    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        messages=[{
            "role": "user",
            "content": PROMPT.format(max_chars=TARGET_MAX_CHARS, news=_format_news(news)),
        }],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude rechazó la petición")
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        raise RuntimeError("Respuesta vacía de Claude")
    return text


def summarize_basic(news: list[dict]) -> str:
    """Resumen sin IA: solo titulares. Sirve para probar el circuito con Alexa."""
    if not news:
        return "Esta semana no encontré novedades de inteligencia artificial en las fuentes configuradas."
    parts = ["Este es tu resumen semanal de inteligencia artificial. Estos son los titulares de la semana."]
    for n in news[:8]:
        parts.append(f"En {n['source']}: {n['title'].rstrip('.')}.")
    parts.append("Eso es todo por esta semana.")
    return " ".join(parts)


def sanitize_for_alexa(text: str) -> str:
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*#_`>\[\]<]|&", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= ALEXA_MAX_CHARS:
        return text
    cut = text[:ALEXA_MAX_CHARS]
    last = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[: last + 1] if last > 0 else cut


# ---------------------------------------------------------------------------
# Feed para Alexa
# ---------------------------------------------------------------------------

def build_feed(main_text: str, now: datetime, read_more_url: str) -> list[dict]:
    return [{
        "uid": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'ai-news-' + now.strftime('%Y-%m-%d'))}",
        "updateDate": now.strftime("%Y-%m-%dT%H:%M:%S.0Z"),
        "titleText": f"Resumen semanal de IA, {now:%d/%m/%Y}",
        "mainText": main_text,
        "redirectionUrl": read_more_url,
    }]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--no-ai", action="store_true", help="No llamar a Claude, solo titulares")
    args = parser.parse_args()

    config = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc).replace(microsecond=0)
    news = collect_news(config["sources"], now)
    print(f"[info] {len(news)} noticias recopiladas")

    import os
    text = None
    if news and not args.no_ai and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            text = summarize_with_claude(news)
            print("[ok] Resumen redactado con Claude")
        except Exception as exc:
            print(f"[aviso] Falló Claude, uso titulares: {exc}", file=sys.stderr)
    if text is None:
        text = summarize_basic(news)

    feed = build_feed(sanitize_for_alexa(text), now, config.get("read_more_url", "https://github.com"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(feed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[ok] Feed escrito en {args.out} ({len(feed[0]['mainText'])} caracteres)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
