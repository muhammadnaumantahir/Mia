import json
from mia.integrations.ai.providers.chat import decode

async def tokens(response, provider, stream):
    async def bounded():
        size = 0
        async for chunk in response.aiter_bytes():
            size += len(chunk)
            if size > 1_000_000:
                raise ValueError()
            yield chunk

    mime = response.headers.get("content-type", "").split(";")[0]
    if not stream or mime == "application/json":
        yield decode(provider, json.loads(b"".join([x async for x in bounded()])))
        return
    buf = b""
    async def lines():
        pending = b""
        async for chunk in bounded():
            *items, pending = (pending + chunk).split(b"\n")
            for line in items:
                yield line.strip()
        if pending:
            yield pending.strip()

    async for line in lines():
        if not line:
            continue
        if provider != "ollama":
            if not line.startswith(b"data:"):
                continue
            line = line[5:].strip()
            if line == b"[DONE]":
                return
        data = json.loads(line)
        if "error" in data:
            raise ValueError()
        if provider == "ollama":
            delta = data.get("message", {}).get("content")
            done = data.get("done")
        elif provider == "anthropic":
            delta = data.get("delta", {}).get("text")
            done = data.get("type") == "message_stop"
        else:
            delta = (data.get("choices") or [{}])[0].get("delta", {}).get("content")
            done = False
        if delta:
            if not isinstance(delta, str):
                raise ValueError()
            yield delta
        if done:
            return
    raise ValueError("Interrupted stream")
