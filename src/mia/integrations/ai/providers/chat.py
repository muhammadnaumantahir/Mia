"""Provider destinations adapted from OpenUltron fd61f01 ultron_brain.py (Apache-2.0, third_party/OpenUltron) and wire formats."""
from mia.platform.security.secret_store import vault
import os
from fastapi import HTTPException

BASE = {
    "ollama":"http://127.0.0.1:11434/api",
    "colibri":"http://127.0.0.1:8000/v1",
    "openai":"https://api.openai.com/v1",
    "groq":"https://api.groq.com/openai/v1",
    "openrouter":"https://openrouter.ai/api/v1",
    "gemini":"https://generativelanguage.googleapis.com/v1beta/openai",
    "anthropic":"https://api.anthropic.com/v1",
    "mistral":"https://api.mistral.ai/v1",
    "deepseek":"https://api.deepseek.com/v1",
    "glm":"https://api.z.ai/api/paas/v4",
    "nvidia":"https://integrate.api.nvidia.com/v1",
    "omniroute":"http://127.0.0.1:20128/v1",
    "freellmapi":"http://127.0.0.1:3001/v1",
    "custom":os.getenv("MIA_CUSTOM_BASE","").rstrip("/"),
}
LOCAL = {"ollama","colibri"}

def headers(provider):
    if provider in LOCAL:
        return {}
    if provider=="custom":
        from urllib.parse import urlsplit
        url=urlsplit(BASE[provider])
        if url.scheme!="https" or not url.hostname or url.username is not None or url.query or url.fragment or "\\" in BASE[provider]:
            raise HTTPException(503,"Set MIA_CUSTOM_BASE to a trusted HTTPS API base.")
    if provider=="omniroute" and not os.getenv("MIA_OMNIROUTE_KEY"):
        try:
            token=vault(provider)
        except HTTPException:
            token=None
        return {"Authorization":"Bearer "+token} if token else {}
    key=os.getenv(f"MIA_{provider.upper()}_KEY") or vault(provider)
    if not key:
        raise HTTPException(503,f"Configure MIA_{provider.upper()}_KEY on the backend.")
    if provider=="anthropic":
        return {"x-api-key":key,"anthropic-version":"2023-06-01"}
    return {"Authorization":"Bearer "+key}

def encode(provider, model, messages, compact):
    limit=384 if compact else 2048
    body=dict(model=model,messages=messages,stream=False)
    path="/chat/completions"
    if provider=="ollama":
        path="/chat"
        body["options"]={"num_predict":limit}
        if compact:
            body.update(keep_alive=0)
    elif provider=="anthropic":
        path="/messages"
        body.update(system=messages[0]["content"],messages=messages[1:],max_tokens=limit)
    else:
        body["max_completion_tokens" if provider=="openai" else "max_tokens"]=limit
    return BASE[provider]+path,body

def decode(provider,data):
    if provider=="ollama":
        text=data["message"]["content"]
    elif provider=="anthropic":
        text="".join(b["text"] for b in data["content"] if b["type"]=="text")
    else:
        text=data["choices"][0]["message"]["content"]
    if not isinstance(text,str) or not text.strip() or len(text)>16000:
        raise ValueError()
    return text
