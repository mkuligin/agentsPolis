from __future__ import annotations

import argparse
import json
from pathlib import Path

from core.task_migrations import migrate_task
from core.task_schema import validate_task


def _rewrite(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=True)
    tmp.replace(path)


def migrate_workspace(root: Path, apply_changes: bool) -> tuple[int, int]:
    scanned = 0
    changed = 0
    for path in sorted(root.glob("queue/**/*.json")):
        scanned += 1
        with path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        migrated = validate_task(migrate_task(raw))
        if migrated == raw:
            continue
        changed += 1
        if apply_changes:
            _rewrite(path, migrated)
    return scanned, changed


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate workspace task files to the current schema.")
    parser.add_argument("workspace", nargs="?", default="workspace", help="Path to the workspace directory")
    parser.add_argument("--check", action="store_true", help="Report pending migrations without rewriting files")
    args = parser.parse_args()

    root = Path(args.workspace)
    scanned, changed = migrate_workspace(root, apply_changes=not args.check)
    mode = "check" if args.check else "apply"
    print(f"mode={mode} scanned={scanned} changed={changed} workspace={root}")


if __name__ == "__main__":
    main()
