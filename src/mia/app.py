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
    return await complete(turn,task,messages)

@app.get("/api/models")
async def models(provider:str="ollama"):
    return await discover(provider)

@app.get("/api/routes")
def history():
    return list(reversed(recent))
