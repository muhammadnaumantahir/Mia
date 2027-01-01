import base64
import io
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

from fastapi import HTTPException
from pypdf import PdfReader
from .index.chunking import chunk_text, ChunkConfig
from .index.knowledge_graph import KnowledgeGraphMemory, Entity, Relation
from .semantic.embeddings import OllamaEmbedder

def db():
    root=Path.home()/".mia"
    root.mkdir(exist_ok=True)
    conn=sqlite3.connect(root/"knowledge.sqlite")
    conn.execute("CREATE TABLE IF NOT EXISTS passages(name TEXT,page INTEGER,seq INTEGER,body TEXT,vector TEXT,PRIMARY KEY(name,page,seq))")
    return conn

def embed(items):
    engine=OllamaEmbedder("nomic-embed-text","http://127.0.0.1:11434",max_parallel=2,timeout_s=12)
    return engine.embed(items).tolist()

def index(name,encoded):
    try:
        raw=base64.b64decode(encoded,validate=True)
        ext=Path(name).suffix.lower()
        if len(raw)>8_000_000:
            raise ValueError()
        if ext==".pdf":
            pdf=PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted or len(pdf.pages)>200:
                raise ValueError()
            pages=[page.extract_text() or "" for page in pdf.pages]
        elif ext in {".txt",".csv",".md",".py",".json"}:
            pages=[raw.decode("utf-8-sig")]
        else:
            raise ValueError()
        if sum(map(len,pages))>1_000_000:
            raise ValueError()
        rows=[(name,i,c.index,c.content) for i,p in enumerate(pages,1)
              for c in chunk_text(p,source=name,config=ChunkConfig(320,40,1))]
        if not 1<=len(rows)<=256:
            raise ValueError()
    except Exception:
        raise HTTPException(422,"Use readable UTF-8 text or a text PDF within the indexing limits.") from None
    try:
        vectors=embed([r[-1] for r in rows])
        if len(vectors)!=len(rows):
            raise ValueError()
    except Exception:
        vectors=[None]*len(rows)
    with closing(db()) as conn,conn:
        conn.execute("DELETE FROM passages WHERE name=?",(name,))
        conn.executemany("INSERT INTO passages VALUES(?,?,?,?,?)",[(*r,json.dumps(v) if v else None) for r,v in zip(rows,vectors)])
    return {"chunks":len(rows),"semantic":bool(vectors[0])}

def words(s):
    return re.findall(r"\w{3,}",s.casefold())

def search(query,semantic=True):
    keys=set(words(query))
    vector=[]
    with closing(db()) as conn:
        if semantic and conn.execute("SELECT 1 FROM passages WHERE vector IS NOT NULL LIMIT 1").fetchone():
            try:
                vector=embed([query])[0]
            except Exception:
                pass
        matches=[]
        for name,page,seq,body,stored in conn.execute("SELECT * FROM passages"):
            v=json.loads(stored) if stored and vector else []
            similarity=sum(x*y for x,y in zip(v,vector)) if len(v)==len(vector) else 0
            overlap=len(keys.intersection(words(body)))
            if overlap or similarity>=0.35:
                matches.append(dict(name=name,page=page,chunk=seq+1,text=body[:1800],score=round(similarity+overlap/max(1,len(keys)),4)))
    return {"mode":"Hybrid" if vector else "Keyword","hits":sorted(matches,key=lambda x:-x["score"])[:6]}

def library(remove=""):
    with closing(db()) as conn,conn:
        if remove:
            conn.execute("DELETE FROM passages WHERE name=?",(remove,))
        return [dict(name=n,chunks=c,semantic=bool(v)) for n,c,v in conn.execute("SELECT name,count(*),count(vector) FROM passages GROUP BY name ORDER BY name")]

def graph(facts):
    # Derive a fresh graph from current sources so forgotten items leave no stale edges.
    counts={}
    with closing(db()) as conn:
        for name,body in conn.execute("SELECT name,body FROM passages"):
            counts.setdefault(name,Counter()).update(words(body))
    for i,fact in enumerate(facts):
        counts[f"Memory {i+1} · {fact[:80]}"]=Counter(words(fact))
    ignored=set("the and this from are with that for you your have has was not into can".split())
    topics=set()
    with closing(KnowledgeGraphMemory(":memory:")) as g:
        for name,counter in counts.items():
            g.add_entity(Entity("s:"+name,"source",name))
            for token,_ in counter.most_common(24):
                if token in ignored or len(token)>45:
                    continue
                if token not in topics:
                    g.add_entity(Entity("t:"+token,"topic",token))
                    topics.add(token)
                g.add_relation(Relation("s:"+name,"t:"+token,"mentions"))
        links=[{"topic":t,"sources":[e.name for e in g.neighbors("t:"+t,direction="in")]} for t in sorted(topics)]
    return sorted(links,key=lambda x:-len(x["sources"]))[:200]
