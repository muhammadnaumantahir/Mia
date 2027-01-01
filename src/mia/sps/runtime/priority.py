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

from mia.sps.layers.evolution.modules.capability_improvement import improvement_messages, size

router=APIRouter()

class Row(BaseModel):
    due:str=Field(default="",max_length=16)
    done:bool

class Operation(BaseModel):
    op:Literal["status","generate","approve","reject","disable","classify","improve","rollback"]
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

def require_head(db, head):
    if db.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]!=head:
        raise HTTPException(409,"State changed during generation. Refresh before review.")


def validate_revision(row):
    check=verify_priority(row["source"])
    if not check["passed"] or digest(row["source"],check)!=row["digest"]:
        raise HTTPException(409,"Verification changed. Review a new candidate.")

@router.post("/api/priority")
def priority(q:Operation,request:Request):
    if request.headers.get("x-mia-studio")!="1":
        raise HTTPException(403,"Invalid session request")
    with closing(database()) as db,db:
        db.execute("BEGIN IMMEDIATE")
        # Release the write lock before waiting for Ollama. Recheck the head on return.
        last=db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 1").fetchone()
        head=last["id"] if last else 0
        active=db.execute("SELECT * FROM events WHERE kind IN ('active','disabled') ORDER BY id DESC LIMIT 1").fetchone()
        enabled=bool(active and active["kind"]=="active")
        previous=None
        if enabled:
            previous=db.execute("SELECT * FROM events WHERE kind IN ('active','disabled') AND id<? ORDER BY id DESC LIMIT 1",(active["id"],)).fetchone()
            if previous and previous["kind"]=="disabled":
                previous=None
        if q.op=="status":
            history=[dict(r) for r in db.execute("SELECT id,kind,model,created FROM events ORDER BY id DESC LIMIT 12")]
            pending=None
            if last and last["kind"]=="proposed":
                pending=dict(last)
                pending["checks"]=verify_priority(last["source"])["checks"]
                if enabled and all(pending["checks"].values()):
                    pending["checks"]["smaller expression"]=size(last["source"])<size(active["source"])
            return dict(head=head,enabled=enabled,history=history,pending=pending,
                        rollback=previous["id"] if previous else None,
                        current=active["source"] if enabled else None)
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
        if q.op in ("generate","improve"):
            if enabled != (q.op=="improve") or (last and last["kind"]=="proposed"):
                raise HTTPException(409,"Refresh and resolve the current review first.")
            model=active["model"] if enabled else q.model
            if "cloud" in model.lower():
                raise HTTPException(400,"Local Ollama model required.")
            db.commit()
            messages=generation_messages()
            if enabled:
                validate_revision(active)
                messages=improvement_messages(active["source"])
            for attempt in range(2):
                try:
                    source=chat(model,messages).strip()
                    if len(source.encode())>2048:
                        raise ValueError()
                except Exception:
                    raise HTTPException(503,"Check local Ollama and the coding model.") from None
                check=verify_priority(source)
                if enabled and check["passed"]:
                    smaller=size(source)<size(active["source"])
                    check["checks"]["smaller expression"]=smaller
                    check["passed"]=smaller
                if check["passed"] or attempt:
                    break
                require_head(db,head)
                failed=[k for k,v in check["checks"].items() if not v]
                safe=source if check["checks"]["restricted source"] else ""
                messages=improvement_messages(safe,failed)
            db.execute("BEGIN IMMEDIATE")
            require_head(db,head)
            if attempt:
                db.execute("INSERT INTO events(kind,source,digest,model) VALUES('repair','','',?)",(model,))
            kind="proposed" if check["passed"] else "failed"
        elif q.op=="rollback" and previous and last["kind"]!="proposed":
            validate_revision(previous)
            source,model=previous["source"],previous["model"]
            check=verify_priority(source)
            kind="active"
        elif q.op=="disable" and enabled:
            source,model=active["source"],active["model"]
            check=verify_priority(source)
            kind="disabled"
        elif q.op in ("approve","reject") and last and last["kind"]=="proposed":
            source,model=last["source"],last["model"]
            check=verify_priority(source)
            if last["digest"]!=q.digest:
                raise HTTPException(409,"Candidate changed.")
            if q.op=="approve" and (not check["passed"] or digest(source,check)!=q.digest
                                    or (enabled and size(source)>=size(active["source"]))):
                raise HTTPException(409,"Candidate changed.")
            kind="active" if q.op=="approve" else "rejected"
        else:
            raise HTTPException(409,"No matching review.")
        token=digest(source,check)
        row=db.execute("INSERT INTO events(kind,source,digest,model) VALUES(?,?,?,?)",(kind,source,token,model))
        return dict(head=row.lastrowid,kind=kind,source=source,checks=check["checks"],digest=token)
