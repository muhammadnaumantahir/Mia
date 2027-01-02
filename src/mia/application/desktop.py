import os
import re
import sys
import subprocess
import webbrowser
from dataclasses import dataclass, field
from time import monotonic
from threading import Lock
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel,ConfigDict,Field
from mia.sps.layers.governance.modules.approval_gates.desktop import issue,consume
from mia.sps.layers.execution.modules.action_dispatch.desktop.input import windows
from mia.sps.layers.execution.modules.file_operations.reversible import desktop as files

from mia.sps.layers.execution.modules.execution_adapters import pilot

router=APIRouter(prefix="/api/desktop")
actions=Lock()
apps={"Calculator":"calc.exe","Notepad":"notepad.exe","Paint":"mspaint.exe","Task Manager":"Taskmgr.exe","Character Map":"charmap.exe","System Information":"msinfo32.exe"}
class Action(BaseModel):
    model_config=ConfigDict(frozen=True,extra="forbid")
    action:str
    value:str=Field(default="",max_length=500)
    destination:str=Field(default="",max_length=300)
    hwnd:int=0
    x:int=Field(default=0,ge=0,le=32767)
    y:int=Field(default=0,ge=0,le=32767)

@dataclass(frozen=True)
class Plan:
    request:Action
    summary:str
    target:tuple=()
    created:float=field(default_factory=monotonic)

def prepare(a):
    op,v=a.action,a.value
    if not v.isprintable():
        raise ValueError()
    if op in ("volume","brightness") and v.isascii() and v.isdecimal() and (5 if op=="brightness" else 0)<=int(v)<=100:
        return Plan(a,f"Set {op} to {v}%")
    if op=="create folder" and not files.resolve(v).exists():
        return Plan(a,f"Create folder {v}")
    if op=="list folder" and files.resolve(v).is_dir():
        return Plan(a,f"List folder {v}")
    if op in ("browser pilot","desktop pilot"):
        script=tuple(x.strip() for x in v.split("|"))
        if not 1<=len(script)<=8:
            raise ValueError()
        if op=="browser pilot":
            prepare(Action(action="open website",value=script[0]))
            if any(not re.fullmatch(r"(?:link .+|find .+|up|down)",x) for x in script[1:]):
                raise ValueError()
            return Plan(a,"Browser Pilot · "+" → ".join(script),script)
        plans=[]
        for line in script:
            verb,_,arg=line.partition(" ")
            if verb in ("click","move"):
                x,y=map(int,arg.split())
                step=Action(action="click" if verb=="click" else "move pointer",x=x,y=y,hwnd=a.hwnd)
            elif verb in ("key","type","focus"):
                step=Action(action=verb,value=arg,hwnd=a.hwnd)
            else:
                raise ValueError()
            plans.append(prepare(step))
        return Plan(a,"Desktop Pilot · "+" → ".join(p.summary for p in plans),tuple(plans))
    if op=="open app" and v in apps:
        return Plan(a,f"Open {v}")
    if op=="open folder" and files.resolve(v).is_dir():
        return Plan(a,f"Open folder {v}")
    if op=="open website":
        url=urlsplit(v)
        if not v.startswith("https://") or not url.hostname or url.username is not None or "\\" in v or not v.isascii():
            raise ValueError()
        return Plan(a,f"Open website {v}")
    if op in ("copy","move"):
        return Plan(a,f"{op.title()} {v} → {a.destination}",files.inspect(v,a.destination))
    if op not in ("focus","move pointer","click","scroll","key","type"):
        raise ValueError()
    if op=="key" and v not in windows.KEYS or op=="scroll" and v not in ("Up","Down"):
        raise ValueError()
    if op=="type" and not re.fullmatch(r"[A-Za-z0-9 .,!?_:/-]{1,200}",v):
        raise ValueError()
    target=next((w for w in windows.windows() if w[0]==a.hwnd),None)
    if not target or not target[2].isprintable():
        raise ValueError()
    point=f" at ({a.x}, {a.y})" if op in ("click","move pointer","scroll") else ""
    return Plan(a,f"{op.title()} {v}{point} · {target[2]} [PID {target[1]}]",target)

def perform(plan):
    a=plan.request
    op,v=a.action,a.value
    if op=="desktop pilot":
        import time
        for item in plan.target:
            perform(item)
            time.sleep(.25)
    elif op=="browser pilot":
        return pilot.browser(plan.target)
    elif op in ("volume","brightness"):
        pilot.adjust(op,int(v))
    elif op=="create folder":
        files.resolve(v).mkdir()
    elif op=="list folder":
        from itertools import islice
        return " · ".join(p.name for p in islice(files.resolve(v).iterdir(),100)) or "Empty folder"
    elif op=="open app":
        import win32api
        subprocess.Popen([os.path.join(win32api.GetSystemDirectory(),apps[v])])
    elif op=="open folder":
        os.startfile(files.resolve(v))
    elif op=="open website":
        if not webbrowser.open(v):
            raise ValueError()
    elif op in ("copy","move","undo copy","undo move"):
        stamp=files.apply(op,v,a.destination,plan.target)
        if op in ("copy","move"):
            src,dst=(v,a.destination) if op=="copy" else (a.destination,v)
            undo=Action(action="undo "+op,value=src,destination=dst)
            return Plan(undo,"Undo "+plan.summary,stamp)
    else:
        windows.execute(plan.target,op,v,a.x,a.y)

def available():
    return sys.platform=="win32" and os.getenv("MIA_DESKTOP")=="1"

@router.get("")
def status():
    return {"enabled":available(),"windows":windows.windows() if available() else [],
            "apps":list(apps),"keys":list(windows.KEYS)}

@router.get("/metrics")
def metrics(request:Request):
    if not available() or request.headers.get("x-mia-desktop")!="1":
        raise HTTPException(403)
    try:
        return pilot.metrics()
    except Exception:
        raise HTTPException(503,"Install desktop dependencies.") from None

@router.post("/{step}")
def desktop(step:str,request:Request,a:Action):
    if not available() or request.headers.get("x-mia-desktop")!="1":
        raise HTTPException(403,"Desktop controls disabled.")
    try:
        if step=="review":
            if a.action in ("browser pilot","desktop pilot") and a.destination:
                script=pilot.propose(a.action,a.destination,a.value)
                a=Action(action=a.action,value=script,hwnd=a.hwnd)
            plan=prepare(a)
            return {"review":issue(plan),"summary":plan.summary}
        if step not in ("cancel","approve"):
            raise ValueError()
        plan=consume(a.value)
        if step=="cancel":
            return {"status":"Cancelled"}
        if not actions.acquire(False):
            raise HTTPException(409,"Another action is in progress.")
        try:
            if not windows.confirm(plan.summary):
                return {"status":"Cancelled"}
            if not available() or monotonic()-plan.created>60:
                raise ValueError()
            undo=perform(plan)
            if isinstance(undo,str):
                return {"status":undo}
            return {"status":"Action dispatched","review":issue(undo) if undo else None,
                    "summary":undo.summary if undo else None}
        finally:
            actions.release()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(409,"Check the target, permissions and action details. Review again.") from None
