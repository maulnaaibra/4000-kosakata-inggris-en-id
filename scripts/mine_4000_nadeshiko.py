"""Mine foto + audio Nadeshiko (pencarian bahasa Inggris) untuk deck 4000.

Hasil:
- foto Nadeshiko (jpg) jadi gambar utama di field picture, gambar buku tetap ada (galeri)
- audio Nadeshiko (mp3) + kalimat Jepang/Inggris + sumber anime masuk ke field notes
- field lain (sentence, definition, wordAudio, sentenceAudio) tidak diubah

Pakai: python mine_4000_nadeshiko.py [--limit N] [--pages 4]
"""
import argparse
import asyncio
import hashlib
import html
import io
import json
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

API = os.environ.get("ANKI_URL", "http://127.0.0.1:8765")
DECK = os.environ.get("ANKI_DECK", "4000 Kosakata Inggris — Indonesia (A1–B1)")
ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data"
MAP_PATH = DATA / "nade4000_map.json"
LOG_PATH = ROOT / "nade4000_mining.log"
MEDIA = Path(os.environ.get("ANKI_MEDIA", str(Path.home() / "AppData/Roaming/Anki2/User 1/collection.media")))
PROFILE = str(Path(tempfile.gettempdir()) / "nade-probe-profile")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

JS_CARDS = r"""() => [...document.querySelectorAll('[data-testid="segment-card"]')].map(c => {
  const img = c.querySelector('img[data-testid="segment-image"]');
  const ja = c.querySelector('[data-testid="segment-japanese-text"]');
  const tr = c.querySelector('[data-testid="translation-text"]');
  let jt = '';
  if (ja) {
    const cl = ja.cloneNode(true);
    cl.querySelectorAll('rt,rp').forEach(e => e.remove());
    jt = cl.textContent.replace(/\u2063/g, '').trim();
  }
  return {
    img: img ? img.src : null,
    ja: jt,
    en: tr ? tr.textContent.trim() : null,
    media: (c.querySelector('[data-testid="segment-media-name"]') || {}).textContent || null,
    ep: (c.querySelector('[data-testid="segment-episode-link"]') || {}).textContent || null,
    time: (c.querySelector('[data-testid="segment-time-link"]') || {}).textContent || null,
  };
})"""


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def ac(action, **params):
    body = json.dumps({"action": action, "version": 6, "params": params}).encode()
    req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode())
    if data.get("error"):
        raise RuntimeError(str(data["error"])[:300])
    return data["result"]


def load_notes():
    ids = ac("findNotes", query=f'deck:"{DECK}"')
    notes = []
    for i in range(0, len(ids), 400):
        for info in ac("notesInfo", notes=ids[i:i + 400]):
            f = info["fields"]
            notes.append({
                "nid": info["noteId"],
                "word": f["word"]["value"],
                "picture": f["picture"]["value"],
                "notes": f["notes"]["value"],
            })
    return notes


def clean_word(w):
    w = re.sub(r"<[^>]+>", " ", w or "")
    w = html.unescape(w).replace("\xa0", " ").strip()
    return re.sub(r"\s+", " ", w)


def query_candidates(w):
    base = clean_word(w)
    cands, seen = [], set()

    def add(q):
        q = (q or "").strip(" ,.;:")
        if q and q.lower() not in seen:
            seen.add(q.lower())
            cands.append(q)

    if "," in base:
        for part in base.split(","):
            add(part)
        add(base)
    elif "/" in base:
        for part in base.split("/"):
            add(part)
        add(base)
    else:
        add(base)
    add(re.sub(r"\([^)]*\)", "", base))
    m = re.search(r"(?:'s|s')\s+(.+)$", base, re.I)
    if m:
        add(m.group(1))
    low = base.lower()
    # fallback khusus beberapa kata (sinonim / ejaan / bentuk lain)
    extra = {
        "semi-circle": ["semicircle", "half circle", "semi circle"],
        "rainforest": ["rain forest"],
        "rainboots": ["rain boots"],
        "fore arm": ["forearm"],
        "hazel nut": ["hazelnut"],
        "pine nuts": ["pine nut", "pine nuts"],
        "ice cream cone": ["ice cream", "cone"],
        "lime green": ["lime", "green"],
        "hippopotamus": ["hippo"],
        "media": ["social media", "the media", "mass media"],
        "sentence": ["sentences"],
        "exclaim": ["shout", "shouted"],
        "teal": ["turquoise"],
        "typewritten": ["typewriter"],
        "mariner": ["sailor"],
        "centigrade": ["celsius"],
        "outmoded": ["outdated"],
        "personalize": ["personalized"],
        "pollutant": ["pollution"],
        "demography": ["demographic"],
        "chronology": ["chronological"],
        "legislature": ["parliament", "congress"],
        "grocer": ["groceries", "grocery"],
        "undergraduate": ["college student", "undergrad"],
        "tumult": ["tumultuous", "uproar"],
        "cumulative": ["accumulated"],
        "partiality": ["favoritism"],
        "permanence": ["permanent"],
        "archeological": ["archaeological"],
        "grandfather, grandpa": ["grandfather", "grandpa"],
        "grandmother, grandma": ["grandmother", "grandma"],
        "father, dad": ["father", "dad"],
        "alligator, crocodile": ["alligator", "crocodile"],
    }
    for q in extra.get(low, []):
        add(q)
    for b in list(cands):
        if "-" in b:
            add(b.replace("-", " "))
            add(b.replace("-", ""))
    return cands


