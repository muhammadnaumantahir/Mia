from pathlib import Path
from mia.sps.architecture import SPS_LAYERS

def walk(nodes, root):
    for node in nodes:
        yield root/node.key
        yield from walk(node.subcomponents, root/node.key)

def test_manifest():
    root = Path('src/mia/sps/layers')
    expected = {p for layer in SPS_LAYERS for p in walk(layer.subcomponents,root/layer.key/'modules')}
    assert len(SPS_LAYERS)==10 and len(expected)==79
    assert expected == {p for p in root.glob('*/modules/**/*') if p.is_dir() and p.name!='__pycache__'}
