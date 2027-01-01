import re
from pathlib import Path

from nina.sps.architecture import SPS_LAYERS, get_layer


def test_layer_components_and_subcomponents_match_repository():
    layers_root = Path(__file__).resolve().parents[3] / "src/nina/sps/layers"
    assert len({component.key for component in SPS_LAYERS}) == 10
    for component in SPS_LAYERS:
        assert re.fullmatch(r"[a-z]+(?:_[a-z]+)*", component.key)
        modules = layers_root / component.key / "modules"
        assert {item.key for item in component.subcomponents} == {
            path.name
            for path in modules.iterdir()
            if path.is_dir() and (path / "__init__.py").is_file()
        }


def test_code_graph_has_named_nested_components():
    graph = next(
        child for child in get_layer("L4").subcomponents if child.key == "code_knowledge_graph"
    )
    assert {part.key for part in graph.subcomponents} == {
        "indexing",
        "parsing",
        "queries",
        "relationships",
        "storage",
    }
