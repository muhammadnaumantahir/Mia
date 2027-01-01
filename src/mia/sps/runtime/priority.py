"""Reviewed local task classification. Each transition names its exact predecessor."""
import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime
from typing import Literal

from fastapi import APIRouter,HTTPException,Request
from pydantic import BaseModel,Field
from mia.brain import TAG
from mia.integrations.ai.providers.ollama.client import chat
from mia.sps.layers.evolution.modules.capability_creation import generation_messages
from mia.sps.layers.verification.modules.validation.priority_tasks import verify_priority
from mia.sps.layers.verification.modules.sandbox_validation.priority_module import PriorityModule

router=APIRouter()

class Row(BaseModel):
    due:str=Field(default="",max_length=16)
    done:bool

class Operation(BaseModel):
    op:Literal["status","generate","approve","reject","disable","classify"]
    model:str=Field(default="base",pattern=TAG)
    digest:str=""
    head:int=0
    rows:list[Row]=Field(default_factory=list,max_length=2000)

def digest(source,checks):
    return hashlib.sha256((checks["suite_sha256"]+"\0"+source).encode()).hexdigest()

def database():
    root=Path.home()/".mia"
    root.mkdir(exist_ok=True)
    db=sqlite3.connect(root/"priority.db")
    db.row_factory=sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,kind TEXT,source TEXT,digest TEXT,model TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)")
    return db

@router.post("/api/priority")
def priority(q:Operation,request:Request):
    if request.headers.get("x-mia-studio")!="1":
        raise HTTPException(403,"Invalid session request")
    if q.op=="generate":
        if "cloud" in q.model.lower():
            raise HTTPException(400,"Local Ollama model required.")
        try:
            candidate=chat(q.model,generation_messages()).strip()
            if not candidate or len(candidate)>2048:
                raise ValueError()
        except Exception:
            raise HTTPException(503,"Check local Ollama and the coding model.") from None
    with closing(database()) as db,db:
        db.execute("BEGIN IMMEDIATE")
        last=db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 1").fetchone()
        head=last["id"] if last else 0
        active=db.execute("SELECT * FROM events WHERE kind IN ('active','disabled') ORDER BY id DESC LIMIT 1").fetchone()
        enabled=bool(active and active["kind"]=="active")
        if q.op=="status":
            history=[dict(r) for r in db.execute("SELECT id,kind,model,created FROM events ORDER BY id DESC LIMIT 12")]
            pending=None
            if last and last["kind"]=="proposed":
                pending=dict(last)
                pending["checks"]=verify_priority(last["source"])["checks"]
            return dict(head=head,enabled=enabled,history=history,pending=pending)
        if q.op=="classify":
            if not enabled:
                raise HTTPException(409,"Activate priority in Mia Core → Evolution first.")
            check=verify_priority(active["source"])
            if not check["passed"] or digest(active["source"],check)!=active["digest"]:
                raise HTTPException(409,"Verification changed. Review a new candidate.")
            module=PriorityModule(active["source"])
            now=datetime.now().strftime("%Y-%m-%d %H:%M")
            return {"labels":[module.classify(r.due.replace("T"," "),r.done,now) for r in q.rows]}
        if head!=q.head:
            raise HTTPException(409,"State changed. Refresh before review.")
        if q.op=="generate":
            if enabled:
                raise HTTPException(409,"Disable the active revision before replacing it.")
            source,model=candidate,q.model
            check=verify_priority(source)
            kind="proposed" if check["passed"] else "failed"
        elif q.op=="disable" and enabled:
            source,model=active["source"],active["model"]
            check=verify_priority(source)
            kind="disabled"
        elif q.op in ("approve","reject") and last and last["kind"]=="proposed":
            source,model=last["source"],last["model"]
            check=verify_priority(source)
            if not check["passed"] or digest(source,check)!=q.digest or last["digest"]!=q.digest:
                raise HTTPException(409,"Candidate changed.")
            kind="active" if q.op=="approve" else "rejected"
        else:
            raise HTTPException(409,"No matching review.")
        token=digest(source,check)
        row=db.execute("INSERT INTO events(kind,source,digest,model) VALUES(?,?,?,?)",(kind,source,token,model))
        return dict(head=row.lastrowid,kind=kind,source=source,checks=check["checks"],digest=token)
