#!/usr/bin/env python3
"""Validate dashboard/registry.json against inject-tool/registry.json."""

import json
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

INJECT_REGISTRY = os.path.join(ROOT_DIR, "inject-tool", "registry.json")
DASHBOARD_REGISTRY = os.path.join(ROOT_DIR, "dashboard", "registry.json")

VALID_PATTERNS = {"init", "bundle"}
CANONICAL_ARCHS = {
    "amd64": "amd64",
    "x86_64": "amd64",
    "arm64": "arm64",
    "aarch64": "arm64",
    "s390x": "s390x",
    "ppc64le": "ppc64le",
}


def validate(inject, dashboard):
    """Return a list of problems; one slug may appear in several entries."""
    inject_tools = inject["tools"]
    provider_ids = {p["id"] for p in dashboard.get("providers", [])}
    errors = []
    by_slug = {}

    for tool in dashboard.get("tools", []):
        image = tool.get("injectorImage", "")
        slug = image.rsplit("/", 1)[-1].split(":")[0] if "/" in image else ""
        if not slug:
            errors.append(f"Tool '{tool.get('name')}' has no parseable slug from injectorImage '{image}'")
            continue
        if slug not in inject_tools:
            errors.append(f"Tool '{slug}' in dashboard registry not found in inject-tool/registry.json")
            continue
        inject_entry = inject_tools[slug]
        if tool.get("pattern") not in VALID_PATTERNS:
            errors.append(f"{slug}: invalid pattern '{tool.get('pattern')}'")
        if tool.get("binary") != inject_entry["binary"]:
            errors.append(
                f"{slug}: binary mismatch — dashboard='{tool.get('binary')}', "
                f"inject-tool='{inject_entry['binary']}'"
            )
        if tool.get("providerId") not in provider_ids:
            errors.append(f"Tool '{tool.get('name')}' references unknown provider '{tool.get('providerId')}'")
        by_slug.setdefault(slug, []).append(tool)

    for slug, entries in by_slug.items():
        expected = inject_tools[slug]["pattern"]
        if not any(e.get("pattern") == expected for e in entries):
            errors.append(f"{slug}: no dashboard entry uses the inject-tool pattern '{expected}'")
        archs = []
        for entry in entries:
            if "arch" not in entry:
                if len(entries) > 1:
                    errors.append(
                        f"{slug}: entry '{entry.get('name')}' must declare arch "
                        "when a slug has several entries"
                    )
                continue
            arch = entry.get("arch")
            if not isinstance(arch, list) or not arch or not all(isinstance(value, str) for value in arch):
                errors.append(f"{slug}: arch must be a non-empty list")
                continue
            for value in arch:
                if value not in CANONICAL_ARCHS:
                    errors.append(f"{slug}: unsupported arch '{value}'")
                else:
                    archs.append(CANONICAL_ARCHS[value])
        if len(archs) != len(set(archs)):
            errors.append(f"{slug}: arch lists overlap between dashboard entries")

    return errors


def main():
    with open(INJECT_REGISTRY, encoding="utf-8") as f:
        inject = json.load(f)
    with open(DASHBOARD_REGISTRY, encoding="utf-8") as f:
        dashboard = json.load(f)

    errors = validate(inject, dashboard)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"dashboard/registry.json is valid ({len(dashboard.get('tools', []))} tools)")


if __name__ == "__main__":
    main()
