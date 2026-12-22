import json, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

API=os.environ.get("LLM_API_URL","http://127.0.0.1:20128/v1/chat/completions")
KEY=os.environ.get("LLM_API_KEY","")
MODEL=os.environ.get("LLM_MODEL","deepseek-v4.1-flash")
wd=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"data")

def chat(messages, max_tokens=8000, temperature=0.3):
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

src=json.load(open(os.path.join(wd,"source_notes.json"),encoding="utf-8"))
src.sort(key=lambda n:(n["bookIndex"],n["noteId"]))
items=[]
for n in src:
    f=n["fields"]
    word=(f.get("Word") or f.get("English") or "").strip()
    kata=(f.get("Kata") or f.get("Indonesia") or "").strip()
    meaning=re.sub(r"<[^>]+>","",(f.get("Meaning") or "")).strip()
    arti=re.sub(r"<[^>]+>","",(f.get("Arti") or f.get("Indonesia") or "")).strip()
    example=re.sub(r"<[^>]+>","",(f.get("Example") or "")).strip()
    contoh=re.sub(r"<[^>]+>","",(f.get("Contoh") or "")).strip()
    items.append({"id":str(n["noteId"]),"word":word,"book":n["book"],"translation":kata,"existing_en":meaning,"existing_id":arti,"example":example,"example_id":contoh})
print("items", len(items), flush=True)

ckpt=os.path.join(wd,"senses_batches.jsonl")
done={}
if os.path.exists(ckpt):
    for line in open(ckpt,encoding="utf-8"):
        line=line.strip()
        if line:
            try: done.update(json.loads(line)["data"])
            except Exception: pass
print("already done", len(done), flush=True)
todo=[it for it in items if it["id"] not in done]
print("todo", len(todo), flush=True)

sys_p=("You are a bilingual English-Indonesian dictionary editor and Anki card author. "
"Each input item has id, English word, existing Indonesian translation, existing English meaning, existing Indonesian explanation, and an example sentence. "
"For each item, create a concise dictionary entry in the style of a learner dictionary: "
"{\"pos\": part of speech in Indonesian lowercase (e.g. \"kata kerja\", \"kata benda\", \"kata sifat\", \"kata keterangan\"; can combine like \"kata benda (kata keterangan)\"), "
"\"senses\": array of 2-3 objects, ordered most common/context-relevant first, each {\"meaning\": short Indonesian meaning (2-7 words), \"example\": natural English sentence (8-16 words) using the word in that sense, \"exampleId\": accurate natural Indonesian translation of the example sentence}}. "
"Make the first sense match the existing translation/context of the item. Use plain text only (no HTML, no markdown). Do not write English definitions. "
"Return ONLY a valid minified JSON object keyed by the exact id strings. No commentary.")
print("prompt ready", flush=True)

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
                if isinstance(v,dict) and v.get("senses"):
                    senses=[]
                    for s in v["senses"][:3]:
                        if isinstance(s,dict) and s.get("meaning") and s.get("example") and s.get("exampleId"):
                            senses.append({"meaning":s["meaning"].strip(),"example":s["example"].strip(),"exampleId":s["exampleId"].strip()})
                    if senses:
                        good[it["id"]]={"pos":(v.get("pos") or "kata").strip(),"senses":senses,"word":it["word"]}
            res.update(good)
            if len(good)==len(chunk): return res
            print("partial", len(good), "/", len(chunk), "missing", [x["word"] for x in chunk if x["id"] not in good][:6], flush=True)
            return res
        except Exception as e:
            print("retry", attempt, repr(e)[:140], flush=True); time.sleep(2*attempt)
    return res

CH=10
chunks=[todo[i:i+CH] for i in range(0,len(todo),CH)]
print("batches", len(chunks), flush=True)
with ThreadPoolExecutor(max_workers=8) as ex:
    for out in ex.map(work, chunks):
        if out:
            with lock:
                done.update(out)
                with open(ckpt,"a",encoding="utf-8") as f:
                    f.write(json.dumps({"data":out},ensure_ascii=False)+"\n")
        n=len(done)
        if n % 200 < CH:
            print("progress", n, "/", len(items), flush=True)
# second pass for missing
missing=[it for it in items if it["id"] not in done]
print("first pass done", len(done), "missing", len(missing), flush=True)
if missing:
    small=[missing[i:i+3] for i in range(0,len(missing),3)]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for out in ex.map(work, small):
            if out:
                done.update(out)
                with open(ckpt,"a",encoding="utf-8") as f:
                    f.write(json.dumps({"data":out},ensure_ascii=False)+"\n")
    missing=[it for it in items if it["id"] not in done]
json.dump(done, open(os.path.join(wd,"senses_4000.json"),"w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("DONE", len(done), "missing", len(missing), [m["word"] for m in missing[:20]], flush=True)
