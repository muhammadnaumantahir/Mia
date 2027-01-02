import time
from .stream import tokens
from collections import deque
import httpx
from fastapi import HTTPException
from mia.integrations.ai.providers.chat import BASE,LOCAL,headers,encode,decode

recent=deque(maxlen=50)

def client():
    return httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=60)

def routes(turn,task):
    provider=turn.provider
    if provider not in BASE:
        raise HTTPException(400,"Unknown provider")
    if provider not in LOCAL:
        approval=provider+":"+turn.model
        if turn.alternate:
            approval+="|"+turn.alternate+":"+turn.alternate_model
        if turn.approved!=approval:
            raise HTTPException(403,"Confirm this cloud model first.")
        return [turn.model]
    preferred={"coding":turn.coding,"urdu":turn.urdu}.get(task)
    models=list(dict.fromkeys(filter(None,[preferred,turn.model,turn.backup])))
    if provider=="ollama" and any(m.lower().endswith(("-cloud",":cloud")) for m in models):
        raise HTTPException(400,"Choose a local Ollama tag.")
    return models

def plan(turn, task):
    primary = [(turn.provider, m) for m in routes(turn, task)]
    if turn.alternate or turn.alternate_model:
        if (turn.provider in LOCAL or turn.alternate not in BASE or
            turn.alternate in LOCAL or turn.alternate == turn.provider or not turn.alternate_model):
            raise HTTPException(400, "Invalid fallback destination.")
        primary.append((turn.alternate, turn.alternate_model))
    return primary

async def generate(turn,task,messages):
    targets = plan(turn,task)
    async with client() as http:
        for index,(provider,model) in enumerate(targets):
            url,body=encode(provider,model,messages,turn.compact)
            body["stream"]=turn.stream
            start=time.monotonic()
            event=dict(provider=provider,model=model,task=task,fallback=index>0,ok=False)
            text=""
            try:
                try:
                    auth=headers(provider)
                except HTTPException:
                    if index+1<len(targets):
                        continue
                    raise
                async with http.stream("POST",url,headers=auth,json=body) as response:
                    if response.status_code in (404,408,429,500,502,503,504):
                        continue
                    if response.status_code!=200:
                        raise HTTPException(502,"Provider rejected the request. Check credentials and model.")
                    async for delta in tokens(response,provider,turn.stream):
                        text+=delta
                        if len(text)>16000:
                            raise ValueError()
                        yield {"delta":delta}
                    if not text.strip():
                        raise ValueError()
                    event["ok"]=True
            except httpx.TransportError:
                if text:
                    raise HTTPException(502,"Stream interrupted. Retry the message.")
                continue
            except (KeyError,TypeError,IndexError,ValueError,AttributeError):
                raise HTTPException(502,"Invalid or incomplete model reply.")
            finally:
                event["ms"]=round((time.monotonic()-start)*1000)
                recent.append(event)
            yield {"route":event}
            return
    raise HTTPException(503,"No model responded. Check the service and model names.")

async def complete(turn,task,messages):
    content=""
    async for item in generate(turn,task,messages):
        content+=item.get("delta","")
        if "route" in item:
            return dict(content=content,route=item["route"])

async def discover(provider,catalog=False):
    if provider not in BASE:
        raise HTTPException(400,"Unknown provider")
    ollama=provider=="ollama"
    try:
        async with client() as http:
            response=await http.get(BASE[provider]+("/tags" if ollama else "/models"),headers=headers(provider),timeout=10 if provider in ("freellmapi","omniroute") else 5)
            response.raise_for_status()
            data=response.json()
            rows = data["models" if ollama else "data"]
            if not isinstance(rows,list):
                raise ValueError()
            result = {}
            for item in rows:
                if not isinstance(item,dict):
                    continue
                name = item.get("name" if ollama else "id")
                if not isinstance(name,str) or not name.strip():
                    continue
                owner = item.get("owned_by") or item.get("provider")
                if not isinstance(owner,str) or not owner.strip():
                    owner = name.split("/",1)[0] if provider=="omniroute" and "/" in name else provider
                result.setdefault((owner,name),{"owner":owner,"id":name})
            if catalog:
                return list(result.values())
            return list(dict.fromkeys(x["id"] for x in result.values()))
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        raise HTTPException(503,"Model discovery unavailable. Check provider settings.")
