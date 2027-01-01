"""Developer operations on submitted text only. Never accept a host path."""
import os
import shutil
import subprocess
import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from mia.sps.layers.execution.modules.file_operations.patch import _parse_patch, _apply_hunks, diff
from mia.sps.layers.verification.modules.validation.python_source import github_url, inspect_source
from mia.sps.layers.verification.modules.test_orchestration.container import test_command

router = APIRouter()

class Source(BaseModel):
    op: Literal["inspect","patch","edit","test","github"]
    source: str = Field(default="",max_length=32000)
    change: str = Field(default="",max_length=64000)
    name: str = Field(default="example.py",max_length=255)

def validate(source):
    if not source.strip() or len(source.encode()) > 32000:
        raise ValueError("Choose a non-empty UTF-8 Python file up to 32 KB.")

def run_tests(source):
    docker = shutil.which("docker")
    if os.getenv("MIA_DOCKER_TESTS") != "1" or not docker:
        raise HTTPException(503,"Enable MIA_DOCKER_TESTS=1 with Docker and local python:3.12-slim.")
    name="mia-check-"+uuid.uuid4().hex
    try:
        job=subprocess.run([docker,*test_command(name)],input=source.encode(),
                           stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=40)
        return {"exit":job.returncode,"report":job.stdout[-12000:].decode(errors="replace")}
    except subprocess.TimeoutExpired:
        subprocess.run([docker,"rm","-f",name],timeout=5,capture_output=True)
        raise HTTPException(504,"Test run timed out.") from None

@router.post("/api/studio")
def studio(data: Source, request: Request):
    if request.headers.get("x-mia-studio")!="1":
        raise HTTPException(403,"Invalid review request.")
    try:
        if data.op=="github":
            return {"url":github_url(data.source,data.change)}
        validate(data.source)
        if data.op=="test":
            return run_tests(data.source)
        candidate=data.source
        if data.op=="patch":
            if any(data.change.count(h)>1 for h in ("\n+++ ","\n--- ")) or "/dev/null" in data.change:
                raise ValueError("Only single-file updates are supported.")
            target,hunks,creation=_parse_patch(data.change)
            if creation or (target and target.split("/")[-1]!=data.name):
                raise ValueError("Patch must update the selected file.")
            last=0
            for h in hunks:
                if h.old_start<last or sum(x[0]!="+" for x in h.lines)!=h.old_count or sum(x[0]!="-" for x in h.lines)!=h.new_count:
                    raise ValueError("Invalid hunk range or line count.")
                last=h.old_start+h.old_count
            candidate=_apply_hunks(data.source,hunks)
        elif data.op=="edit":
            candidate=data.change
        validate(candidate)
        report=inspect_source(candidate)
        return {"report":report,"valid":report.startswith("Syntax OK."),
                "candidate":candidate,"diff":diff(data.source,candidate)}
    except (ValueError,IndexError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from None