def _target_variants(word):
    """Kandidat teks target: frasa penuh, bagian per koma/slash, lalu kata penting."""
    base = clean_word(word).lower()
    variants = [base]
    for part in re.split(r"\s*(?:,|/)\s*", base):
        part = part.strip()
        if part and part not in variants:
            variants.append(part)
    tokens = re.findall(r"[a-z][a-z'-]+", base)
    for tok in tokens:
        tok = tok.strip("'-")
        if len(tok) >= 3 and tok not in variants and tok not in {"the", "and", "for", "with"}:
            variants.append(tok)
    return variants


def choose_card(cards, word, query=None):
    valid = [c for c in cards if c.get("img") and (c.get("en") or "").strip()]
    if not valid:
        return None
    variants = _target_variants(word)
    if query:
        qv = clean_word(query).lower()
        if qv and qv not in variants:
            variants.append(qv)
        for tok in re.findall(r"[a-z][a-z'-]+", qv):
            tok = tok.strip("'-")
            if len(tok) >= 3 and tok not in variants:
                variants.append(tok)

    def score(c):
        en = (c.get("en") or "").lower()
        best = 9
        for i, v in enumerate(variants):
            if re.search(r"(?<![a-z])" + re.escape(v) + r"(?![a-z])", en):
                best = min(best, 0 if i == 0 else 1)
            else:
                stem = re.sub(r"(?:s|es|e|d|ed|ing)$", "", v)
                if len(stem) >= 3 and re.search(r"(?<![a-z])" + re.escape(stem), en):
                    best = min(best, 2)
        return best

    valid.sort(key=lambda c: (score(c), len(c.get("en") or "")))
    best = valid[0]
    if score(best) >= 9:
        return None
    return best


async def search_word(page, cands, word):
    had_error = False
    for q in cands:
        url = "https://nadeshiko.co/en/search/" + urllib.parse.quote(q) + "?category=anime"
        for reload in range(2):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except Exception as e:
                log(f"goto gagal {q!r}: {type(e).__name__}")
                had_error = True
                await asyncio.sleep(3)
                continue
            cards = []
            body = ""
            saw_nores = 0
            for attempt in range(16):
                try:
                    cards = await page.evaluate(JS_CARDS)
                    body = await page.inner_text("body")
                except Exception:
                    cards, body = [], ""
                if cards:
                    break
                low = body.lower()
                if "just a moment" in low or "verify you are human" in low or "checking your browser" in low:
                    await page.wait_for_timeout(1500)
                    continue
                if "no results found" in low:
                    saw_nores += 1
                    if saw_nores >= 4:
                        break  # beneran kosong (udah dicek 4x selama ~5 detik)
                else:
                    saw_nores = 0
                await page.wait_for_timeout(1200)
            if cards:
                card = choose_card(cards, word, q)
                if card:
                    return q, card, None
                break  # ada hasil tapi tidak ada yang cocok, coba kandidat lain
            if saw_nores >= 4:
                break  # query ini memang kosong, coba kandidat lain
            # halaman gagal dimuat / masih challenge Cloudflare
            had_error = True
            await asyncio.sleep(3)
        await asyncio.sleep(0.25)
    return None, None, ("error" if had_error else "nores")


def download_image(img_url, jpg_path):
    req = urllib.request.Request(img_url, headers={"User-Agent": UA})
    raw = urllib.request.urlopen(req, timeout=40).read()
    im = Image.open(io.BytesIO(raw))
    im.convert("RGB").save(jpg_path, "JPEG", quality=85)


def esc(s):
    return html.escape(s or "", quote=False)


