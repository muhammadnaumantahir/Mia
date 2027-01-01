"""Narrow scope of the approved internal task-management research."""

RESEARCH_CAPABILITY = "task.prioritize"


def research_scope(capability_id):
    """Only the locked task-priority capability can initiate structural research."""
    return capability_id == RESEARCH_CAPABILITY
