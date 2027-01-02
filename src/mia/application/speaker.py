import base64
import io
import threading
from fastapi import APIRouter, HTTPException, Header
from mia.integrations.speech.local_desktop import voice_id as identity

router = APIRouter()
lock = threading.Lock()


def decode(audio):
    from faster_whisper.audio import decode_audio
    if not audio.startswith(b"\x1aE\xdf\xa3") or len(audio)>2000000:
        raise ValueError()
    return decode_audio(io.BytesIO(audio),sampling_rate=16000)


def accepted(audio):
    with lock:
        if not identity.PRINT.exists():
            return True
        score = identity.score(decode(audio))
        return score is not None and score >= identity.THRESHOLD


@router.get("/api/speaker")
def status():
    return {"enabled":identity.PRINT.exists(),"model":identity.MODEL.exists()}


@router.post("/api/speaker")
def enroll(clips:list[str],x_mia_voice:str=Header()):
    if x_mia_voice!="1":
        raise HTTPException(403)
    with lock:
        if not clips:
            identity.forget()
        else:
            if len(clips)!=3 or any(len(s)>900000 for s in clips):
                raise HTTPException(422,"Record three short clips.")
            try:
                samples=[decode(base64.b64decode(s,validate=True)) for s in clips]
                if any(identity._speech_seconds(x)<1 or len(x)>160000 for x in samples):
                    raise ValueError()
                identity.enroll(samples)
            except Exception:
                raise HTTPException(422,"Check the local WeSpeaker model and speak clearly in each clip.") from None
    return status()