def bold_target(en, word, extra=None):
    e = esc(en)
    base = clean_word(word)
    variants = [v for v in _target_variants(word) if v]
    if extra:
        qv = clean_word(extra).lower()
        if qv and qv not in variants:
            variants.append(qv)
        for tok in re.findall(r"[a-z][a-z'-]+", qv):
            tok = tok.strip("'-")
            if len(tok) >= 3 and tok not in variants:
                variants.append(tok)
    for v in variants:
        esc_pat = re.escape(v).replace(r"\ ", r"\s+").replace(r"\-", r"[-\s]?")
        pat = r"(?<![A-Za-z])(" + esc_pat + r"(?:s|es|ed|d|ing)?)(?![A-Za-z])"
        m = re.search(pat, e, re.I)
        if m:
            return e[:m.start()] + "<b>" + m.group(0) + "</b>" + e[m.end():]
    return e


def make_block(entry, word):
    src = esc(entry.get("media") or "Nadeshiko")
    ep = entry.get("ep")
    tm = entry.get("time")
    meta = src
    if ep and str(ep).strip().lower() not in ("none", ""):
        meta += f" · {ep}"
    if tm:
        meta += f" · {tm}"
    return (
        '<div class="nade-extra" style="margin-top:8px;padding-top:6px;'
        'border-top:1px solid rgba(128,128,128,.35);line-height:1.5;">'
        f'<div style="font-size:0.85em;opacity:0.75;">Nadeshiko · {meta}</div>'
        f'<div style="margin-top:2px;">{bold_target(entry.get("en") or "", word, entry.get("query"))}</div>'
        '</div>'
    )


def build_update(note, entry):
    old_pic = note["picture"].strip()
    nade_img = f'<img src="{entry["jpg"]}">'
    if "nade4000_" in old_pic:
        new_pic = old_pic
    else:
        new_pic = nade_img + old_pic if old_pic else nade_img

    old_notes = note["notes"].strip()
    block = make_block(entry, note["word"])
    if 'class="nade-extra"' in old_notes:
        new_notes = old_notes
    else:
        new_notes = old_notes + block if old_notes else block
    return {"picture": new_pic, "notes": new_notes}


def update_anki(updates):
    actions = [
        {"action": "updateNoteFields", "params": {"note": {"id": nid, "fields": fields}}}
        for nid, fields in updates
    ]
    res = ac("multi", actions=actions)
    errs = [r for r in res if isinstance(r, dict) and r.get("error")]
    if errs:
        log(f"update errors: {len(errs)} contoh {errs[:2]}")
    return len(actions) - len(errs)


