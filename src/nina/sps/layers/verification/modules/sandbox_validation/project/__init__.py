"""Execute project imports and external unittests in a fresh restricted container."""

import json

from nina.sps.layers.evolution.modules.self_programming.project import module_layout
from nina.sps.layers.verification.modules.test_orchestration.container import test_command

# In-memory loader avoids project mounts, temp paths, and host writes.
HARNESS = """import contextlib,io,json,sys,time,unittest,importlib.abc,importlib.util,importlib.machinery
layout=json.load(sys.stdin)
modules=layout['modules']
namespaces=set(layout['namespaces'])
tests=layout['tests']
class Loader(importlib.abc.MetaPathFinder,importlib.abc.Loader):
    def find_spec(self,fullname,path=None,target=None):
        if fullname in modules:
            return importlib.util.spec_from_loader(fullname,self,is_package=modules[fullname]['package'])
        if fullname in namespaces:
            spec=importlib.machinery.ModuleSpec(fullname,None,is_package=True)
            spec.submodule_search_locations=[]
            return spec
    def create_module(self,spec):
        return None
    def exec_module(self,module):
        item=modules[module.__name__]
        module.__file__=item['path']
        exec(compile(item['source'],module.__file__,'exec'),module.__dict__)
sys.meta_path.insert(0,Loader())
log=io.StringIO()
start=time.monotonic()
ids=[]
with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
    suite=unittest.TestSuite()
    for name in tests:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(name))
    class Result(unittest.TextTestResult):
        def startTest(self,test):
            ids.append(test.id())
            super().startTest(test)
    result=unittest.TextTestRunner(stream=log,resultclass=Result,verbosity=2).run(suite)
print(json.dumps(dict(ids=sorted(ids),failed=len(result.failures)+len(result.errors)+len(result.unexpectedSuccesses),skipped=len(result.skipped)+len(result.expectedFailures),ok=result.wasSuccessful(),ms=round((time.monotonic()-start)*1000),log=log.getvalue()[-3000:])))
"""


def command(name, files):
    args = test_command(name)
    args[-1] = HARNESS
    return args, json.dumps(module_layout(files)).encode()
