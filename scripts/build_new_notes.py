"""Bangun 129 note baru (kata tambahan) lalu masukkan ke Anki supaya deck 4000 pas 4000 note.

Input : new_words_nade.json (Nadeshiko ok) + new_words_meta.json (LLM)
Output: 129 note Senren baru di Part 1-4 (masing-masing jadi 1000 note)
Audio : edge-tts (kata + kalimat) -> collection.media/nade4000new_<hash>_word.mp3 / _sentence.mp3
"""
import asyncio
import hashlib
import html
import json
import os
import re
import time
import urllib.request

import edge_tts

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(ROOT), "data")
MEDIA = os.environ.get("ANKI_MEDIA", os.path.join(os.environ.get("APPDATA", ""), "Anki2", "User 1", "collection.media"))
API = os.environ.get("ANKI_URL", "http://127.0.0.1:8765")
DECK = os.environ.get("ANKI_DECK", "4000 Kosakata Inggris — Indonesia (A1–B1)")
COLOR = "#0e7c6b"
MARK = 'data-note="penjelasan"'
NEED = 129

FIELDS = ["word", "reading", "sentence", "sentenceFurigana", "sentenceTranslation", "sentenceCard", "audioCard",
          "notes", "hint", "picture", "wordAudio", "sentenceAudio", "selectionText", "definition", "glossary",
          "pitchAccents", "pitchPositions", "pitchCategories", "frequencies", "freqSort", "miscInfo",
          "dictionaryPreference", "wallpaper", "example"]


