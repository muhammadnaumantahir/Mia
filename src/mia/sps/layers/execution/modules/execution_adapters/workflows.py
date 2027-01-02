"""Pure data pipelines. No generated Python or external actions."""
import json
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from mia.sps.layers.knowledge.modules.project_knowledge.index.chunking import ChunkConfig, chunk_text


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["lines","trim","unique","sort","lower","upper","contains","prefix",
                "suffix","split","join","field","sum","count","chunks","take"]
    arg: str = Field(default="", max_length=200)

    @model_validator(mode="after")
    def valid(self):
        if self.op in ("chunks","take"):
            if not self.arg.isdecimal() or not 1 <= int(self.arg) <= 500:
                raise ValueError("Expected a size from 1 to 500")
        elif self.op in ("contains","prefix","suffix","split","field"):
            if not self.arg:
                raise ValueError("Missing argument")
        elif self.op != "join" and self.arg:
            raise ValueError("Unexpected argument")
        return self


class Pipeline(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[Step] = Field(min_length=1,max_length=16)


def total(rows):
    # Fixed precision inputs keep sums exact within the decimal context.
    values = []
    for row in rows:
        value = Decimal(row)
        if not value.is_finite() or value.copy_abs() >= 10**15 or value.as_tuple().exponent < -8:
            raise ValueError("Number out of range")
        values.append(value)
    return [format(sum(values), "f")]


def apply(rows, step):
    arg = step.arg
    match step.op:
        case "lines": return [line for s in rows for line in s.splitlines()]
        case "trim": return [s.strip() for s in rows if s.strip()]
        case "unique": return list(dict.fromkeys(rows))
        case "sort": return sorted(rows)
        case "lower": return [s.lower() for s in rows]
        case "upper": return [s.upper() for s in rows]
        case "contains": return [s for s in rows if arg in s]
        case "prefix": return [arg+s for s in rows]
        case "suffix": return [s+arg for s in rows]
        case "split": return [v for s in rows for v in s.split(arg)]
        case "join": return [arg.join(rows)]
        case "field":
            result = []
            for s in rows:
                data = json.loads(s)
                for obj in data if isinstance(data,list) else [data]:
                    value = obj[arg]
                    if type(value) not in (str,int,float,bool):
                        raise ValueError("Expected scalar")
                    result.append(str(value))
            return result
        case "sum": return total(rows)
        case "count": return [str(len(rows))]
        case "take": return rows[:int(arg)]
        case "chunks":
            config = ChunkConfig(chunk_size=int(arg),chunk_overlap=0,min_chunk_size=1)
            return [c.content for s in rows for c in chunk_text(s,config=config)]
    raise ValueError("Unsupported operation")


def execute(pipeline, text):
    rows, trace = [text], []
    for index, step in enumerate(pipeline.steps,1):
        try:
            rows = apply(rows,step)
            if len(rows)>500 or len("\n".join(rows).encode())>32000:
                raise ValueError("Output limit")
        except (ValueError,KeyError,TypeError,ArithmeticError,RecursionError) as error:
            raise ValueError(f"Step {index} ({step.op}) failed. Check input type and size.") from error
        trace.append({"op":step.op,"rows":len(rows)})
    return {"output":"\n".join(rows),"trace":trace}
