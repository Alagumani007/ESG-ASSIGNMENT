"""Dynamic registry: any module in agents/ that defines AGENT is discovered automatically."""
import importlib, pkgutil
import agents

def load() -> dict:
    found = []
    for module in pkgutil.iter_modules(agents.__path__):
        spec = getattr(importlib.import_module(f"agents.{module.name}"), "AGENT", None)
        if spec:
            found.append(spec)
    return {a.name: a for a in sorted(found, key=lambda a: a.order)}
