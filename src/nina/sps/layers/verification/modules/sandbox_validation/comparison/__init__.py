"""Same external unittest suite for each version. Never mount the project."""

import json

from nina.sps.layers.verification.modules.test_orchestration.container import (
    test_command as container_command,
)

HARNESS = """import contextlib,io,json,sys,time,types,unittest
data=json.load(sys.stdin)
module=types.ModuleType('candidate')
sys.modules['candidate']=module
checks=types.ModuleType('checks')
log=io.StringIO()
start=time.monotonic()
with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
    broken=False
    try:
        exec(compile(data['source'],'candidate.py','exec'),module.__dict__)
    except Exception as exc:
        broken=True
        print(type(exc).__name__,str(exc))

    exec(compile(data['tests'],'checks.py','exec'),checks.__dict__)
    suite=unittest.defaultTestLoader.loadTestsFromModule(checks)
    class Result(unittest.TextTestResult):
        def startTest(self,test):
            ids.append(test.id())
            super().startTest(test)
    ids=[]
    result=unittest.TextTestRunner(stream=log,resultclass=Result,verbosity=2).run(suite)
print(json.dumps(dict(ids=sorted(ids),failed=int(broken)+len(result.failures)+len(result.errors)+len(result.unexpectedSuccesses),skipped=len(result.skipped)+len(result.expectedFailures),ok=not broken and result.wasSuccessful(),ms=round((time.monotonic()-start)*1000),log=log.getvalue()[-3000:])))
"""


def command(name, source, tests):
    args = container_command(name)
    args[-1] = HARNESS
    return args, json.dumps(dict(source=source, tests=tests)).encode()


def evidence(raw):
    item = json.loads(raw)
    if not isinstance(item, dict):
        raise ValueError("Invalid test result.")
    ids = item.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(v, str) and v for v in ids):
        raise ValueError("No runnable unittest methods. Check your test file.")
    if (
        not all(type(item.get(k)) is int and item[k] >= 0 for k in ("failed", "skipped", "ms"))
        or type(item.get("ok")) is not bool
        or not isinstance(item.get("log"), str)
    ):
        raise ValueError("Incomplete test result.")
    return item


def passes(before, after):
    return bool(
        before["ids"]
        and before["ids"] == after["ids"]
        and after["ok"]
        and not after["failed"]
        and not after["skipped"]
    )
