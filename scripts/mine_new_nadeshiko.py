"""Cari 129 kata tambahan (biar deck 4000 jadi 4000 note) di Nadeshiko.

Input: new_words_curated.json (list {word, translation, pos})
Output: new_words_nade.json  (key word.lower() -> entry)
Foto: collection.media/nade4000_<md5(key)[:10]>.jpg
"""
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mine_4000_nadeshiko as M
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data"
OUT = DATA / "new_words_nade.json"
NEED = int(os.environ.get("NEED", "129"))
DELAY = float(os.environ.get("DELAY", "0.5"))


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def choose_card_better(cards, word, query=None):
    """Pilih kartu yang kalimatnya cukup jelas (4-12 kata), bukan cuma 1 kata."""
    valid = [c for c in cards if c.get("img") and (c.get("en") or "").strip()]
    if not valid:
        return None
    variants = M._target_variants(word)
    if query:
        qv = M.clean_word(query).lower()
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

    def wc(c):
        return len(re.findall(r"[A-Za-z0-9']+", c.get("en") or ""))

    good = [c for c in valid if score(c) < 9]
    if not good:
        return None
    # utamakan 4-12 kata; kalau tidak ada, longgarkan
    mid = [c for c in good if 4 <= wc(c) <= 12]
    if not mid:
        mid = [c for c in good if 2 <= wc(c) <= 16]
    pool = mid or good
    pool.sort(key=lambda c: (score(c), abs(wc(c) - 7), len(c.get("en") or "")))
    return pool[0]


M.choose_card = choose_card_better


def save(d):
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(OUT)


async def main():
    words = json.loads((DATA / "new_words_curated.json").read_text(encoding="utf-8"))
    res = {}
    if OUT.exists():
        try:
            res = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            res = {}
    ok = sum(1 for v in res.values() if v.get("status") == "ok")
    log(f"kandidat={len(words)} sudah_ok={ok} target={NEED}")

    todo = [w for w in words if w["word"].lower() not in res]
    if ok >= NEED or not todo:
        log("tidak ada yang perlu dicari")
        return

    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            M.PROFILE, channel="chrome", headless=False,
            args=["--disable-blink-features=AutomationControlled", "--window-size=1100,800"],
            locale="en-US", viewport={"width": 1100, "height": 800},
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        for idx, item in enumerate(todo, 1):
            if ok >= NEED:
                break
            word = item["word"].strip()
            key = word.lower()
            cands = M.query_candidates(word)
            q, card, st = await M.search_word(page, cands, word)
            if not card:
                res[key] = {"word": word, "status": st, "queries": cands}
                log(f"{idx}/{len(todo)} {word!r} -> {st}")
            else:
                h = hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
                jpg = f"nade4000_{h}.jpg"
                jpg_path = M.MEDIA / jpg
                try:
                    if not (jpg_path.exists() and jpg_path.stat().st_size > 1000):
                        await asyncio.to_thread(M.download_image, card["img"], jpg_path)
                except Exception as e:
                    res[key] = {"word": word, "status": "dlfail", "error": str(e)[:120], "query": q}
                    log(f"{idx}/{len(todo)} {word!r} -> dlfail {type(e).__name__}")
                    save(res)
                    continue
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
                    "translation": item.get("translation") or "",
                    "pos_hint": item.get("pos") or "",
                }
                res[key] = entry
                ok += 1
                log(f"{idx}/{len(todo)} {word!r} -> OK ({q}) ok={ok} | {entry['en'][:60]!r}")
            save(res)
            await asyncio.sleep(DELAY)

        await ctx.close()
    log(f"SELESAI ok={sum(1 for v in res.values() if v.get('status')=='ok')} total={len(res)}")


if __name__ == "__main__":
    asyncio.run(main())
