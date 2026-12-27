"""Lee la página de tiendas de un grupo de concesionarias y describe cómo atiende por WhatsApp.

Uso:
    python audit.py accounts.csv            # escribe results/<fecha>/
    python audit.py accounts.csv --out dir  # otra carpeta

No usa IA. Todo sale de reglas fijas sobre el HTML renderizado, para que cada dato
se pueda volver a comprobar en la fuente con la URL y la fecha que quedan guardadas.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

WA_PATTERNS = [
    re.compile(r"https?://(?:www\.)?wa\.me/(?P<n>\+?\d{8,15})", re.I),
    re.compile(r"https?://(?:api|web)\.whatsapp\.com/send/?\?[^\"'\s<>]*?phone=(?P<n>\+?\d{8,15})", re.I),
    re.compile(r"whatsapp://send/?\?[^\"'\s<>]*?phone=(?P<n>\+?\d{8,15})", re.I),
]
TEL_PATTERN = re.compile(r"href=[\"']tel:(?P<n>[+\d\s().-]{8,20})[\"']", re.I)

# Firmas en el HTML de herramientas de atención y de plataformas de sitio.
WIDGETS = {
    "Atom": ["atomchat.io", "atom.chat"],
    "Blip": ["blip.ai", "take.net/blip", "blipchat"],
    "Huggy": ["huggy.app", "huggy.io"],
    "Octadesk": ["octadesk"],
    "JivoChat": ["jivosite", "jivochat"],
    "Zenvia": ["zenvia"],
    "Kommo": ["kommo.com", "amocrm"],
    "Leadster": ["leadster"],
    "RD Station": ["rdstation", "d335luupugsy2.cloudfront.net"],
    "HubSpot": ["js.hs-scripts.com", "hubspot"],
    "Zendesk": ["zdassets.com", "zopim"],
    "Intercom": ["widget.intercom.io"],
    "Tawk.to": ["embed.tawk.to"],
    "Syonet": ["syonet"],
}
PLATFORMS = {
    "DealerSpace": ["dealerspace"],
    "Autoforce": ["autoforce"],
    "Mobiauto": ["mobiauto"],
    "WordPress": ["wp-content"],
    "Webflow": ["webflow"],
    "Wix": ["wix.com", "wixstatic"],
}
STORE_LINK = re.compile(r"(lojas|unidades|concessionarias|concessionárias|nossas-lojas|onde-estamos|enderecos|endereços)", re.I)


def normalize_br(raw: str) -> str | None:
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("0"):
        digits = digits.lstrip("0")
    if len(digits) in (10, 11):
        digits = "55" + digits
    if not (12 <= len(digits) <= 13 and digits.startswith("55")):
        return None
    return digits


def is_mobile(n: str) -> bool:
    return len(n) == 13 and n[4] == "9"


def mask(n: str) -> str:
    """Muestra DDD y los últimos cuatro dígitos. El repositorio es público y el número completo no hace falta."""
    return f"+{n[:2]} {n[2:4]} ****-{n[-4:]}"


def scan(html: str) -> dict:
    """Saca de una página los números de WhatsApp, los fijos y las firmas de chat y de plataforma."""
    lower = html.lower()
    text = unquote(html)
    wa = Counter()
    for pat in WA_PATTERNS:
        for m in pat.finditer(text):
            n = normalize_br(m.group("n"))
            if n:
                wa[n] += 1
    tel = {n for m in TEL_PATTERN.finditer(html) if (n := normalize_br(m.group("n")))}
    return {
        "wa": wa,
        "landlines": {n for n in tel if not is_mobile(n)},
        "widgets": {k for k, sigs in WIDGETS.items() if any(s in lower for s in sigs)},
        "platform": {k for k, sigs in PLATFORMS.items() if any(s in lower for s in sigs)},
        "mentions": len(re.findall(r"whats\s?app", re.sub(r"<script.*?</script>", "", lower, flags=re.S))),
    }


def summarize(scans: list[dict]) -> dict:
    """Junta las páginas de un mismo grupo y arma el resultado que se guarda."""
    wa = Counter()
    landlines, widgets, platform = set(), set(), set()
    mentions = 0
    for sc in scans:
        mentions += sc["mentions"]
        wa.update(sc["wa"])
        landlines |= sc["landlines"]
        widgets |= sc["widgets"]
        platform |= sc["platform"]
    return {
        "whatsapp_links": sum(wa.values()),
        "whatsapp_distinct": len(wa),
        "whatsapp_repeated": sum(1 for c in wa.values() if c > 1),
        "whatsapp_top": [{"number": mask(n), "links": c} for n, c in wa.most_common(5)],
        "landlines_distinct": len(landlines),
        "whatsapp_mentions": mentions,
        "chat_widgets": sorted(widgets),
        "site_platform": sorted(platform),
    }


def extract(html: str) -> dict:
    return summarize([scan(html)])


def title(html: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:120] if m else ""


def describe(r: dict) -> str:
    """Hecho en una línea, en español, para el campo whatsapp_structure de Attio."""
    if r["whatsapp_distinct"] == 0 and r.get("whatsapp_mentions"):
        base = "La página menciona WhatsApp pero no muestra el número, que sale después de un clic o de un formulario"
    elif r["whatsapp_distinct"] == 0:
        base = "Sin links de WhatsApp en la página"
    elif r["whatsapp_distinct"] == 1:
        base = "Un solo número de WhatsApp para todo el sitio"
    else:
        base = f"{r['whatsapp_distinct']} números de WhatsApp distintos"
        if r["whatsapp_repeated"]:
            k = r["whatsapp_repeated"]
            base += f", {k} {'se repite' if k == 1 else 'se repiten'} en más de un lugar"
    chat = f"chat {', '.join(r['chat_widgets'])}" if r["chat_widgets"] else "sin chat central detectado"
    return f"{base}; {chat}"


def allowed(ctx, url: str) -> bool:
    """Respeta el robots.txt del sitio. Si no se puede leer, sigue."""
    from urllib.robotparser import RobotFileParser

    parts = urlparse(url)
    if parts.scheme not in ("http", "https"):
        return True
    try:
        resp = ctx.request.get(f"{parts.scheme}://{parts.netloc}/robots.txt", timeout=15000)
        if resp.status >= 400:
            return True
        rp = RobotFileParser()
        rp.parse(resp.text().splitlines())
        return rp.can_fetch("*", url)
    except Exception:  # noqa: BLE001
        return True


def render(urls: list[str], browser) -> list[tuple[str, str]]:
    pages = []
    ctx = browser.new_context(locale="pt-BR", user_agent=(
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"))
    page = ctx.new_page()
    seen = set()
    failed = []
    queue = list(urls)
    while queue and len(pages) < 4:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if not allowed(ctx, url):
            print(f"  robots.txt no permite leer {url}, la salto", file=sys.stderr)
            continue
        try:
            resp = page.goto(url, wait_until="domcontentloaded", timeout=45000)
            if resp is not None and resp.status >= 400:
                failed.append({"url": url, "status": resp.status})
                print(f"  {url} respondió {resp.status}", file=sys.stderr)
                continue
            page.wait_for_timeout(2500)
            for _ in range(6):
                page.mouse.wheel(0, 4000)
                page.wait_for_timeout(400)
            html = page.content()
        except Exception as e:  # noqa: BLE001
            print(f"  no pude abrir {url}: {e.__class__.__name__}", file=sys.stderr)
            continue
        pages.append((page.url, html))
        if len(pages) == 1 and not STORE_LINK.search(urlparse(url).path):
            host = urlparse(page.url).netloc
            for href in re.findall(r"href=[\"']([^\"'#]+)[\"']", html):
                full = urljoin(page.url, href)
                if urlparse(full).netloc == host and STORE_LINK.search(urlparse(full).path):
                    queue.append(full)
    ctx.close()
    return pages, failed


def run(accounts: Path, out_root: Path) -> list[dict]:
    from playwright.sync_api import sync_playwright

    stamp = datetime.now(timezone.utc)
    out = out_root / stamp.strftime("%Y-%m-%d")
    out.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(accounts.open(encoding="utf-8")))
    results = []
    with sync_playwright() as p:
        exe = os.environ.get("CHROMIUM_PATH")
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
        for row in rows:
            print(f"- {row['account']}")
            pages, failed = render([row["url"]], browser)
            r = summarize([scan(h) for _, h in pages]) if pages else None
            rec = {
                "account": row["account"],
                "fetched_at": stamp.isoformat(timespec="seconds"),
                "sources": [{"url": u, "title": title(h), "html_bytes": len(h.encode()),
                             "sha256": hashlib.sha256(h.encode()).hexdigest()} for u, h in pages],
                "failed": failed,
                "result": r,
                "observation": describe(r) if r else (
                    f"No se pudo leer, el sitio respondió {failed[0]['status']}" if failed else "No se pudo leer el sitio"),
            }
            slug = re.sub(r"[^a-z0-9]+", "-", row["account"].lower()).strip("-")
            (out / f"{slug}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
            results.append(rec)
        browser.close()
    write_summary(results, out)
    return results


def write_summary(results: list[dict], out: Path) -> None:
    lines = ["| Grupo | Links de WhatsApp | Números distintos | Repetidos | Chat | Plataforma | Observación |",
             "|---|---:|---:|---:|---|---|---|"]
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["account", "whatsapp_links", "whatsapp_distinct", "whatsapp_repeated", "chat_widgets",
                    "site_platform", "observation", "source", "fetched_at"])
        for rec in results:
            r = rec["result"] or {}
            src = rec["sources"][0]["url"] if rec["sources"] else ""
            w.writerow([rec["account"], r.get("whatsapp_links", ""), r.get("whatsapp_distinct", ""),
                        r.get("whatsapp_repeated", ""), "; ".join(r.get("chat_widgets", [])),
                        "; ".join(r.get("site_platform", [])), rec["observation"], src, rec["fetched_at"]])
            lines.append(f"| [{rec['account']}]({src}) | {r.get('whatsapp_links', '-')} | {r.get('whatsapp_distinct', '-')} | "
                         f"{r.get('whatsapp_repeated', '-')} | {', '.join(r.get('chat_widgets', [])) or '-'} | "
                         f"{', '.join(r.get('site_platform', [])) or '-'} | {rec['observation']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("accounts", type=Path)
    ap.add_argument("--out", type=Path, default=Path("results"))
    a = ap.parse_args()
    run(a.accounts, a.out)
