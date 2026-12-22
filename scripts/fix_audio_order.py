import json, os, urllib.request, re
def ask(action, **params):
    data=json.dumps({"action":action,"version":6,"params":params}).encode()
    req=urllib.request.Request(os.environ.get("ANKI_URL","http://127.0.0.1:8765"),data=data,headers={"Content-Type":"application/json"})
    out=json.loads(urllib.request.urlopen(req,timeout=120).read())
    if out.get("error"): raise RuntimeError(out["error"])
    return out["result"]
DECK=os.environ.get("ANKI_DECK","4000 Kosakata Inggris — Indonesia (A1–B1)")
ids=ask("findNotes", query=f'deck:"{DECK}"')
updates=[]; n_hint=0; n_snd=0
for i in range(0,len(ids),400):
    for info in ask("notesInfo", notes=ids[i:i+400]):
        f=info["fields"]; fields={}
        h=f["hint"]["value"]
        if h.strip():
            fields["hint"]=""; n_hint+=1
        nv=f["notes"]["value"]
        new_nv=re.sub(r'^\s*(?:\[sound:[^\]]+\]\s*)+','',nv)
        if new_nv!=nv:
            fields["notes"]=new_nv; n_snd+=1
        if fields:
            updates.append((info["noteId"], fields))
print("notes to update", len(updates), "hint cleared", n_hint, "sound stripped", n_snd)
total=0
for i in range(0,len(updates),150):
    batch=updates[i:i+150]
    res=ask("multi", actions=[{"action":"updateNoteFields","params":{"note":{"id":nid,"fields":fl}}} for nid,fl in batch])
    errs=[r for r in res if isinstance(r,dict) and r.get("error")]
    if errs: print("ERR", i, len(errs), errs[:1])
    total += len(batch)-len(errs)
print("updated", total)
# verifikasi
info=ask("notesInfo", notes=ids[0])[0]
print("sample", info["fields"]["word"]["value"], "| hint:", repr(info["fields"]["hint"]["value"]), "| notes:", info["fields"]["notes"]["value"][:120])
ci=ask("cardsInfo", cards=ask("findCards", query='nid:'+str(info["noteId"])))[0]
print("Q plays:", re.findall(r'\[anki:play:[^\]]+\]', ci["question"]))
print("A plays:", re.findall(r'\[anki:play:[^\]]+\]', re.sub(r'<style[\s\S]*?</style>|<script[\s\S]*?</script>','',ci["answer"])))
