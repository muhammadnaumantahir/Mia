import base64
import io
import threading
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from mia.brain import TAG
from mia.sps.layers.knowledge.modules.snapshot_management.vision.local import look

router=APIRouter()
pdf_lock=threading.Lock()

class Frame(BaseModel):
    image:str=Field(max_length=7500000)
    question:str=Field(min_length=1,max_length=1000)
    model:str=Field(pattern=TAG)

@router.post("/api/vision")
def analyze(frame:Frame):
    if "cloud" in frame.model.lower():
        raise HTTPException(400,"Choose a local model.")
    try:
        result=look(frame.image,frame.question,frame.model)
        if not result:
            raise ValueError()
        return {"answer":result}
    except Exception:
        raise HTTPException(502,"Check the image and local Ollama vision model.") from None

class Document(BaseModel):
    data:str=Field(max_length=11000000)
    page:int=Field(ge=1,le=200)

@router.post("/api/page")
def render(doc:Document):
    import pypdfium2 as pdf
    try:
        with pdf_lock, pdf.PdfDocument(base64.b64decode(doc.data,validate=True)) as source:
            if not doc.page<=len(source)<=200:
                raise ValueError()
            page=source[doc.page-1]
            bitmap=page.render(scale=1700/max(page.get_size()))
            buf=io.BytesIO()
            bitmap.to_pil().convert("RGB").save(buf,format="JPEG",quality=90)
            return {"pages":len(source),"image":"data:image/jpeg;base64,"+base64.b64encode(buf.getvalue()).decode()}
    except Exception:
        raise HTTPException(422,"Choose a valid PDF page (maximum 200 pages).") from None
