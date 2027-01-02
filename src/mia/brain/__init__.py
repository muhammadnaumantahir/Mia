"""Build privacy-bounded chat context independently of provider protocols."""
import re
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

TAG = r"^[a-zA-Z0-9_@][a-zA-Z0-9_@./:-]{0,119}$"

class Message(BaseModel):
    role: Literal["assistant", "user"]
    content: str = Field(min_length=1, max_length=16000)

class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: str = Field(min_length=1,max_length=512)
    provider: str = "ollama"
    approved: str = ""
    alternate: str = ""
    alternate_model: str = Field(default="",max_length=512)
    stream: bool = False
    recall: bool = False
    messages: list[Message] = Field(min_length=1, max_length=20)
    backup: str = Field(default="",pattern="^$|"+TAG)
    coding: str = Field(default="",pattern="^$|"+TAG)
    urdu: str = Field(default="",pattern="^$|"+TAG)
    compact: bool = False
    style: Literal["Balanced","Concise","Detailed"] = "Balanced"

    @model_validator(mode="after")
    def check_ids(self):
        for provider, name in ((self.provider,self.model),(self.alternate,self.alternate_model)):
            if not name:
                continue
            if provider in ("freellmapi","omniroute"):
                if not name.isprintable() or name.strip()!=name or "|" in name:
                    raise ValueError("Invalid router model ID")
            elif not re.fullmatch(TAG,name):
                raise ValueError("Invalid model ID")
        return self

def prepare(turn):
    last = turn.messages[-1]
    if last.role != "user" or not last.content.strip():
        raise ValueError("End with a user message")
    query = last.content.strip().lower()
    task = "chat"
    if re.search(r"\b(debug|python|typescript|javascript|code|sql|traceback)\b|\x60{3}",query):
        task = "coding"
    elif re.search(r"[\u0600-\u06ff]|\burdu\b",query):
        task = "urdu"
    history = []
    budget = 6000 if turn.compact else 32000
    for msg in reversed(turn.messages[-(6 if turn.compact else 20):]):
        if len(msg.content)>budget:
            break
        history.append(msg.model_dump())
        budget -= len(msg.content)
    if not history:
        raise ValueError("Shorten the message or disable low memory")
    while history[-1]["role"]=="assistant":
        history.pop()
    system = ("You are Mia, a desktop assistant. Match the user's language. "
              "Do not claim to have executed tools or inspected files. "
              f"Response style: {turn.style}. Task: {task}.")
    return task,[dict(role="system",content=system),*reversed(history)]


def identity(turn):
    question = turn.messages[-1].content.strip().lower().rstrip("?.!")
    if question in {"who are you", "what is your name", "what's your name"}:
        return "I’m Mia, your desktop AI assistant."
    if question in {"tum kon ho", "aap ka naam kya hai", "ap kon ho", "tum kaun ho"}:
        return "Main Mia hoon, aap ki desktop AI assistant."
    if question in {"آپ کون ہیں", "آپ کون ہیں؟"}:
        return "میں میا ہوں، آپ کی ڈیسک ٹاپ اے آئی اسسٹنٹ۔"
    return None
