"""Trusted deterministic STATUS patch staging; no repository write or Git push."""

import difflib
from pathlib import Path

from nina.sps.layers.knowledge.modules.snapshot_management.baseline import digest

LOCAL_BASE = "# Nina — local research status\n\n## Maintenance log\n"


def _base():
    package = Path(__file__).resolve().parents[5]
    repo = package.parents[1]
    target = repo / "docs" / "STATUS.md"
    # In an installed package there may be no authorized checkout. Stage a
    # local projection instead of silently picking or writing another checkout.
    if (
        package.parent.name == "src" and (repo / "README.md").is_file()
        and (repo / "AGENTS.md").is_file() and target.is_file()
        and not target.is_symlink() and not target.parent.is_symlink()
    ):
        original = target.read_bytes().decode("utf-8")
        if "## Maintenance log\n" in original:
            return original, "docs/STATUS.md"
    return LOCAL_BASE, "local status projection"


def stage_status(capability, verification, snapshot_id, operation):
    base, target = _base()
    row = (
        f"\n- Local reviewed research revision: `{capability['capability_id']}` "
        f"({operation}, revision `{capability['revision_id']}`); "
        f"source SHA256 `{capability['source_sha256']}`; snapshot `{snapshot_id}`; "
        f"trusted suite `{verification['suite']}`, "
        f"{sum(verification['checks'].values())}/{len(verification['checks'])} checks passed. "
        "Local evidence; live model/target evaluation and repository publication are separate.\n"
    )
    updated = base.replace("## Maintenance log\n", "## Maintenance log\n" + row, 1)
    if updated == base:
        raise ValueError("Unable to stage trusted STATUS change.")
    patch = "".join(difflib.unified_diff(
        base.splitlines(keepends=True), updated.splitlines(keepends=True),
        fromfile="before/docs/STATUS.md", tofile="after/docs/STATUS.md",
    ))
    return {
        "target": target, "base_sha256": digest(base), "after_sha256": digest(updated),
        "patch": patch, "state": "staged_local_review",
    }
