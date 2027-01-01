"""Immutable research graph snapshots bound to captured source and registry evidence."""

import hashlib
import json
from pathlib import Path, PurePosixPath
from dataclasses import asdict

from nina.sps.architecture import SPS_LAYERS
from tempfile import TemporaryDirectory

from nina.sps.layers.knowledge.modules.code_knowledge_graph.indexing import index_python_package
from nina.sps.layers.knowledge.modules.snapshot_management.baseline import canonical_json, capture_sources, digest


def package_root():
    return Path(__file__).resolve().parents[6]


def graph_for_sources(sources):
    """Index the exact retained source bytes, never import the candidate."""
    with TemporaryDirectory() as folder:
        root = Path(folder) / "nina"
        for name, record in sources.items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts or "\\" in name:
                raise ValueError("Invalid snapshot source path.")
            raw = record["text"].encode("utf-8")
            if hashlib.sha256(raw).hexdigest() != record["sha256"]:
                raise ValueError("Source evidence hash mismatch.")
            path = root.joinpath(*relative.parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        graph = json.loads(canonical_json(index_python_package(root).to_dict()))
    if graph["issues"]:
        raise ValueError("Revision contains unindexed Python modules.")
    return graph


def _graph_delta(before, after):
    left = {row["name"]: row for row in before["modules"]}
    right = {row["name"]: row for row in after["modules"]}
    old = {(r["source"], r["target"]) for r in before["dependencies"]}
    new = {(r["source"], r["target"]) for r in after["dependencies"]}
    return {
        "modules": {name: right.get(name) for name in sorted(left.keys() | right.keys())
                    if left.get(name) != right.get(name)},
        "edges_added": [list(edge) for edge in sorted(new - old)],
        "edges_removed": [list(edge) for edge in sorted(old - new)],
    }


def capture_revision(baseline, registry, stage, generated=None, *, sources=None):
    core = capture_sources(package_root()) if sources is None else sources
    all_sources = dict(core)
    if generated:
        path, source = generated
        if path in all_sources:
            raise ValueError("Generated source would collide with protected code.")
        all_sources[path] = {"text": source, "sha256": hashlib.sha256(source.encode()).hexdigest()}
    graph = graph_for_sources(all_sources)
    base_sources = baseline["source"]
    payload = {
        "base_snapshot_id": baseline["snapshot_id"],
        "stage": stage,
        "registry": registry,
        "manifest": [asdict(layer) for layer in SPS_LAYERS],
        "source_delta": {
            name: all_sources.get(name)
            for name in sorted(base_sources.keys() | all_sources.keys())
            if base_sources.get(name) != all_sources.get(name)
        },
        "source_hashes": {name: record["sha256"] for name, record in sorted(all_sources.items())},
        "graph_delta": _graph_delta(baseline["graph"], graph),
    }
    payload = json.loads(canonical_json(payload))
    return {"snapshot_id": digest(canonical_json(payload)), **payload}


def materialize(baseline, revision):
    if revision is None:
        return baseline
    body = {key: value for key, value in revision.items() if key != "snapshot_id"}
    if (
        revision["base_snapshot_id"] != baseline["snapshot_id"]
        or digest(canonical_json(body)) != revision["snapshot_id"]
    ):
        raise ValueError("Revision snapshot integrity check failed.")
    sources = dict(baseline["source"])
    for name, row in revision["source_delta"].items():
        if row is None:
            sources.pop(name, None)
        else:
            sources[name] = row
    if {name: hashlib.sha256(row["text"].encode()).hexdigest() for name, row in sources.items()} != revision["source_hashes"]:
        raise ValueError("Revision source hash mismatch.")
    graph = baseline["graph"]
    nodes = {row["name"]: row for row in graph["modules"]}
    delta = revision["graph_delta"]
    for name, row in delta["modules"].items():
        if row is None:
            nodes.pop(name, None)
        else:
            nodes[name] = row
    edges = {(r["source"], r["target"]) for r in graph["dependencies"]}
    edges.difference_update(tuple(edge) for edge in delta["edges_removed"])
    edges.update(tuple(edge) for edge in delta["edges_added"])
    return {
        "snapshot_id": revision["snapshot_id"], "stage": revision["stage"],
        "source": sources, "registry": revision["registry"], "manifest": revision.get("manifest", baseline["manifest"]),
        "graph": {
            "schema_version": graph["schema_version"],
            "modules": [nodes[name] for name in sorted(nodes)],
            "dependencies": [{"source": a, "target": b} for a, b in sorted(edges)],
            "issues": [],
        },
    }
