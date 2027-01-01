import json, os
from fastapi import Request
from fastapi.responses import StreamingResponse
from mia.model_gateway import plan, generate
from mia.integrations.ai.providers.chat import BASE, LOCAL
from mia.platform.security.secret_store import vault
from fastapi import FastAPI,HTTPException
from mia.brain import Turn,prepare,identity
from mia.model_gateway import complete,discover,recent

app=FastAPI()

@app.post("/api/chat")
async def reply(turn:Turn):
    try:
        task,messages=prepare(turn)
    except ValueError as error:
        raise HTTPException(422,str(error))
    answer = identity(turn)
    if answer:
        return {"content":answer,"route":{"provider":"local","model":"Mia identity","ms":0,"fallback":False}}
    if turn.stream:
        plan(turn, task)
        async def events():
            try:
                async for item in generate(turn, task, messages):
                    yield json.dumps(item)+"\n"
            except HTTPException as exc:
                yield json.dumps({"error":exc.detail})+"\n"
        return StreamingResponse(events(),media_type="application/x-ndjson")
    return await complete(turn,task,messages)

@app.get("/api/models")
async def models(provider:str="ollama"):
    return await discover(provider)

@app.get("/api/routes")
def history():
    return list(reversed(recent))

@app.api_route("/api/keys/{provider}", methods=["GET","PUT","DELETE"])
async def credentials(provider:str,request:Request):
    if provider not in BASE or provider in LOCAL or request.headers.get("x-mia-vault")!="1":
        raise HTTPException(403,"Invalid vault request.")
    if request.method=="PUT":
        raw=await request.body()
        if not 1<=len(raw)<=4096 or any(b<33 or b>126 for b in raw):
            raise HTTPException(400,"Invalid key format.")
        vault(provider,"save",raw.decode("ascii"))
    elif request.method=="DELETE":
        vault(provider,"delete")
    return {"saved":bool(vault(provider)), "environment":bool(os.getenv(f"MIA_{provider.upper()}_KEY"))}
