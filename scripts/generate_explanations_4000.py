import json, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

API=os.environ.get("LLM_API_URL","http://127.0.0.1:20128/v1/chat/completions")
KEY=os.environ.get("LLM_API_KEY","")
MODEL=os.environ.get("LLM_MODEL","deepseek-v4.1-flash")
wd=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"data")
DECK=os.environ.get("ANKI_DECK","4000 Kosakata Inggris — Indonesia (A1–B1)")

def ask(action, **params):
    data=json.dumps({"action":action,"version":6,"params":params}).encode("utf-8")
    req=urllib.request.Request("http://127.0.0.1:8765",data=data,headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=300) as r: out=json.loads(r.read().decode("utf-8"))
    if out.get("error"): raise RuntimeError(out["error"])
    return out["result"]

def chat(messages, max_tokens=6000, temperature=0.3):
    payload={"model":MODEL,"messages":messages,"temperature":temperature,"max_tokens":max_tokens,"stream":False}
    req=urllib.request.Request(API,data=json.dumps(payload).encode("utf-8"),headers={"Content-Type":"application/json","Authorization":"Bearer "+KEY})
    with urllib.request.urlopen(req,timeout=300) as r: raw=r.read().decode("utf-8")
    obj,_=json.JSONDecoder().raw_decode(raw.lstrip())
    return obj["choices"][0]["message"]["content"]

def parse_json(s):
    s=s.strip()
    if s.startswith("```"):
        s=s.split("\n",1)[1] if "\n" in s else s
        if s.rstrip().endswith("```"): s=s.rstrip()[:-3]
        s=s.strip()
    return json.JSONDecoder().raw_decode(s)[0]

# ambil kata + pos + arti dari deck saat ini
ids=ask("findNotes", query=f'deck:"{DECK}"')
notes=[]
for i in range(0,len(ids),400):
    notes.extend(ask("notesInfo", notes=ids[i:i+400]))

def parse_def(defn):
    pos=""
    m=re.search(r'background:#0e7c6b;[^>]*>([^<]+)</span>', defn)
    if m: pos=re.sub(r"<[^>]+>","",m.group(1)).strip()
    means=re.findall(r'<span style="font-weight:700;">([^<]+)</span>', defn)
    return pos, [re.sub(r"<[^>]+>","",x).strip() for x in means][:4]

items={}
for info in notes:
    f=info["fields"]; word=f["word"]["value"].strip()
    key=word.lower()
    if key in items: continue
    pos, means = parse_def(f["definition"]["value"])
    items[key]={"id":key,"word":word,"pos":pos,"meanings":means}

items_list=list(items.values())
print("unique words", len(items_list), flush=True)

def is_new(v):
    return isinstance(v,dict) and bool((v.get("explanation") or "").strip()) and "nounForms" in v and "formsNote" in v

ckpt=os.path.join(wd,"explanations_batches.jsonl")
done={}
if os.path.exists(ckpt):
    for line in open(ckpt,encoding="utf-8"):
        line=line.strip()
        if line:
            try: done.update(json.loads(line)["data"])
            except Exception: pass
print("already done", len(done), "valid", sum(1 for k,v in done.items() if k in items and is_new(v)), flush=True)
todo=[it for it in items_list if not is_new(done.get(it["id"]))]
print("todo", len(todo), flush=True)

