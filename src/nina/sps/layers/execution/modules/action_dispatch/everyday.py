"""Dispatch approved work through injected adapters, never through a shell."""


def dispatch(command, ports, stop):
    kind, arg = command
    if stop.is_set():
        return "Stopped."
    return ports[kind](kind, arg, stop)
