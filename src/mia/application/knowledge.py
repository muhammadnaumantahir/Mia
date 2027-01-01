import re
from typing import Literal
from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel,Field
from mia.brain import TAG
from mia.integrations.ai.providers.ollama.client import chat
from mia.sps.layers.knowledge.modules.project_knowledge.library import index,search,library,graph
from mia.sps.layers.knowledge.modules.context_retrieval.personal_memory.extractor import FactExtractor
from mia.sps.layers.knowledge.modules.context_retrieval.personal_memory import LocalFactStore,TRUST_TRUSTED

router=APIRouter()
class Query(BaseModel):
    op: Literal["extract","index","search","list","remove","graph"]
    name:str=Field(default="",max_length=240)
    data:str=Field(default="",max_length=11000000)
    model:str=Field(default="base",pattern=TAG)

class Engine:
    def generate(self,messages,model,**opts):
        return chat(model,messages)

@router.post("/api/knowledge")
def knowledge(q:Query,request:Request):
    if request.headers.get("x-mia-memory")!="1":
        raise HTTPException(403,"Invalid memory request")
    if q.op=="extract":
        private=re.compile(r"password|secret|api.?key|bearer|token|\d{7,}|sk-",re.I)
        if "cloud" in q.model.lower() or len(q.data)>2000 or private.search(q.data):
            return []
        existing={f.text.casefold() for f in LocalFactStore().list()}
        facts=FactExtractor(Engine(),q.model,max_facts_per_turn=3).extract(q.data)
        return [f for f in facts if f.casefold() not in existing and not private.search(f)]
    if q.op=="index":
        return index(q.name,q.data)
    if q.op=="search":
        return search(q.data[:500])
    if q.op=="graph":
        return graph([f.text for f in LocalFactStore().list() if f.trust==TRUST_TRUSTED])
    return library(q.name if q.op=="remove" else "")

@router.get("/api/source-map")
def modules():
    from mia.sps.layers.knowledge.modules.code_knowledge_graph.parsing import source_map
    return source_map()
