import json
import os
import subprocess
import sys
from pathlib import Path

from nina.sps.layers.knowledge.modules.code_knowledge_graph.indexing import index_python_package


def test_graph_indexes_symbols_and_local_imports_without_executing_code(tmp_path):
    package = tmp_path / "sample"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "skills.py").write_text("def summarize(): pass\n", encoding="utf-8")
    (package / "assistant.py").write_text(
        'from . import skills\nimport json\nraise RuntimeError("must not execute")\n'
        "class Assistant:\n    def help(self): pass\n",
        encoding="utf-8",
    )
    (package / "broken.py").write_text("def (", encoding="utf-8")

    graph = index_python_package(package)
    assert [module.name for module in graph.modules] == [
        "sample",
        "sample.assistant",
        "sample.skills",
    ]
    assert graph.modules[1].symbols == ("Assistant", "Assistant.help")
    assert [(edge.source, edge.target) for edge in graph.dependencies] == [
        ("sample.assistant", "sample.skills"),
    ]
    assert [issue.path for issue in graph.issues] == ["broken.py"]
    assert str(tmp_path) not in json.dumps(graph.to_dict())


def test_cli_exports_components():
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[3] / "src")}
    run = subprocess.run(
        [sys.executable, "-m", "nina.sps", "components"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    first = json.loads(run.stdout)["components"][0]
    assert (first["layer_id"], first["key"]) == ("L1", "software_dna")