def ask(action, **params):
    data = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(API, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        out = json.loads(r.read().decode("utf-8"))
    if out.get("error"):
        raise RuntimeError(out["error"])
    return out["result"]


def esc(s):
    return html.escape(s or "", quote=False)


def bold_target(en, word):
    e = esc(en)
    w = re.sub(r"<[^>]+>", " ", word or "").strip().lower()
    if not w:
        return e
    stem = re.sub(r"(?:s|es|e|d|ed|ing)$", "", w)
    variants = [w]
    if len(stem) >= 3 and stem != w:
        variants.append(stem)
    for v in variants:
        esc_pat = re.escape(v).replace(r"\ ", r"\s+").replace(r"\-", r"[-\s]?")
        pat = r"(?<![A-Za-z])(" + esc_pat + r"(?:s|es|ed|d|ing)?)(?![A-Za-z])"
        m = re.search(pat, e, re.I)
        if m:
            return e[:m.start()] + "<b>" + m.group(0) + "</b>" + e[m.end():]
    return e


def hl_example(example, word):
    pat = re.compile(r"(\b" + re.escape(word) + r"[a-z]*\b)", re.I)
    m = pat.search(example)
    if not m:
        return esc(example)
    pre, mid, post = example[:m.start()], example[m.start():m.end()], example[m.end():]
    return (esc(pre)
            + f'<span style="font-weight:700; text-decoration:underline; text-decoration-color:{COLOR}; text-underline-offset:3px;">{esc(mid)}</span>'
            + esc(post))


def build_def(entry):
    pos = esc((entry.get("pos") or "kata").strip())
    out = []
    out.append('<div style="text-align: left;" class="yomitan-glossary"><ol><li data-dictionary="Arti &amp; Contoh"><div style="display:block; line-height:1.55;">')
    out.append(f'<div style="margin-bottom:4px;"><span style="display:inline-block; font-size:0.72em; font-weight:700; padding:1px 6px; border-radius:4px; margin:0 4px 5px 0; background:{COLOR}; color:#fff; vertical-align:middle;">{pos}</span></div>')
    word = entry.get("word", "")
    for i, s in enumerate(entry.get("senses", []), 1):
        meaning = esc((s.get("meaning") or "").strip())
        ex = hl_example((s.get("example") or "").strip(), word)
        exid = esc((s.get("exampleId") or "").strip())
        out.append(
            '<div style="margin-bottom:8px;">'
            f'<div><span style="display:inline-block; min-width:1.35em; text-align:center; font-size:0.74em; font-weight:700; padding:1px 5px; border-radius:4px; margin-right:6px; background:{COLOR}; color:#fff; vertical-align:baseline;">{i}</span>'
            f'<span style="font-weight:700;">{meaning}</span></div>'
            f'<div style="margin:4px 0 2px 24px; padding:5px 9px; border-left:3px solid {COLOR}; background:rgba(128,128,128,0.11); border-radius:4px; font-size:0.88em;">'
            f'<div>{ex}</div>'
            f'<div style="opacity:0.78; font-size:0.92em; margin-top:2px;">&rarr; {exid}</div>'
            '</div></div>'
        )
    out.append('</div></li></ol></div>')
    return "".join(out)


def build_explanation(entry):
    exp = esc((entry.get("explanation") or "").strip())
    out = [f'<div {MARK} style="margin-top:10px; padding:8px 10px; border-radius:6px; background:rgba(14,124,107,0.13); border-left:3px solid {COLOR};">']
    out.append(f'<div style="font-size:0.72em; font-weight:700; letter-spacing:0.02em; color:{COLOR}; margin-bottom:3px;">PENJELASAN &amp; PENGGUNAAN</div>')
    out.append(f'<div style="font-size:0.92em; line-height:1.5;">{exp}</div>')
    vf = entry.get("verbForms")
    if isinstance(vf, dict) and vf.get("v1"):
        parts = []
        for k, lab in [("v1", "V1"), ("v2", "V2"), ("v3", "V3"), ("ving", "V-ing"), ("vs", "V-s")]:
            if vf.get(k):
                parts.append(f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">{lab}</b> {esc(vf[k])}</span>')
        if parts:
            out.append('<div style="margin-top:6px; font-size:0.86em; line-height:1.6;"><span style="font-weight:700; color:' + COLOR + ';">Perubahan kata kerja:</span><br>' + ''.join(parts) + '</div>')
    nf = entry.get("nounForms")
    if isinstance(nf, dict) and nf.get("singular"):
        parts = [f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">Tunggal</b> {esc(nf["singular"])}</span>']
        plural = (nf.get("plural") or "").strip()
        if plural and plural != "-":
            parts.append(f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">Jamak</b> {esc(plural)}</span>')
        out.append('<div style="margin-top:6px; font-size:0.86em; line-height:1.6;"><span style="font-weight:700; color:' + COLOR + ';">Bentuk kata benda:</span><br>' + ''.join(parts) + '</div>')
    fn = (entry.get("formsNote") or "").strip()
    if fn:
        out.append(f'<div style="margin-top:4px; font-size:0.86em; line-height:1.45; opacity:0.9;">{esc(fn)}</div>')
    out.append('</div>')
    return "".join(out)


def make_nade_block(entry, word):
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
        f'<div style="margin-top:2px;">{bold_target(entry.get("en") or "", word)}</div>'
        '</div>'
    )


async def tts(text, path):
    c = edge_tts.Communicate(text, "en-US-AriaNeural")
    await c.save(path)


def ensure_audio(word, sentence, h):
    wfile = f"nade4000new_{h}_word.mp3"
    sfile = f"nade4000new_{h}_sentence.mp3"
    wp, sp = os.path.join(MEDIA, wfile), os.path.join(MEDIA, sfile)
    for path, text in [(wp, word), (sp, sentence)]:
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        for attempt in range(1, 5):
            try:
                asyncio.run(tts(text, path))
                if os.path.getsize(path) > 1000:
                    break
            except Exception as e:
                print("tts retry", word, attempt, repr(e)[:100], flush=True)
                time.sleep(2 * attempt)
        else:
            raise RuntimeError(f"tts failed: {word}")
    return wfile, sfile


def main():
    nade = json.load(open(os.path.join(DATA, "new_words_nade.json"), encoding="utf-8"))
    meta = json.load(open(os.path.join(DATA, "new_words_meta.json"), encoding="utf-8"))
    ok = [v for v in nade.values() if v.get("status") == "ok"]
    ok.sort(key=lambda v: v["word"].lower())
    print("nade ok", len(ok), "meta", len(meta), flush=True)
    if len(ok) != NEED:
        raise SystemExit(f"butuh {NEED} kata ok, ada {len(ok)}")

    # hitung kondisi part sekarang
    parent = DECK
    part_decks = [f"{parent}::Part {i}" for i in range(1, 5)]
    counts = []
    for d in part_decks:
        ids = ask("findNotes", query=f'deck:"{d}"')
        counts.append(len(ids))
    print("part counts before", counts, flush=True)
    additions = [1000 - c for c in counts]
    if sum(additions) != NEED or any(a < 0 for a in additions):
        raise SystemExit(f"part counts tidak sesuai target: {counts} -> {additions}")
    targets = []
    for d, n in zip(part_decks, additions):
        targets.extend([d] * n)
    assert len(targets) == NEED

    # cek kata belum ada di deck
    existing = set()
    ids = ask("findNotes", query=f'deck:"{parent}"')
    for i in range(0, len(ids), 400):
        for info in ask("notesInfo", notes=ids[i:i + 400]):
            w = info["fields"]["word"]["value"].strip().lower()
            existing.add(w)
            for part in re.split(r"\s*(?:,|/)\s*", w):
                existing.add(part.strip())
    dup = [v["word"] for v in ok if v["word"].lower() in existing]
    if dup:
        raise SystemExit(f"kata sudah ada di deck: {dup}")

    notes_payload = []
    for v, deck in zip(ok, targets):
        word = v["word"].strip()
        key = word.lower()
        m = meta.get(key)
        if not m:
            raise SystemExit(f"meta hilang untuk {word}")
        h = hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
        en = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", v.get("en") or "")).strip()
        if not en:
            raise SystemExit(f"sentence kosong untuk {word}")
        wfile, sfile = ensure_audio(word, en, h)
        word_disp = word[0].upper() + word[1:] if word else word
        entry = dict(m)
        entry["word"] = word_disp
        definition = build_def(entry) + build_explanation(entry)
        fields = {k: "" for k in FIELDS}
        fields.update({
            "word": word_disp,
            "reading": m.get("ipa") or "",
            "sentence": bold_target(en, word),
            "sentenceTranslation": m.get("sentenceId") or "",
            "notes": make_nade_block(v, word),
            "picture": f'<img src="{v["jpg"]}">',
            "wordAudio": f"[sound:{wfile}]",
            "sentenceAudio": f"[sound:{sfile}]",
            "definition": definition,
            "miscInfo": "Tambahan",
        })
        notes_payload.append({
            "deckName": deck,
            "modelName": "Senren",
            "fields": fields,
            "tags": [],
            "options": {"allowDuplicate": True, "duplicateScope": "deck"},
        })
    print("siap tambah", len(notes_payload), "note", flush=True)
    print("contoh:", notes_payload[0]["fields"]["word"], notes_payload[0]["deckName"], notes_payload[0]["fields"]["reading"], flush=True)

    added = []
    CH = 25
    for i in range(0, len(notes_payload), CH):
        chunk = notes_payload[i:i + CH]
        res = ask("addNotes", notes=chunk)
        good = [x for x in res if x]
        bad = len(chunk) - len(good)
        added.extend(good)
        print(f"addNotes {min(i+CH, len(notes_payload))}/{len(notes_payload)} ok={len(good)} bad={bad}", flush=True)
        if bad:
            print("  hasil:", res, flush=True)
    print("DONE added", len(added), flush=True)


if __name__ == "__main__":
    main()
