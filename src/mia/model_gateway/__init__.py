import time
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
        if turn.approved!=provider+":"+turn.model:
            raise HTTPException(403,"Confirm this cloud model first.")
        return [turn.model]
    preferred={"coding":turn.coding,"urdu":turn.urdu}.get(task)
    models=list(dict.fromkeys(filter(None,[preferred,turn.model,turn.backup])))
    if provider=="ollama" and any(m.lower().endswith(("-cloud",":cloud")) for m in models):
        raise HTTPException(400,"Choose a local Ollama tag.")
    return models

async def complete(turn,task,messages):
    provider=turn.provider
    models=routes(turn,task)
    auth=headers(provider)
    async with client() as http:
        for index,model in enumerate(models):
            url,body=encode(provider,model,messages,turn.compact)
            start=time.monotonic()
            event=dict(provider=provider,model=model,task=task,fallback=index>0,ok=False)
            try:
                async with http.stream("POST",url,headers=auth,json=body) as response:
                    if response.status_code in (404,408,429,500,502,503,504):
                        continue
                    if response.status_code!=200:
                        raise HTTPException(502,"Provider rejected the request. Check credentials and model.")
                    raw=bytearray()
                    async for chunk in response.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw)>1_000_000:
                            raise ValueError()
                    import json
                    text=decode(provider,json.loads(raw))
                    event["ok"]=True
                    return dict(content=text,route=event)
            except httpx.TransportError:
                continue
            except (KeyError,TypeError,IndexError,ValueError):
                raise HTTPException(502,"Invalid or oversized model reply.")
            finally:
                event["ms"]=round((time.monotonic()-start)*1000)
                recent.append(event)
    raise HTTPException(503,"No model responded. Check the service and model names.")

async def discover(provider):
    if provider not in BASE:
        raise HTTPException(400,"Unknown provider")
    ollama=provider=="ollama"
    try:
        async with client() as http:
            response=await http.get(BASE[provider]+("/tags" if ollama else "/models"),headers=headers(provider),timeout=5)
            response.raise_for_status()
            data=response.json()
            return [item["name" if ollama else "id"] for item in data["models" if ollama else "data"]][:300]
    except (httpx.HTTPError,ValueError,TypeError,KeyError):
        raise HTTPException(503,"Model discovery unavailable. Check provider settings.")
