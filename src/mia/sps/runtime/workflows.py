from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from mia.brain import TAG
from mia.integrations.ai.providers.ollama.client import chat
from mia.sps.layers.execution.modules.execution_adapters.workflows import Pipeline, execute

router = APIRouter()


class Trial(Pipeline):
    text: str = Field(min_length=1,max_length=16000)


class Goal(BaseModel):
    model: str = Field(pattern=TAG)
    goal: str = Field(min_length=1,max_length=1000)


@router.post("/api/workflows/run")
def run(trial: Trial, x_mia_studio: str = Header()):
    if x_mia_studio != "1":
        raise HTTPException(403)
    try:
        return execute(trial,trial.text)
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


@router.post("/api/workflows/create")
def create(goal: Goal, x_mia_studio: str = Header()):
    if x_mia_studio != "1" or "cloud" in goal.model.lower():
        raise HTTPException(403,"Use a local coding model.")
    messages = [{"role":"system","content":'''Return only JSON {"steps":[{"op":"lines"},{"op":"trim"}]}.
Start with one text row. Up to 16 operations. No argument for lines (split lines),
trim (drop blanks), unique, sort, lower, upper, sum, count.
Use a string property arg for contains (filter), prefix, suffix, split, join,
field (extract a JSON key from object or array), chunks (words), take (first rows).
Sizes must be strings 1 through 500. Final rows are joined with newlines.
Return {} for unsupported goals.'''},{"role":"user","content":goal.goal}]
    for _ in range(2):
        try:
            source = chat(goal.model,messages)
        except Exception:
            raise HTTPException(503,"Check Ollama and your local model.") from None
        try:
            if len(source)<=8192:
                return Pipeline.model_validate_json(source)
        except ValueError:
            pass
        messages.append({"role":"user","content":"Invalid plan. Retry using only the listed operations."})
    raise HTTPException(422,"No valid workflow. Simplify the goal or edit steps manually.")
