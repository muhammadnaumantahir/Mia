"""Mia adapter for Nina's bounded task dispatcher and layer manifest."""
from pathlib import Path
from nina.sps import SPS_LAYERS
from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import TaskDispatcher
from nina.sps.layers.software_dna.modules.capability_registry import TaskCapabilityRegistry


def overview():
    return {
        "layers": [{"id": x.layer_id, "name": x.name, "role": x.responsibility}
                   for x in SPS_LAYERS],
        "capabilities": [c.capability_id for c in TaskCapabilityRegistry().active()],
    }


def command(text: str, folder=None):
    if text == "/sps":
        return "Mia SPS · " + " · ".join(x.name for x in SPS_LAYERS)
    if text != "/tasks" and not text.startswith("/task "):
        return None
    agenda = Agenda(folder or Path.home() / ".mia")
    try:
        dispatch = TaskDispatcher(agenda).dispatch
        if text == "/tasks":
            rows = dispatch("task.list")
            return "\n".join(r["title"] for r in rows if not r["done"]) or "No open tasks."
        title = text[6:].strip()
        if not title or not title.isprintable() or len(title) > 100:
            return "Use /task followed by a title of 1–100 characters."
        dispatch("task.create", title=title, due="")
        return "Task saved."
    finally:
        agenda.db.close()
