"""Single-use desktop reviews. Approval is a local UI action, never a chat response."""

from time import monotonic


class Review:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.pending = None

    def stage(self, command):
        self.pending = command, self.clock() + 45

    def consume(self):
        pending, self.pending = self.pending, None
        if pending and self.clock() < pending[1]:
            return pending[0]
        raise ValueError("Review expired. Request the action again.")
