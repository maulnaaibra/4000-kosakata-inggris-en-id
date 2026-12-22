import json, os, re, html, urllib.request, urllib.error, time

def ask(action, **params):
    data=json.dumps({"action":action,"version":6,"params":params}).encode("utf-8")
    req=urllib.request.Request("http://127.0.0.1:8765",data=data,headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=300) as r: out=json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8',errors='replace')[:300]}")
    if out.get("error"): raise RuntimeError(out["error"])
    return out["result"]

wd=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"data")
src=json.load(open(os.path.join(wd,"source_notes.json"),encoding="utf-8"))
src.sort(key=lambda n:(n["bookIndex"],n["noteId"]))
added=json.load(open(os.path.join(wd,"added_ids.json"),encoding="utf-8"))
senses=json.load(open(os.path.join(wd,"senses_4000.json"),encoding="utf-8"))
assert len(src)==len(added)
COLOR="#0e7c6b"

def hl_example(example, word):
    pat=re.compile(r"(\b"+re.escape(word)+r"[a-z]*\b)", re.I)
    parts=pat.split(example, maxsplit=1) if False else None
    # split with first match only
    m=pat.search(example)
    if not m:
        return html.escape(example, quote=False)
    pre=example[:m.start()]; mid=m.group(1); post=example[m.end():]
    return (html.escape(pre, quote=False)
            + f'<span style="font-weight:700; text-decoration:underline; text-decoration-color:{COLOR}; text-underline-offset:3px;">{html.escape(mid, quote=False)}</span>'
            + html.escape(post, quote=False))

def build_def(entry):
    pos=html.escape((entry.get("pos") or "kata").strip(), quote=False)
    out=[]
    out.append('<div style="text-align: left;" class="yomitan-glossary"><ol><li data-dictionary="Arti &amp; Contoh"><div style="display:block; line-height:1.55;">')
    out.append(f'<div style="margin-bottom:4px;"><span style="display:inline-block; font-size:0.72em; font-weight:700; padding:1px 6px; border-radius:4px; margin:0 4px 5px 0; background:{COLOR}; color:#fff; vertical-align:middle;">{pos}</span></div>')
    word=entry.get("word","")
    for i,s in enumerate(entry.get("senses",[]),1):
        meaning=html.escape((s.get("meaning") or "").strip(), quote=False)
        ex=hl_example((s.get("example") or "").strip(), word)
        exid=html.escape((s.get("exampleId") or "").strip(), quote=False)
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

updates=[]; missing=[]
for n,a in zip(src,added):
    e=senses.get(str(n["noteId"]))
    if not e:
        missing.append(n["noteId"]); continue
    f=n["fields"]; word=(f.get("Word") or f.get("English") or "").strip()
    e=dict(e); e["word"]=word
    updates.append({"id":a["noteId"],"fields":{"definition":build_def(e)}})
print("updates", len(updates), "missing", len(missing), flush=True)
if missing: raise SystemExit("missing senses")
print("sample:", updates[0]["fields"]["definition"][:700], flush=True)
CH=100
for i in range(0,len(updates),CH):
    actions=[{"action":"updateNoteFields","params":{"note":u}} for u in updates[i:i+CH]]
    res=ask("multi", actions=actions)
    errs=[r for r in res if r is not None]
    if errs: print("errors at", i, errs[:2], flush=True)
    if (i//CH)%10==0 or i+CH>=len(updates):
        print("progress", min(i+CH,len(updates)), "/", len(updates), flush=True)
print("DONE", flush=True)
