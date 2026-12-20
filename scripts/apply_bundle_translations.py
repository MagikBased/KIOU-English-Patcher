#!/usr/bin/env python3
"""Apply CSV string translations to a directory of Unity bundle files."""

from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path
from typing import Any

import UnityPy


# These values are consumed by gameplay code and sent to the server.  They look
# like display text, but translating them makes story CPU-match requests fail
# server validation.  Visible speaker names elsewhere remain translatable.
PROTECTED_COMMAND_ARGS = {("CPU_MATCH", "opponentName")}


def load_translations(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        translations = {}
        for row in reader:
            source = row.get("source")
            target = row.get("target")
            if not source or not target or source == target:
                continue
            translations[source] = target
            if "\n" in source:
                translations[source.replace("\n", "\r\n")] = target.replace("\n", "\r\n")
        return translations


def protected_original(value: str, translations: dict[str, str]) -> str:
    """Return the most likely original for a previously translated control value."""
    if value in translations:
        return value
    candidates = [source for source, target in translations.items() if target == value]
    if not candidates:
        return value
    # Internal identifiers conventionally use the compact spelling when the
    # translation table contains both display (spaced) and compact variants.
    return min(candidates, key=lambda source: (sum(char.isspace() for char in source), len(source)))


def replace_strings(
    value: Any,
    translations: dict[str, str],
    command_name: str | None = None,
) -> tuple[Any, int]:
    if isinstance(value, str):
        target = translations.get(value)
        if target is None:
            return value, 0
        return target, 1
    if isinstance(value, list):
        total = 0
        for index, child in enumerate(value):
            value[index], count = replace_strings(child, translations, command_name)
            total += count
        return value, total
    if isinstance(value, dict):
        current_command = value.get("CommandName", command_name)
        arg_key = value.get("Key")
        arg_value = value.get("Value")
        if (
            isinstance(current_command, str)
            and isinstance(arg_key, str)
            and isinstance(arg_value, str)
            and (current_command, arg_key) in PROTECTED_COMMAND_ARGS
        ):
            original = protected_original(arg_value, translations)
            if original != arg_value:
                value["Value"] = original
                return value, 1
            return value, 0
        total = 0
        for key, child in list(value.items()):
            value[key], count = replace_strings(child, translations, current_command)
            total += count
        return value, total
    return value, 0


def patch_bundle(bundle_path: Path, translations: dict[str, str]) -> dict[str, Any] | None:
    env = UnityPy.load(bundle_path.read_bytes())
    replacements = 0
    changed_objects: list[dict[str, Any]] = []

    for obj in env.objects:
        if obj.type.name != "MonoBehaviour":
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        patched_tree, count = replace_strings(tree, translations)
        if count == 0:
            continue
        obj.save_typetree(patched_tree)
        replacements += count
        changed_objects.append({"path_id": obj.path_id, "type": "MonoBehaviour", "replacements": count})

    if replacements == 0:
        return None
    bundle_path.write_bytes(env.file.save())
    return {
        "bundle_file": bundle_path.name,
        "replacements": replacements,
        "changed_objects": changed_objects,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--patched-dir", required=True, type=Path)
    parser.add_argument(
        "--translations",
        required=True,
        type=Path,
        action="append",
        help="Translation CSV. May be supplied more than once.",
    )
    parser.add_argument("--glob", default="*")
    parser.add_argument("--report", default="reports/bundle_patch_report.json", type=Path)
    args = parser.parse_args()

    translations: dict[str, str] = {}
    for translations_path in args.translations:
        translations.update(load_translations(translations_path))
    if not translations:
        paths = ", ".join(str(path) for path in args.translations)
        raise SystemExit(f"No non-empty translations loaded from {paths}")

    if args.patched_dir.exists():
        shutil.rmtree(args.patched_dir)
    shutil.copytree(args.source_dir, args.patched_dir)

    reports: list[dict[str, Any]] = []
    for bundle_path in sorted(path for path in args.patched_dir.rglob(args.glob) if path.is_file()):
        report = patch_bundle(bundle_path, translations)
        if report:
            print(
                f"{report['bundle_file']}: "
                f"{report['replacements']} replacements in {len(report['changed_objects'])} objects"
            )
            reports.append(report)

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.report}")
    print(f"Patched {len(reports)} bundles with {sum(r['replacements'] for r in reports)} replacements")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
