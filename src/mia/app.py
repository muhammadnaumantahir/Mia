from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from mia.integrations.ai.providers.ollama.client import chat

app = FastAPI()

class Message(BaseModel):
    role: Literal["assistant","user"]
    content: str = Field(min_length=1,max_length=16000)

class Turn(BaseModel):
    model: str = Field(pattern=r"^[a-zA-Z0-9._:/-]{1,100}$")
    messages: list[Message] = Field(min_length=1,max_length=20)

@app.post("/api/chat")
def reply(turn: Turn):
    try:
        messages = [{"role":"system","content":"You are Mia, a desktop assistant."}]
        return {"content":chat(turn.model,messages+[m.model_dump() for m in turn.messages])}
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503,"Check Ollama and the installed model name.")


@app.get("/api/models")
def models():
    from mia.integrations.ai.providers.ollama.client import installed_models
    try:
        return installed_models()
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Ollama unavailable")
