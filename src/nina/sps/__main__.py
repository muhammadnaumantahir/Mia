"""Architecture, static graph and explicit research baseline commands."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .architecture import SPS_ARCHITECTURE_VERSION, SPS_LAYERS
from .layers.knowledge.modules.code_knowledge_graph.indexing import index_python_package


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("components", help="Export the SPS component manifest as JSON.")
    graph = commands.add_parser("code-graph", help="Index local Python code without executing it.")
    graph.add_argument(
        "package",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[1],
        help="Python package directory (defaults to Nina's own package).",
    )
    baseline = commands.add_parser("freeze-baseline", help="Freeze a disposable task baseline locally.")
    baseline.add_argument("folder", type=Path, help="Local research evidence directory.")
    commands.add_parser("capabilities", help="Export the active baseline task registry.")
    experiment = commands.add_parser("run-experiments", help="Run isolated paired task scenarios.")
    experiment.add_argument("folder", type=Path, help="Research evidence directory (Nina data folder/research).")
    experiment.add_argument("--repeats", type=int, default=3)
    model = experiment.add_mutually_exclusive_group(required=True)
    model.add_argument("--fixture-model", action="store_true", help="Deterministic synthetic candidate workflow, not live AI.")
    model.add_argument("--ollama-model", help="Installed local model; interactive candidate approval required.")
    export = commands.add_parser("export-experiments", help="Verify and export actual trial results as JSON.")
    export.add_argument("folder", type=Path)
    export.add_argument("--experiment-id")
    export.add_argument("--full", action="store_true", help="Include referenced immutable baseline and lifecycle events.")
    args = parser.parse_args()
    if args.command == "components":
        result = {
            "architecture_version": SPS_ARCHITECTURE_VERSION,
            "components": [asdict(layer) for layer in SPS_LAYERS],
        }
    elif args.command == "capabilities":
        from .layers.software_dna.modules.capability_registry import TaskCapabilityRegistry

        result = TaskCapabilityRegistry().export()
    elif args.command == "freeze-baseline":
        from .layers.knowledge.modules.snapshot_management.baseline import BaselineStore

        snapshot = BaselineStore(args.folder).freeze()
        result = {
            "snapshot_id": snapshot["snapshot_id"],
            "captured_at": snapshot["captured_at"],
            "source_files": len(snapshot["source"]),
            "graph_modules": len(snapshot["graph"]["modules"]),
            "active_capabilities": len(snapshot["registry"]),
            "verification": snapshot["verification"],
        }
    elif args.command == "run-experiments":
        from .runtime.experiments import run_experiments

        try:
            if args.fixture_model:
                result = run_experiments(args.folder, repeats=args.repeats)
            else:
                import sys
                from .runtime.experiment_model import local_ollama_generator

                if not sys.stdin.isatty():
                    parser.error("Live model experiments require interactive approval.")

                def approve(candidate):
                    detail = candidate["event"]["details"]
                    if candidate["event"]["kind"] == "rollback_review":
                        print(json.dumps({"prior_revision_id": detail["prior_revision_id"],
                                          "resulting_revision_id": detail["resulting_revision_id"],
                                          "status_patch": detail["status_patch"]}, indent=2), file=sys.stderr)
                    else:
                        print(json.dumps({"source": detail["source"],
                                          "verification": detail["verification"],
                                          "status_patch": detail["status_patch"],
                                          "candidate_sha256": candidate["event_hash"]}, indent=2), file=sys.stderr)
                    print("Approve this exact change in the disposable trial? Type APPROVE:", file=sys.stderr)
                    return input() == "APPROVE"

                result = run_experiments(args.folder, repeats=args.repeats,
                                         generator=local_ollama_generator(args.ollama_model),
                                         reviewer=approve, model="live-ollama:" + args.ollama_model)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    elif args.command == "export-experiments":
        from .runtime.experiments import export_experiments

        try:
            result = export_experiments(args.folder, experiment_id=args.experiment_id, full=args.full)
        except (ValueError, OSError, KeyError) as error:
            parser.error(str(error))
    else:
        try:
            result = index_python_package(args.package).to_dict()
        except ValueError as error:
            parser.error(str(error))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