def load_map():
    if MAP_PATH.exists():
        try:
            return json.loads(MAP_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_map(m):
    tmp = MAP_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(MAP_PATH)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pages", type=int, default=4)
    ap.add_argument("--delay", type=float, default=0.0)
    args = ap.parse_args()

    notes = load_notes()
    log(f"notes 4000: {len(notes)}")

    word_map = load_map()  # key: word.lower() -> entry (done / nores)
    cache = {k: v for k, v in word_map.items() if v.get("status") == "ok"}
    nores = {k: v for k, v in word_map.items() if v.get("status") == "nores"}

    # note yang belum punya nade4000 di picture/notes
    pending = [n for n in notes if "nade4000_" not in n["picture"] and "nade4000_" not in n["notes"]]
    log(f"pending notes: {len(pending)} | cache ok={len(cache)} nores={len(nores)}")
    if args.limit:
        pending = pending[:args.limit]
    if not pending:
        log("tidak ada yang perlu dikerjakan")
        return

    # unik per kata (lower)
    uniq = {}
    for n in pending:
        key = clean_word(n["word"]).lower()
        uniq.setdefault(key, n["word"])
    todo = [(k, w) for k, w in uniq.items() if k not in cache and k not in nores]
    log(f"kata unik pending: {len(uniq)} | perlu cari: {len(todo)}")

    sem = asyncio.Semaphore(args.pages)
    updates = []
    updated_ids = set()
    done_words = 0
    ok_count = 0
    nores_count = 0
    pending_flush = []
    lock = asyncio.Lock()

    async def flush(force=False):
        nonlocal pending_flush
        if not pending_flush:
            return
        if not force and len(pending_flush) < 150:
            return
        batch = pending_flush[:]
        pending_flush = []
        n = await asyncio.to_thread(update_anki, batch)
        log(f"update Anki batch: {n}/{len(batch)} (total ok={ok_count})")

    def apply_note(note):
        """Kembalikan True kalau note ini dapat diupdate."""
        nonlocal ok_count, nores_count
        key = clean_word(note["word"]).lower()
        entry = cache.get(key)
        if not entry:
            return False
        fields = build_update(note, entry)
        pending_flush.append((note["nid"], fields))
        updated_ids.add(note["nid"])
        ok_count += 1
        return True

    # pertama: note yang katanya sudah ada di cache/nores
    remaining = []
    for n in pending:
        key = clean_word(n["word"]).lower()
        if key in cache:
            apply_note(n)
        elif key in nores:
            nores_count += 1
        else:
            remaining.append(n)
    await flush(force=True)

    # kelompokkan note per kata unik untuk diproses
    groups = {}
    for n in remaining:
        key = clean_word(n["word"]).lower()
        groups.setdefault(key, []).append(n)
    group_items = list(groups.items())
    if args.limit:
        pass

    if group_items:
        async with async_playwright() as p:
            ctx = await p.chromium.launch_persistent_context(
                PROFILE, channel="chrome", headless=False,
                args=["--disable-blink-features=AutomationControlled", "--window-size=1100,800"],
                locale="en-US", viewport={"width": 1100, "height": 800},
            )
            pages = [ctx.pages[0] if ctx.pages else await ctx.new_page()]
            for _ in range(max(0, args.pages - 1)):
                pages.append(await ctx.new_page())

            async def process(key, word, page):
                nonlocal done_words, ok_count, nores_count
                async with sem:
                    cands = query_candidates(word)
                    q, card, st = await search_word(page, cands, word)
                    if not card:
                        async with lock:
                            if st == "error":
                                word_map[key] = {"word": word, "status": "error", "queries": cands}
                                log(f"ERROR halaman {word!r} (akan diulang)")
                            else:
                                word_map[key] = {"word": word, "status": "nores", "queries": cands}
                                nores_count += len(groups[key])
                            done_words += 1
                            if done_words % 25 == 0:
                                save_map(word_map)
                                log(f"progres {done_words}/{len(group_items)} ok={ok_count} nores={nores_count}")
                        return
                    h = hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
                    jpg = f"nade4000_{h}.jpg"
                    jpg_path = MEDIA / jpg
                    try:
                        if not (jpg_path.exists() and jpg_path.stat().st_size > 1000):
                            await asyncio.to_thread(download_image, card["img"], jpg_path)
                    except Exception as e:
                        log(f"download gagal {word!r}: {type(e).__name__} {str(e)[:80]}")
                        try:
                            await asyncio.to_thread(download_image, card["img"], jpg_path)
                        except Exception as e2:
                            async with lock:
                                word_map[key] = {"word": word, "status": "dlfail", "error": str(e2)[:120], "query": q}
                                done_words += 1
                                save_map(word_map)
                            return
                    entry = {
                        "word": word,
                        "status": "ok",
                        "query": q,
                        "jpg": jpg,
                        "img_url": card["img"],
                        "en": card.get("en") or "",
                        "media": card.get("media") or "",
                        "ep": card.get("ep"),
                        "time": card.get("time") or "",
                    }
                    async with lock:
                        cache[key] = entry
                        word_map[key] = entry
                        for n in groups[key]:
                            apply_note(n)
                        done_words += 1
                        if done_words % 10 == 0:
                            save_map(word_map)
                            await flush()
                        if done_words % 25 == 0:
                            log(f"progres {done_words}/{len(group_items)} ok={ok_count} nores={nores_count} | terakhir {word} -> {q}")

            queue = asyncio.Queue()
            for key, ns in group_items:
                queue.put_nowait((key, ns[0]["word"]))

            async def worker(page):
                while True:
                    try:
                        key, word = queue.get_nowait()
                    except asyncio.QueueEmpty:
                        return
                    try:
                        await process(key, word, page)
                    finally:
                        queue.task_done()
                    if args.delay:
                        await asyncio.sleep(args.delay)

            await asyncio.gather(*[worker(p) for p in pages])
            await flush(force=True)
            await ctx.close()

    # final: pastikan semua note yang punya cache sudah terupdate (mis. note duplikat / sisa)
    await flush(force=True)
    # cek note yang belum terupdate tapi ada di cache (kalau ada yang terlewat)
    missing = [n for n in notes if n["nid"] not in updated_ids
               and "nade4000_" not in n["picture"] and "nade4000_" not in n["notes"]
               and clean_word(n["word"]).lower() in cache]
    if missing:
        log(f"final pass: {len(missing)} note dari cache")
        batch = []
        for n in missing:
            entry = cache[clean_word(n["word"]).lower()]
            batch.append((n["nid"], build_update(n, entry)))
            if len(batch) >= 150:
                update_anki(batch)
                batch = []
        if batch:
            update_anki(batch)
    save_map(word_map)
    log(f"SELESAI ok_notes={ok_count} nores_notes={nores_count} total_map={len(word_map)}")


if __name__ == "__main__":
    asyncio.run(main())
