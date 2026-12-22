import json
import os
import re
import urllib.request

API = os.environ.get("ANKI_URL", "http://127.0.0.1:8765")
DECK = os.environ.get("ANKI_DECK", "4000 Kosakata Inggris — Indonesia (A1–B1)")
MEDIA = os.environ.get("ANKI_MEDIA", os.path.join(os.environ.get("APPDATA", ""), "Anki2", "User 1", "collection.media"))


def ask(action, **params):
    data = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(API, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        out = json.loads(r.read().decode("utf-8"))
    if out.get("error"):
        raise RuntimeError(out["error"])
    return out["result"]


def main():
    total = ask("findNotes", query=f'deck:"{DECK}"')
    print("total notes deck:", len(total))
    for i in range(1, 5):
        d = f"{DECK}::Part {i}"
        print(f"  Part {i}:", len(ask("findNotes", query=f'deck:"{d}"')))
    infos = []
    for i in range(0, len(total), 400):
        infos.extend(ask("notesInfo", notes=total[i:i + 400]))
    new = [x for x in infos if x["fields"]["miscInfo"]["value"].strip() == "Tambahan"]
    print("new notes (Tambahan):", len(new))
    missing_media = []
    bad = []
    for x in infos:
        f = x["fields"]
        for key in ("picture", "wordAudio", "sentenceAudio"):
            for fn in re.findall(r'(?:src="|\[sound:)([^"\]]+)', f[key]["value"]):
                if not os.path.exists(os.path.join(MEDIA, fn)):
                    missing_media.append((f["word"]["value"], key, fn))
        if f["hint"]["value"].strip():
            bad.append((f["word"]["value"], "hint terisi"))
        if "[sound:" in f["notes"]["value"]:
            bad.append((f["word"]["value"], "sound di notes"))
    for x in new:
        f = x["fields"]
        w = f["word"]["value"]
        if not f["reading"]["value"].strip(): bad.append((w, "reading kosong"))
        if not f["sentenceTranslation"]["value"].strip(): bad.append((w, "sentenceTranslation kosong"))
        if "<b>" not in f["sentence"]["value"]: bad.append((w, "sentence tanpa bold"))
        if 'data-dictionary="Arti &amp; Contoh"' not in f["definition"]["value"]: bad.append((w, "definition bukan Arti & Contoh"))
        if 'data-note="penjelasan"' not in f["definition"]["value"]: bad.append((w, "penjelasan hilang"))
        if 'class="nade-extra"' not in f["notes"]["value"]: bad.append((w, "nade-extra hilang"))
        if "nade4000_" not in f["picture"]["value"]: bad.append((w, "foto nade hilang"))
        if "[sound:" not in f["wordAudio"]["value"]: bad.append((w, "wordAudio hilang"))
        if "[sound:" not in f["sentenceAudio"]["value"]: bad.append((w, "sentenceAudio hilang"))
    print("media hilang:", len(missing_media), missing_media[:5])
    print("masalah:", len(bad), bad[:10])
    print("contoh note baru:")
    for x in new[:3]:
        f = x["fields"]
        print(" -", f["word"]["value"], "|", f["reading"]["value"], "|", re.sub(r"<[^>]+>", "", f["sentence"]["value"]), "|", f["miscInfo"]["value"])
        print("   def:", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", f["definition"]["value"]))[:220])
    print("kata baru:", ", ".join(x["fields"]["word"]["value"] for x in new))


if __name__ == "__main__":
    main()
