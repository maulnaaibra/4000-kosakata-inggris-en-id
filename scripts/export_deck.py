"""Export deck 4000 ke file .apkg (tanpa jadwal, dengan media).

Pakai: python export_deck.py [output.apkg]
"""
import json
import os
import time
import urllib.request

API = os.environ.get("ANKI_URL", "http://127.0.0.1:8765")
DECK = os.environ.get("ANKI_DECK", "4000 Kosakata Inggris — Indonesia (A1–B1)")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ask(action, **params):
    data = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    req = urllib.request.Request(API, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        out = json.loads(r.read().decode("utf-8"))
    if out.get("error"):
        raise RuntimeError(out["error"])
    return out["result"]


def main():
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "4000-kosakata-inggris-en-id.apkg")
    if os.path.exists(path):
        os.remove(path)
    t = time.time()
    ok = ask("exportPackage", deck=DECK, path=path, includeSched=False, includeMedia=True)
    print("export result", ok, "time", round(time.time() - t, 1),
          "size", os.path.getsize(path) if os.path.exists(path) else None)


if __name__ == "__main__":
    main()
