"""Run a self-contained Python unittest module without mounting host files."""


def test_command(name):
    script = """import sys,unittest
source=sys.stdin.read()
ns={'__name__':'candidate'}
exec(compile(source,'candidate.py','exec'),ns)
suite=unittest.TestSuite()
for value in ns.values():
    if isinstance(value,type) and issubclass(value,unittest.TestCase) and value is not unittest.TestCase:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(value))
if not suite.countTestCases():
    sys.exit('No unittest.TestCase methods found')
result=unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
"""
    return [
        "run",
        "--name",
        name,
        "--rm",
        "-i",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--memory=256m",
        "--pids-limit=32",
        "--cpus=1",
        "--user=65534:65534",
        "python:3.12-slim",
        "timeout",
        "30",
        "python",
        "-I",
        "-B",
        "-c",
        script,
    ]

