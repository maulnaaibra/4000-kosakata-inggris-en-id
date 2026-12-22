import json, os, re, html, urllib.request

wd=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"data")
DECK=os.environ.get("ANKI_DECK","4000 Kosakata Inggris — Indonesia (A1–B1)")

def ask(action, **params):
    data=json.dumps({"action":action,"version":6,"params":params}).encode("utf-8")
    req=urllib.request.Request("http://127.0.0.1:8765",data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=300) as r: out=json.loads(r.read().decode("utf-8"))
    if out.get("error"): raise RuntimeError(out["error"])
    return out["result"]

COLOR="#0e7c6b"
MARK='data-note="penjelasan"'

def esc(s):
    return html.escape(s or "", quote=False)

def build_block(entry):
    exp=esc((entry.get("explanation") or "").strip())
    out=[f'<div {MARK} style="margin-top:10px; padding:8px 10px; border-radius:6px; background:rgba(14,124,107,0.13); border-left:3px solid {COLOR};">']
    out.append(f'<div style="font-size:0.72em; font-weight:700; letter-spacing:0.02em; color:{COLOR}; margin-bottom:3px;">PENJELASAN &amp; PENGGUNAAN</div>')
    out.append(f'<div style="font-size:0.92em; line-height:1.5;">{exp}</div>')
    vf=entry.get("verbForms")
    if isinstance(vf,dict) and vf.get("v1"):
        parts=[]
        labels=[("v1","V1"),("v2","V2"),("v3","V3"),("ving","V-ing"),("vs","V-s")]
        for k,lab in labels:
            if vf.get(k):
                parts.append(f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">{lab}</b> {esc(vf[k])}</span>')
        if parts:
            out.append('<div style="margin-top:6px; font-size:0.86em; line-height:1.6;"><span style="font-weight:700; color:'+COLOR+';">Perubahan kata kerja:</span><br>'+''.join(parts)+'</div>')
    nf=entry.get("nounForms")
    if isinstance(nf,dict) and nf.get("singular"):
        parts=[]
        parts.append(f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">Tunggal</b> {esc(nf["singular"])}</span>')
        plural=(nf.get("plural") or "").strip()
        if plural and plural != "-":
            parts.append(f'<span style="display:inline-block; padding:1px 7px; margin:2px 4px 0 0; border-radius:4px; background:rgba(128,128,128,0.16);"><b style="color:{COLOR};">Jamak</b> {esc(plural)}</span>')
        out.append('<div style="margin-top:6px; font-size:0.86em; line-height:1.6;"><span style="font-weight:700; color:'+COLOR+';">Bentuk kata benda:</span><br>'+''.join(parts)+'</div>')
    fn=(entry.get("formsNote") or "").strip()
    if fn:
        out.append(f'<div style="margin-top:4px; font-size:0.86em; line-height:1.45; opacity:0.9;">{esc(fn)}</div>')
    out.append('</div>')
    return ''.join(out)

def insert_block(defn, block):
    if MARK in defn:
        return defn
    # taruh di paling bawah, setelah kotak Arti & Contoh
    return defn + block

def main():
    exps=json.load(open(os.path.join(wd,"explanations_4000.json"),encoding="utf-8"))
    print("explanations loaded", len(exps), flush=True)
    ids=ask("findNotes", query=f'deck:"{DECK}"')
    notes=[]
    for i in range(0,len(ids),400):
        notes.extend(ask("notesInfo", notes=ids[i:i+400]))
    updates=[]; missing=[]; already=0
    for info in notes:
        f=info["fields"]; word=f["word"]["value"].strip(); key=word.lower()
        e=exps.get(key)
        if not e or not (e.get("explanation") or "").strip():
            missing.append(word); continue
        defn=f["definition"]["value"]
        if MARK in defn:
            already+=1; continue
        new_def=insert_block(defn, build_block(e))
        updates.append({"id":info["noteId"],"fields":{"definition":new_def}})
    print("notes", len(notes), "updates", len(updates), "already", already, "missing", len(missing), missing[:20], flush=True)
    if updates:
        print("sample:", updates[0]["fields"]["definition"][-700:], flush=True)
    CH=100; ok=0
    for i in range(0,len(updates),CH):
        actions=[{"action":"updateNoteFields","params":{"note":u}} for u in updates[i:i+CH]]
        res=ask("multi", actions=actions)
        errs=[r for r in res if isinstance(r,dict) and r.get("error")]
        if errs: print("errors at", i, errs[:2], flush=True)
        ok += len(actions)-len(errs)
        if (i//CH)%10==0 or i+CH>=len(updates):
            print("progress", min(i+CH,len(updates)), "/", len(updates), flush=True)
    print("DONE updated", ok, "missing", len(missing), flush=True)

if __name__=="__main__":
    main()
