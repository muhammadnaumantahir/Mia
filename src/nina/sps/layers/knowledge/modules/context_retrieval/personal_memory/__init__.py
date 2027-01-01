"""Memory types and their existing storage boundaries."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MemoryType:
    type_id: str
    title: str
    storage: str
    description: str


MEMORY_TYPES = (
    MemoryType(
        "working",
        "Working memory",
        "Active chat context",
        "Recent turns supplied to the selected Brain. Cloud routes require permission.",
    ),
    MemoryType(
        "semantic",
        "Personal facts",
        "Local settings",
        "Facts you explicitly save as notes. Matching notes can be recalled by local models.",
    ),
    MemoryType(
        "preferences",
        "Personal preferences",
        "Local settings",
        "Voice, interface and local-chat preferences that persist across model changes.",
    ),
    MemoryType(
        "episodic",
        "Conversation history",
        "Local conversation database",
        "Saved chats. Optional recall brings matching past user messages into local chats.",
    ),
    MemoryType(
        "project",
        "Project knowledge",
        "Project files and derived index",
        "Code and workspace context retrieved by the SPS knowledge layer.",
    ),
    MemoryType(
        "experience",
        "Experience and evidence",
        "SPS research event database",
        "Recorded executions, verification outcomes and capability changes in supervised SPS runs.",
    ),
)