sys_p=("You are an English-Indonesian dictionary editor writing explanations for Indonesian elementary school children (kelas 4-6 SD). "
"Each input item has id, English word, pos (part of speech in Indonesian), and meanings (list of Indonesian meanings). "
"Write \"explanation\": a VERY easy-to-understand explanation in Indonesian, like explaining to a 10-year-old child. Use short, simple everyday sentences (2-3 sentences, about 20-40 words), no difficult words or grammar jargon. Explain what the word means and what it is used for / when people use it, with an easy everyday example situation. "
"For function words (articles, prepositions, conjunctions, modal verbs, pronouns), explain simply what they do in a sentence and when to use them. "
"If the word is a verb (pos contains \"kata kerja\" or the word is commonly used as a verb), include \"verbForms\": {\"v1\": base form, \"v2\": simple past, \"v3\": past participle, \"ving\": -ing form, \"vs\": third-person singular -s/-es form} using the correct English forms (including irregular verbs), and \"formsNote\": one very simple Indonesian sentence (like for a child) explaining how the verb changes, e.g. \"Kata kerja beraturan: tambah -ed untuk kejadian yang sudah lewat.\" or for irregular: \"Tidak beraturan: go jadi went untuk lampau, dan gone untuk sudah selesai.\" "
"If the word is a noun (pos contains \"kata benda\"), include \"nounForms\": {\"singular\": singular form, \"plural\": plural form or \"-\" if uncountable}, and \"formsNote\": one very simple Indonesian sentence explaining how to use it for one vs many, e.g. \"Untuk banyak, tambah -s: book jadi books.\" or \"Tidak bisa dihitung, jadi tidak pakai -s.\" "
"For words that are neither verbs nor nouns, set \"verbForms\" and \"nounForms\" to null and \"formsNote\" to null. "
"Plain text only (no HTML, no markdown, no surrounding quotes). Do not just repeat the list of meanings. "
"Return ONLY a valid minified JSON object keyed by exact id strings, each value {\"explanation\": \"...\", \"verbForms\": {...} or null, \"nounForms\": {...} or null, \"formsNote\": \"...\" or null}. No commentary.")

lock=__import__("threading").Lock()
def work(chunk):
    res={}
    for attempt in range(1,5):
        try:
            c=chat([{"role":"system","content":sys_p},{"role":"user","content":json.dumps(chunk,ensure_ascii=False)}], max_tokens=8000)
            out=parse_json(c)
            if not isinstance(out,dict): raise ValueError("not dict")
            good={}
            for it in chunk:
                v=out.get(it["id"])
                if isinstance(v,dict) and isinstance(v.get("explanation"),str) and v["explanation"].strip():
                    vf=v.get("verbForms")
                    if isinstance(vf,dict):
                        vf={k:str(vf.get(k) or "").strip() for k in ("v1","v2","v3","ving","vs")}
                        if not all(vf.values()): vf=None
                    else:
                        vf=None
                    nf=v.get("nounForms")
                    if isinstance(nf,dict):
                        nf={"singular":str(nf.get("singular") or "").strip(),"plural":str(nf.get("plural") or "").strip()}
                        if not nf["singular"] or not nf["plural"]: nf=None
                    else:
                        nf=None
                    fn=v.get("formsNote")
                    fn=fn.strip() if isinstance(fn,str) and fn.strip() else None
                    good[it["id"]]={"explanation":v["explanation"].strip(),"verbForms":vf,"nounForms":nf,"formsNote":fn}
                elif isinstance(v,str) and v.strip():
                    good[it["id"]]={"explanation":v.strip(),"verbForms":None,"nounForms":None,"formsNote":None}
            res.update(good)
            if len(good)==len(chunk): return res
            print("partial", len(good), "/", len(chunk), "missing", [x["word"] for x in chunk if x["id"] not in good][:8], flush=True)
            return res
        except Exception as e:
            print("retry", attempt, repr(e)[:160], flush=True); time.sleep(2*attempt)
    return res

CH=12
chunks=[todo[i:i+CH] for i in range(0,len(todo),CH)]
print("batches", len(chunks), flush=True)
with ThreadPoolExecutor(max_workers=6) as ex:
    for out in ex.map(work, chunks):
        if out:
            with lock:
                done.update(out)
                with open(ckpt,"a",encoding="utf-8") as f:
                    f.write(json.dumps({"data":out},ensure_ascii=False)+"\n")
        n=len(done)
        if n % 150 < CH:
            print("progress", n, "/", len(items_list), flush=True)

missing=[it for it in items_list if not is_new(done.get(it["id"]))]
print("first pass done", len(done), "missing", len(missing), flush=True)
if missing:
    small=[missing[i:i+4] for i in range(0,len(missing),4)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for out in ex.map(work, small):
            if out:
                with lock:
                    done.update(out)
                    with open(ckpt,"a",encoding="utf-8") as f:
                        f.write(json.dumps({"data":out},ensure_ascii=False)+"\n")
    missing=[it for it in items_list if not is_new(done.get(it["id"]))]

final={k:done[k] for k in items if k in done and is_new(done[k])}
json.dump(final, open(os.path.join(wd,"explanations_4000.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", len(final), "missing", len(missing), [m["word"] for m in missing[:20]], flush=True)
