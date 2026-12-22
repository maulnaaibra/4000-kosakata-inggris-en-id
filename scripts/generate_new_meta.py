"""Generate metadata lengkap untuk 129 kata tambahan (biar deck 4000 jadi 4000).

Input : new_words_nade.json (hasil mining Nadeshiko, status ok)
Output: new_words_meta.json (key word.lower() -> {sentenceId, ipa, pos, senses, explanation, verbForms, nounForms, formsNote})
"""
import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = os.environ.get("LLM_API_URL", "http://127.0.0.1:20128/v1/chat/completions")
KEY = os.environ.get("LLM_API_KEY", "")
MODEL = os.environ.get("LLM_MODEL", "deepseek-v4.1-flash")
ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(ROOT), "data")
OUT = os.path.join(DATA, "new_words_meta.json")


def chat(messages, max_tokens=8000, temperature=0.3):
    payload = {"model": MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens, "stream": False}
    req = urllib.request.Request(API, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    with urllib.request.urlopen(req, timeout=300) as r:
        raw = r.read().decode("utf-8")
    obj, _ = json.JSONDecoder().raw_decode(raw.lstrip())
    return obj["choices"][0]["message"]["content"]


def parse_json(s):
    s = (s or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
        s = s.strip()
    return json.JSONDecoder().raw_decode(s)[0]


SYS = (
    "You are an English-Indonesian dictionary editor and Anki card author for Indonesian elementary school children (kelas 4-6 SD). "
    "Each input item has id, English word, short Indonesian translation, pos_hint, and nadeshiko_sentence (an English sentence from anime using the word). "
    "For each item produce an object with:\n"
    "- \"sentenceId\": natural Indonesian translation of nadeshiko_sentence (plain text).\n"
    "- \"ipa\": IPA pronunciation of the word WITHOUT slashes (e.g. əˈɡriː).\n"
    "- \"pos\": part of speech in Indonesian lowercase (e.g. kata benda, kata kerja, kata sifat, kata keterangan; can combine like \"kata benda (kata kerja)\").\n"
    "- \"senses\": array of 2-3 objects ordered most common first, each {\"meaning\": short Indonesian meaning 2-7 words, \"example\": natural English sentence 8-16 words using the word in that sense, \"exampleId\": accurate natural Indonesian translation of the example}. "
    "The first sense MUST match the meaning of the word as used in nadeshiko_sentence/translation. Plain text only, no HTML/markdown.\n"
    "- \"explanation\": VERY easy-to-understand Indonesian explanation like for a 10-year-old child: 2-3 short simple everyday sentences (20-40 words), no difficult words or grammar jargon. Explain what the word means and what it is used for / when people use it, with an easy everyday example situation. Do not just repeat the list of meanings.\n"
    "- If the word is a verb (or commonly used as a verb): \"verbForms\": {\"v1\": base, \"v2\": simple past, \"v3\": past participle, \"ving\": -ing form, \"vs\": third-person singular -s/-es} using correct English forms (including irregular verbs), else null.\n"
    "- If the word is a noun (or commonly used as a noun): \"nounForms\": {\"singular\": singular, \"plural\": plural or \"-\" if uncountable}, else null.\n"
    "- \"formsNote\": one very simple Indonesian sentence for a child explaining how the word changes (e.g. \"Kata kerja beraturan: tambah -ed untuk kejadian yang sudah lewat.\", \"Untuk banyak, tambah -s: book jadi books.\", \"Tidak bisa dihitung, jadi tidak pakai -s.\"). If the word is both noun and verb, briefly mention both. If neither verb nor noun, null.\n"
    "Return ONLY a valid minified JSON object keyed by exact id strings, each value the object above. No commentary."
)


def work(chunk):
    res = {}
    for attempt in range(1, 5):
        try:
            c = chat([{"role": "system", "content": SYS}, {"role": "user", "content": json.dumps(chunk, ensure_ascii=False)}], max_tokens=12000)
            out = parse_json(c)
            if not isinstance(out, dict):
                raise ValueError("not dict")
            good = {}
            for it in chunk:
                v = out.get(it["id"])
                if not isinstance(v, dict):
                    continue
                senses = []
                for s in (v.get("senses") or [])[:3]:
                    if isinstance(s, dict) and str(s.get("meaning") or "").strip() and str(s.get("example") or "").strip() and str(s.get("exampleId") or "").strip():
                        senses.append({"meaning": s["meaning"].strip(), "example": s["example"].strip(), "exampleId": s["exampleId"].strip()})
                if not senses:
                    continue
                vf = v.get("verbForms")
                if isinstance(vf, dict):
                    vf = {k: str(vf.get(k) or "").strip() for k in ("v1", "v2", "v3", "ving", "vs")}
                    if not all(vf.values()):
                        vf = None
                else:
                    vf = None
                nf = v.get("nounForms")
                if isinstance(nf, dict):
                    nf = {"singular": str(nf.get("singular") or "").strip(), "plural": str(nf.get("plural") or "").strip()}
                    if not nf["singular"] or not nf["plural"]:
                        nf = None
                else:
                    nf = None
                fn = v.get("formsNote")
                fn = fn.strip() if isinstance(fn, str) and fn.strip() else None
                good[it["id"]] = {
                    "sentenceId": str(v.get("sentenceId") or "").strip(),
                    "ipa": str(v.get("ipa") or "").strip().strip("/[]"),
                    "pos": str(v.get("pos") or "kata").strip(),
                    "senses": senses,
                    "explanation": str(v.get("explanation") or "").strip(),
                    "verbForms": vf,
                    "nounForms": nf,
                    "formsNote": fn,
                }
            res.update(good)
            if len(good) == len(chunk):
                return res
            print("partial", len(good), "/", len(chunk), "missing", [x["word"] for x in chunk if x["id"] not in good][:6], flush=True)
            return res
        except Exception as e:
            print("retry", attempt, repr(e)[:160], flush=True)
            time.sleep(2 * attempt)
    return res


def main():
    nade = json.load(open(os.path.join(DATA, "new_words_nade.json"), encoding="utf-8"))
    ok = [v for v in nade.values() if v.get("status") == "ok"]
    ok.sort(key=lambda v: v["word"].lower())
    print("kata ok:", len(ok), flush=True)
    items = []
    for v in ok:
        w = v["word"].strip()
        items.append({
            "id": w.lower(),
            "word": w,
            "translation": v.get("translation") or "",
            "pos_hint": v.get("pos_hint") or "",
            "nadeshiko_sentence": re.sub(r"<[^>]+>", "", v.get("en") or "").strip(),
        })
    ckpt = os.path.join(DATA, "new_words_meta_batches.jsonl")
    done = {}
    if os.path.exists(ckpt):
        for line in open(ckpt, encoding="utf-8"):
            line = line.strip()
            if line:
                try:
                    done.update(json.loads(line)["data"])
                except Exception:
                    pass
    print("checkpoint", len(done), flush=True)
    todo = [it for it in items if it["id"] not in done or not done[it["id"]].get("explanation") or not done[it["id"]].get("senses")]
    print("todo", len(todo), flush=True)
    lock = __import__("threading").Lock()
    CH = 6
    chunks = [todo[i:i + CH] for i in range(0, len(todo), CH)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for out in ex.map(work, chunks):
            if out:
                with lock:
                    done.update(out)
                    with open(ckpt, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"data": out}, ensure_ascii=False) + "\n")
            print("progress", len(done), "/", len(items), flush=True)
    missing = [it for it in items if it["id"] not in done or not done[it["id"]].get("explanation") or not done[it["id"]].get("senses")]
    if missing:
        print("second pass", len(missing), flush=True)
        small = [missing[i:i + 3] for i in range(0, len(missing), 3)]
        with ThreadPoolExecutor(max_workers=4) as ex:
            for out in ex.map(work, small):
                if out:
                    with lock:
                        done.update(out)
                        with open(ckpt, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"data": out}, ensure_ascii=False) + "\n")
    final = {k: done[k] for k in (it["id"] for it in items) if k in done}
    json.dump(final, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    missing = [it["word"] for it in items if it["id"] not in final or not final[it["id"]].get("sentenceId") or not final[it["id"]].get("ipa")]
    print("DONE", len(final), "missing/incomplete", len(missing), missing[:20], flush=True)


if __name__ == "__main__":
    main()
