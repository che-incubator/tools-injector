# Dashboard Registry and OpenCode Multi-Arch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship PR #72 as the strict replacement of `che-ai-tool-images`: a dashboard `ai-tool-registry` with three tools, and one `opencode:next` index covering amd64, arm64, s390x, and ppc64le.

**Architecture:** Hand-maintained `dashboard/registry.json` validated against `inject-tool/registry.json`; OpenCode native image for amd64/arm64 plus a Node headless image for s390x/ppc64le merged by digest into one tag; a `uname -m` guard in the CLI registry for the native-only path.

**Tech Stack:** Python 3 (stdlib only), Docker buildx/imagetools, GitHub Actions, Bash.

**Spec:** `docs/superpowers/specs/2026-12-01-dashboard-registry-opencode-multiarch-design.md`

## Global Constraints

- `OPENCODE_VERSION` / `dockerfiles/opencode/VERSION` must stay `v1.19.6` in `Dockerfile`, `Dockerfile.node`, and `inject-tool/registry.json`.
- Dashboard tools use `quay.io/che-incubator/tools-injector/<slug>:next`; both OpenCode entries use the `opencode` image and `GOOGLE_GENERATIVE_AI_API_KEY`.
- `dashboard/registry.json` lists only `anthropic/claude`, `google/gemini`, `opencodeai/opencode`.
- No new runtime dependencies; scripts use the Python standard library.
- New copied files keep their EPL-2.0 headers.
- Do not push until Task 8; verify the PR head repository first.
- Work in the existing worktree `/Users/okurinny/Workspace/che-incubator/tools-injector-worktrees/feat-dashboard-registry` on branch `feat/dashboard-registry`.

## File Structure

| Path | Responsibility |
|---|---|
| `dashboard/registry.json` | Hand-maintained dashboard catalog (3 tools + OpenCode headless) |
| `scripts/validate-dashboard-registry.py` | Cross-check dashboard entries against the CLI registry |
| `scripts/test_validate_dashboard_registry.py` | Unit tests for the validator |
| `dockerfiles/opencode/Dockerfile.node` | s390x/ppc64le headless image (Node bundle) |
| `dockerfiles/opencode/node/` | Node bundle build inputs (`build.ts`, `node-cli.ts`, `opencode.sh`, `package*.json`) |
| `tests/opencode-injection-smoke.sh` | In-image and CI smoke test for both patterns |
| `tests/opencode-node-acceptance.mjs` | Node bundle acceptance test (run/serve/models/providers) |
| `.github/workflows/opencode-multiarch.yml` | Reusable digest-build + merge workflow (`workflow_call`) |
| `.github/workflows/opencode-compatibility.yml` | Per-arch build + smoke test on PRs |
| `.github/workflows/pr.yml` | Change detection, OpenCode job, dashboard validation, version pins |
| `.github/workflows/release.yml` | `next` release incl. OpenCode index |
| `.github/workflows/version-bump.yml` | Bump `Dockerfile.node` along with `Dockerfile` |
| `inject-tool/registry.json` | OpenCode injector guard for unsupported architectures |
| `README.md`, `CONTRIBUTING.md`, `inject-tool/setup.sh` | Docs and dead reference |

---

### Task 1: Merge origin/main and resolve conflicts

**Files:**
- Modify (merge): `.github/workflows/pr.yml`, `.github/workflows/version-bump.yml`, `README.md`, `dockerfiles/gemini-cli/Dockerfile`, `Makefile`
- Modify: `inject-tool/setup.sh:8`

**Interfaces:**
- Consumes: nothing
- Produces: a branch that contains all of `origin/main` (registry-driven matrices, `check-registry-versions`, `check-tool-registration`, Gemini `sh` wrapper)

- [ ] **Step 1: Fetch and merge**

```bash
git fetch origin main
git merge origin/main
```

Expected: conflicts in `README.md`, `.github/workflows/pr.yml`, `.github/workflows/version-bump.yml`, `dockerfiles/gemini-cli/Dockerfile`; `Makefile` auto-merges.

- [ ] **Step 2: Resolve workflows and Gemini Dockerfile to main's version**

```bash
git checkout --theirs -- .github/workflows/pr.yml .github/workflows/version-bump.yml dockerfiles/gemini-cli/Dockerfile
git add .github/workflows/pr.yml .github/workflows/version-bump.yml dockerfiles/gemini-cli/Dockerfile
```

`--theirs` is `origin/main` here. The PR's Dashboard validation job is re-added in Task 2.

- [ ] **Step 3: Keep the PR's README, auto-merged Makefile**

```bash
git checkout --ours -- README.md && git add README.md
git add Makefile
```

The README table and sections are rewritten in Task 7.

- [ ] **Step 4: Remove the dead setup-dev.sh reference**

In `inject-tool/setup.sh`, delete this line before `set -euo pipefail`:

```bash
# For development/testing in a personal namespace, use setup-dev.sh instead.
```

Keep `set -euo pipefail`. `setup-dev.sh` was deleted by the preceding PR commit.

- [ ] **Step 5: Verify the merge state**

```bash
git diff --check
python3 -c "import json; json.load(open('inject-tool/registry.json')); json.load(open('dashboard/registry.json'))"
bash -n inject-tool/setup.sh
make validate-dashboard-registry
```

Expected: no whitespace errors, both JSON files parse, `setup.sh` parses, validator prints `dashboard/registry.json is valid (5 tools)` (the old registry still lists Goose and Kilocode).

- [ ] **Step 6: Commit the merge**

```bash
git add inject-tool/setup.sh
git commit -m "Merge origin/main into feat/dashboard-registry"
```

---

### Task 2: Dashboard registry and validator

**Files:**
- Modify: `dashboard/registry.json`
- Modify: `scripts/validate-dashboard-registry.py`
- Create: `scripts/test_validate_dashboard_registry.py`
- Modify: `Makefile:134-136`
- Modify: `.github/workflows/pr.yml` (add job)

**Interfaces:**
- Consumes: `inject-tool/registry.json` (`tools.<slug>.{pattern,binary}`)
- Produces: `validate(inject: dict, dashboard: dict) -> list[str]`; the `dashboard/registry.json` consumed by `inject-tool/setup.sh`

- [ ] **Step 1: Write the failing tests**

Create `scripts/test_validate_dashboard_registry.py`:

```python
#!/usr/bin/env python3
"""Tests for validate-dashboard-registry.py."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("validate-dashboard-registry.py")
_spec = importlib.util.spec_from_file_location("vdr", SCRIPT)
vdr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vdr)

INJECT = {"tools": {
    "opencode": {"pattern": "init", "binary": "opencode"},
    "gemini-cli": {"pattern": "bundle", "binary": "gemini"},
}}
PROVIDERS = [{"id": "p"}]


def tool(**kw):
    base = {
        "providerId": "p",
        "name": "T",
        "binary": "opencode",
        "pattern": "init",
        "injectorImage": "quay.io/x/opencode:next",
        "arch": ["amd64"],
    }
    base.update(kw)
    return dict(base)


class ValidateTest(unittest.TestCase):
    def check(self, tools, providers=PROVIDERS, inject=INJECT):
        return vdr.validate(inject, {"providers": providers, "tools": tools})

    def test_multi_pattern_same_slug_is_valid(self):
        self.assertEqual(self.check([
            tool(arch=["amd64", "arm64"]),
            tool(pattern="bundle", arch=["s390x", "ppc64le"]),
        ]), [])

    def test_every_slug_must_keep_the_cli_pattern(self):
        errors = self.check([tool(pattern="bundle", arch=["amd64"])])
        self.assertTrue(any("inject-tool pattern 'init'" in e for e in errors), errors)

    def test_overlapping_arch_lists_are_rejected(self):
        errors = self.check([tool(), tool(pattern="bundle", arch=["amd64"])])
        self.assertTrue(any("overlap" in e for e in errors), errors)

    def test_unknown_provider_is_rejected(self):
        errors = self.check([tool(providerId="missing")])
        self.assertTrue(any("unknown provider" in e for e in errors), errors)

    def test_binary_mismatch_is_rejected(self):
        errors = self.check([tool(binary="other")])
        self.assertTrue(any("binary mismatch" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the tests to confirm they fail**

```bash
python3 scripts/test_validate_dashboard_registry.py
```

Expected: `AttributeError: module 'vdr' has no attribute 'validate'`.

- [ ] **Step 3: Rewrite the validator**

Replace `scripts/validate-dashboard-registry.py` with:

```python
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
        archs = [a for e in entries for a in e.get("arch", [])]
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
```

- [ ] **Step 4: Run the tests and confirm they pass**

```bash
python3 scripts/test_validate_dashboard_registry.py
```

Expected: 5 tests pass.

- [ ] **Step 5: Replace the dashboard registry**

Replace `dashboard/registry.json` with:

```json
{
  "providers": [
    {
      "id": "anthropic/claude",
      "name": "Claude",
      "publisher": "Anthropic",
      "description": "Anthropic Claude AI coding assistant for terminal — autonomous coding, debugging, and codebase exploration.",
      "docsUrl": "https://docs.anthropic.com/claude/reference/getting-started-with-the-api",
      "icon": "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@latest/icons/claudecode-color.svg",
      "tags": ["Tech-Preview"]
    },
    {
      "id": "google/gemini",
      "name": "Gemini",
      "publisher": "Google",
      "description": "Google Gemini AI assistant for the terminal — chat, code generation, and agentic workflows.",
      "docsUrl": "https://ai.google.dev/gemini-api/docs/quickstart",
      "icon": "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@latest/icons/geminicli.svg",
      "tags": ["Tech-Preview"]
    },
    {
      "id": "opencodeai/opencode",
      "name": "OpenCode",
      "publisher": "opencode.ai",
      "description": "Open-source terminal AI coding agent supporting 75+ LLM providers including Claude, GPT, Gemini, and local models.",
      "docsUrl": "https://opencode.ai",
      "icon": "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@latest/icons/opencode.svg",
      "tags": ["Tech-Preview"]
    }
  ],
  "tools": [
    {
      "providerId": "anthropic/claude",
      "tag": "next",
      "name": "Claude Code",
      "url": "https://claude.ai/code",
      "binary": "claude",
      "pattern": "init",
      "injectorImage": "quay.io/che-incubator/tools-injector/claude-code:next",
      "envVarName": "ANTHROPIC_API_KEY",
      "arch": ["amd64", "arm64"]
    },
    {
      "providerId": "google/gemini",
      "tag": "next",
      "name": "Gemini CLI",
      "url": "https://github.com/google-gemini/gemini-cli",
      "binary": "gemini",
      "pattern": "bundle",
      "injectorImage": "quay.io/che-incubator/tools-injector/gemini-cli:next",
      "envVarName": "GEMINI_API_KEY",
      "arch": ["amd64", "arm64", "s390x", "ppc64le"],
      "setupCommand": "mkdir -p \"$HOME/.gemini\"; [ -f \"$HOME/.gemini/projects.json\" ] || echo '{\"projects\":{}}' > \"$HOME/.gemini/projects.json\""
    },
    {
      "providerId": "opencodeai/opencode",
      "tag": "next",
      "name": "OpenCode",
      "url": "https://opencode.ai",
      "binary": "opencode",
      "pattern": "init",
      "injectorImage": "quay.io/che-incubator/tools-injector/opencode:next",
      "envVarName": "GOOGLE_GENERATIVE_AI_API_KEY",
      "arch": ["amd64", "arm64"]
    },
    {
      "providerId": "opencodeai/opencode",
      "tag": "next",
      "name": "OpenCode (headless)",
      "url": "https://opencode.ai",
      "binary": "opencode",
      "pattern": "bundle",
      "injectorImage": "quay.io/che-incubator/tools-injector/opencode:next",
      "envVarName": "GOOGLE_GENERATIVE_AI_API_KEY",
      "arch": ["s390x", "ppc64le"]
    }
  ],
  "defaultAiProviders": ["anthropic/claude"]
}
```

- [ ] **Step 6: Make the Makefile target run the tests**

Replace the target in `Makefile`:

```make
.PHONY: validate-dashboard-registry
validate-dashboard-registry: ## Validate dashboard/registry.json against inject-tool/registry.json
	@python3 scripts/validate-dashboard-registry.py
	@python3 scripts/test_validate_dashboard_registry.py
```

- [ ] **Step 7: Re-add the dashboard validation job to pr.yml**

Add after the `check-tool-registration` job in `.github/workflows/pr.yml`:

```yaml
  validate-dashboard-registry:
    runs-on: ubuntu-latest
    steps:
      - name: "Checkout source code"
        uses: actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10 # v6
        with:
          persist-credentials: false
      - name: "Validate dashboard registry"
        run: make validate-dashboard-registry
```

- [ ] **Step 8: Verify and commit**

```bash
make validate-dashboard-registry
```

Expected: `dashboard/registry.json is valid (4 tools)` and the unit tests pass.

```bash
git add dashboard/registry.json scripts/validate-dashboard-registry.py scripts/test_validate_dashboard_registry.py Makefile .github/workflows/pr.yml
git commit -m "feat: expose three AI tools in the dashboard registry"
```

---

### Task 3: Port the OpenCode Node headless image and tests

**Files:**
- Create: `dockerfiles/opencode/Dockerfile.node`
- Create: `dockerfiles/opencode/node/{build.ts,node-cli.ts,opencode.sh,package.json,package-lock.json}`
- Create: `tests/opencode-injection-smoke.sh`, `tests/opencode-node-acceptance.mjs`
- Modify: `docs/superpowers/specs/2026-12-01-dashboard-registry-opencode-multiarch-design.md` (node path)

**Interfaces:**
- Consumes: `OPENCODE_VERSION=v1.19.6`, the upstream `anomalyco/opencode` tag `v1.19.6`
- Produces: an s390x/ppc64le image with `/opt/opencode/` (bundle pattern) and `/usr/local/bin/opencode`; the smoke test used by Tasks 4 and 8

- [ ] **Step 1: Copy the upstream files**

```bash
C=/Users/okurinny/Workspace/che-incubator/che-ai-tool-images
git -C "$C" fetch origin main
mkdir -p dockerfiles/opencode/node tests
git -C "$C" show origin/main:dockerfiles/opencode/Dockerfile.node > dockerfiles/opencode/Dockerfile.node
for f in build.ts node-cli.ts opencode.sh package.json package-lock.json; do
  git -C "$C" show "origin/main:dockerfiles/opencode-node/$f" > "dockerfiles/opencode/node/$f"
done
git -C "$C" show origin/main:tests/opencode-injection-smoke.sh > tests/opencode-injection-smoke.sh
git -C "$C" show origin/main:tests/opencode-node-acceptance.mjs > tests/opencode-node-acceptance.mjs
chmod +x tests/opencode-injection-smoke.sh
```

- [ ] **Step 2: Point Dockerfile.node at this repo's layout and pin**

```bash
sed -i '' -e 's#^ARG OPENCODE_VERSION=v1\.18\.14#ARG OPENCODE_VERSION=v1.19.6#' \
  -e 's#dockerfiles/opencode-node/#dockerfiles/opencode/node/#g' \
  dockerfiles/opencode/Dockerfile.node
grep -n "OPENCODE_VERSION=v1.19.6\|dockerfiles/opencode/node/" dockerfiles/opencode/Dockerfile.node
```

Expected: three `ARG OPENCODE_VERSION=v1.19.6` lines and `dockerfiles/opencode/node/` in all three COPY lines.

- [ ] **Step 3: Let the smoke test accept an init image without opencode-bin**

In `tests/opencode-injection-smoke.sh`, replace:

```sh
    cp /usr/local/bin/opencode "$scratch/injected-tools/bin/opencode"
    cp /usr/local/bin/opencode-bin "$scratch/injected-tools/bin/opencode-bin"
```

with:

```sh
    cp /usr/local/bin/opencode "$scratch/injected-tools/bin/opencode"
    # tools-injector's native image ships only the main binary; older images also had opencode-bin.
    if [ -e /usr/local/bin/opencode-bin ]; then
        cp /usr/local/bin/opencode-bin "$scratch/injected-tools/bin/opencode-bin"
    fi
```

- [ ] **Step 4: Fix the spec's node path**

```bash
sed -i '' 's#dockerfiles/opencode-node/#dockerfiles/opencode/node/#g' docs/superpowers/specs/2026-12-01-dashboard-registry-opencode-multiarch-design.md
```

- [ ] **Step 5: Verify the pin and the native image**

```bash
test "$(cat dockerfiles/opencode/VERSION)" = "v1.19.6"
git ls-remote --tags https://github.com/anomalyco/opencode.git v1.19.6
make docker-build-local-opencode PLATFORM=linux/arm64   # linux/amd64 on Intel hosts
docker run --rm --platform linux/arm64 --user 10001 --read-only \
  --tmpfs /tmp:rw,exec,mode=1777 -v "$PWD/tests:/validation:ro" \
  -e OPENCODE_EXPECTED_VERSION=v1.19.6 --entrypoint sh \
  quay.io/che-incubator/tools-injector/opencode:next /validation/opencode-injection-smoke.sh
```

Expected: the tag exists, and the smoke test prints `PASS OpenCode 1.19.6 init injection ...`. s390x/ppc64le are covered by CI (QEMU); do not build them locally.

- [ ] **Step 6: Commit**

```bash
git add dockerfiles/opencode/Dockerfile.node dockerfiles/opencode/node tests/opencode-injection-smoke.sh tests/opencode-node-acceptance.mjs docs/superpowers/specs/2026-12-01-dashboard-registry-opencode-multiarch-design.md
git commit -m "feat(opencode): add s390x/ppc64le headless Node bundle"
```

---

### Task 4: One OpenCode multi-arch index in CI

**Files:**
- Create: `.github/workflows/opencode-multiarch.yml`
- Create: `.github/workflows/opencode-compatibility.yml`
- Modify: `.github/workflows/pr.yml`
- Modify: `.github/workflows/release.yml`

**Interfaces:**
- Consumes: `dockerfiles/opencode/VERSION`, `dockerfiles/opencode/Dockerfile`, `dockerfiles/opencode/Dockerfile.node`, `tests/opencode-injection-smoke.sh`
- Produces: reusable workflow `opencode-multiarch.yml` with inputs `tag`, `expire_days` and secrets `QUAY_USERNAME`, `QUAY_PASSWORD`, `QUAY_TOKEN`

- [ ] **Step 1: Create the reusable workflow**

Create `.github/workflows/opencode-multiarch.yml`:

```yaml
#
# Copyright (c) 2026 Red Hat, Inc.
# This program and the accompanying materials are made
# available under the terms of the Eclipse Public License 2.0
# which is available at https://www.eclipse.org/legal/epl-2.0/
#
# SPDX-License-Identifier: EPL-2.0
#
name: OpenCode Multiarch Build

on:
  workflow_call:
    inputs:
      tag:
        required: true
        type: string
      expire_days:
        required: false
        type: string
        default: '0'
    secrets:
      QUAY_USERNAME:
        required: true
      QUAY_PASSWORD:
        required: true
      QUAY_TOKEN:
        required: false

env:
  IMAGE: quay.io/che-incubator/tools-injector/opencode

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: "Checkout source code"
        uses: actions/checkout@v6
      - name: "Set up QEMU"
        uses: docker/setup-qemu-action@v3
      - name: "Set up Docker Buildx"
        uses: docker/setup-buildx-action@v3
      - name: "Docker quay.io Login"
        uses: docker/login-action@v3
        with:
          registry: quay.io
          username: ${{ secrets.QUAY_USERNAME }}
          password: ${{ secrets.QUAY_PASSWORD }}
      - name: "Read OpenCode version"
        id: version
        run: echo "value=$(tr -d '[:space:]' < dockerfiles/opencode/VERSION)" >> "$GITHUB_OUTPUT"
      - name: "Build native amd64/arm64"
        id: native
        uses: docker/build-push-action@v6
        with:
          context: dockerfiles/opencode
          file: dockerfiles/opencode/Dockerfile
          platforms: linux/amd64,linux/arm64
          provenance: false
          outputs: type=image,name=quay.io/che-incubator/tools-injector/opencode,push-by-digest=true,name-canonical=true,push=true
      - name: "Build Node headless s390x/ppc64le"
        id: node
        uses: docker/build-push-action@v6
        with:
          context: .
          file: dockerfiles/opencode/Dockerfile.node
          platforms: linux/s390x,linux/ppc64le
          provenance: false
          outputs: type=image,name=quay.io/che-incubator/tools-injector/opencode,push-by-digest=true,name-canonical=true,push=true
      - name: "Smoke test every architecture"
        env:
          EXPECTED: ${{ steps.version.outputs.value }}
          NATIVE_DIGEST: ${{ steps.native.outputs.digest }}
          NODE_DIGEST: ${{ steps.node.outputs.digest }}
        run: |
          for arch in amd64 arm64 s390x ppc64le; do
            digest="$NATIVE_DIGEST"
            case "$arch" in s390x|ppc64le) digest="$NODE_DIGEST" ;; esac
            docker run --rm --platform "linux/$arch" --user 10001 \
              --read-only --tmpfs /tmp:rw,exec,mode=1777 \
              -v "$PWD/tests:/validation:ro" \
              -e "OPENCODE_EXPECTED_VERSION=$EXPECTED" \
              --entrypoint sh "$IMAGE@$digest" \
              /validation/opencode-injection-smoke.sh
          done
      - name: "Merge into one index"
        env:
          TAG: ${{ inputs.tag }}
          NATIVE_DIGEST: ${{ steps.native.outputs.digest }}
          NODE_DIGEST: ${{ steps.node.outputs.digest }}
        run: |
          docker buildx imagetools create --dry-run \
            "$IMAGE@$NATIVE_DIGEST" "$IMAGE@$NODE_DIGEST" > index.json
          jq -e '[.manifests[].platform | .os + "/" + .architecture] | sort == ["linux/amd64", "linux/arm64", "linux/ppc64le", "linux/s390x"]' index.json
          docker buildx imagetools create --tag "$IMAGE:$TAG" \
            "$IMAGE@$NATIVE_DIGEST" "$IMAGE@$NODE_DIGEST"
      - name: "Set tag expiration"
        if: inputs.expire_days != '0'
        continue-on-error: true
        env:
          TAG: ${{ inputs.tag }}
        run: |
          EXPIRATION=$(date -u -d "+${{ inputs.expire_days }} days" +%s)
          curl -s -X PUT \
            -H "Authorization: Bearer ${{ secrets.QUAY_TOKEN }}" \
            -H "Content-Type: application/json" \
            -d "{\"expiration\": ${EXPIRATION}}" \
            "https://quay.io/api/v1/repository/che-incubator/tools-injector%2Fopencode/tag/${TAG}"
```

- [ ] **Step 2: Wire it into pr.yml**

In `.github/workflows/pr.yml`, `detect-changes`, add an output:

```yaml
    outputs:
      matrix: ${{ steps.set-matrix.outputs.matrix }}
      has_tools: ${{ steps.set-matrix.outputs.has_tools }}
      has_opencode: ${{ steps.set-matrix.outputs.has_opencode }}
```

Inside the matrix loop, skip OpenCode:

```bash
          for TOOL in $TOOLS; do
            if [ "$TOOL" = "opencode" ]; then
              continue
            fi
            if [ "$REBUILD_ALL" = "true" ] || grep -q "^dockerfiles/${TOOL}/" changed_files.txt; then
```

Before `MATRIX="${MATRIX}]"`, add:

```bash
          HAS_OPENCODE=false
          if [ "$REBUILD_ALL" = "true" ] || grep -q '^dockerfiles/opencode/' changed_files.txt \
            || grep -q '^tests/opencode-' changed_files.txt; then
            HAS_OPENCODE=true
          fi
          echo "has_opencode=${HAS_OPENCODE}" >> "$GITHUB_OUTPUT"
```

Add the job after `build-tools`:

```yaml
  build-opencode:
    needs: detect-changes
    if: needs.detect-changes.outputs.has_opencode == 'true'
    uses: ./.github/workflows/opencode-multiarch.yml
    with:
      tag: pr-${{ github.event.pull_request.number }}
      expire_days: '14'
    secrets: inherit
```

- [ ] **Step 3: Wire it into release.yml**

In `detect-tools`, skip OpenCode in the matrix loop:

```bash
          for TOOL in $TOOLS; do
            if [ "$TOOL" = "opencode" ]; then
              continue
            fi
            if [ "$FIRST" = "true" ]; then
```

Add the job after `build-tools`:

```yaml
  build-opencode:
    uses: ./.github/workflows/opencode-multiarch.yml
    with:
      tag: next
    secrets: inherit
```

- [ ] **Step 4: Create the compatibility workflow**

Create `.github/workflows/opencode-compatibility.yml`:

```yaml
#
# Copyright (c) 2026 Red Hat, Inc.
# This program and the accompanying materials are made
# available under the terms of the Eclipse Public License 2.0
# which is available at https://www.eclipse.org/legal/epl-2.0/
#
# SPDX-License-Identifier: EPL-2.0
#
name: OpenCode injection compatibility

on:
  workflow_dispatch:
  push:
    paths:
      - 'dockerfiles/opencode/**'
      - 'tests/opencode-*'
      - '.github/workflows/opencode-*'
  pull_request:
    paths:
      - 'dockerfiles/opencode/**'
      - 'tests/opencode-*'
      - '.github/workflows/opencode-*'

permissions:
  contents: read

jobs:
  injection:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        arch: [amd64, arm64, s390x, ppc64le]
    steps:
      - name: "Checkout source code"
        uses: actions/checkout@v6
      - name: "Set up QEMU"
        uses: docker/setup-qemu-action@v3
      - name: "Set up Docker Buildx"
        uses: docker/setup-buildx-action@v3
      - name: "Read OpenCode version"
        id: version
        run: echo "value=$(tr -d '[:space:]' < dockerfiles/opencode/VERSION)" >> "$GITHUB_OUTPUT"
      - name: "Select architecture-specific build"
        id: build
        env:
          ARCH: ${{ matrix.arch }}
        run: |
          case "$ARCH" in
            s390x|ppc64le)
              echo 'context=.' >> "$GITHUB_OUTPUT"
              echo 'file=dockerfiles/opencode/Dockerfile.node' >> "$GITHUB_OUTPUT"
              ;;
            *)
              echo 'context=./dockerfiles/opencode' >> "$GITHUB_OUTPUT"
              echo 'file=dockerfiles/opencode/Dockerfile' >> "$GITHUB_OUTPUT"
              ;;
          esac
      - name: "Build without publishing"
        uses: docker/build-push-action@v6
        with:
          context: ${{ steps.build.outputs.context }}
          file: ${{ steps.build.outputs.file }}
          platforms: linux/${{ matrix.arch }}
          load: true
          push: false
          provenance: false
          tags: opencode-compatibility:${{ matrix.arch }}
      - name: "Check injected CLI with a read-only root and arbitrary UID"
        env:
          ARCH: ${{ matrix.arch }}
          OPENCODE_EXPECTED_VERSION: ${{ steps.version.outputs.value }}
        run: |
          docker run --rm --platform "linux/$ARCH" --user 10001 \
            --read-only --tmpfs /tmp:rw,exec,mode=1777 \
            -v "$PWD/tests:/validation:ro" \
            -e "OPENCODE_EXPECTED_VERSION=$OPENCODE_EXPECTED_VERSION" \
            --entrypoint sh "opencode-compatibility:$ARCH" \
            /validation/opencode-injection-smoke.sh
```

- [ ] **Step 5: Verify the YAML parses**

```bash
for f in .github/workflows/pr.yml .github/workflows/release.yml \
         .github/workflows/opencode-multiarch.yml .github/workflows/opencode-compatibility.yml; do
  ruby -ryaml -e 'YAML.load_file(ARGV[0])' "$f" || exit 1
done
```

Expected: no errors (Ruby is the local YAML parser; `actionlint` is not installed).

- [ ] **Step 6: Commit**

```bash
git add .github/workflows/pr.yml .github/workflows/release.yml \
  .github/workflows/opencode-multiarch.yml .github/workflows/opencode-compatibility.yml
git commit -m "build(opencode): publish one multi-arch index for all four architectures"
```

---

### Task 5: Keep version pins in sync for Dockerfile.node

**Files:**
- Modify: `.github/workflows/version-bump.yml` (bump step)
- Modify: `.github/workflows/pr.yml` (`check-registry-versions`)

**Interfaces:**
- Consumes: `matrix.tool.arg_name` (e.g. `OPENCODE_VERSION`), `dockerfiles/<tool>/VERSION`
- Produces: a failing check when `Dockerfile.node` drifts from `VERSION`; bump PRs that rewrite both Dockerfiles

- [ ] **Step 1: Extend check-registry-versions**

In `.github/workflows/pr.yml`, inside the `sources = {...}` block of `check-registry-versions`, add after the dict literal:

```python
              node_dockerfile = pathlib.Path(f"dockerfiles/{tool}/Dockerfile.node")
              if node_dockerfile.exists():
                  node_match = re.search(rf"^ARG {arg_name}=(\S+)$", node_dockerfile.read_text(), re.M)
                  sources["Dockerfile.node ARG"] = node_match.group(1) if node_match else None
```

- [ ] **Step 2: Extend the bump step**

In `.github/workflows/version-bump.yml`, in the "Create bump branch and push" step, after the first `sed` on `Dockerfile`, add:

```bash
          if [ -f "dockerfiles/${TOOL}/Dockerfile.node" ]; then
            sed -i "s/^ARG ${ARG_NAME}=.*/ARG ${ARG_NAME}=${LATEST}/" "dockerfiles/${TOOL}/Dockerfile.node"
          fi
```

and change the `git add` line to:

```bash
          EXTRA=""
          if [ -f "dockerfiles/${TOOL}/Dockerfile.node" ]; then
            EXTRA="dockerfiles/${TOOL}/Dockerfile.node"
          fi
          git add "dockerfiles/${TOOL}/VERSION" "dockerfiles/${TOOL}/Dockerfile" ${EXTRA} "inject-tool/registry.json"
```

- [ ] **Step 3: Verify the check logic against the tree**

```bash
python3 - <<'EOF'
import json, pathlib, re
registry = json.loads(pathlib.Path("inject-tool/registry.json").read_text())
expected = pathlib.Path("dockerfiles/opencode/VERSION").read_text().strip()
for path in ["dockerfiles/opencode/Dockerfile", "dockerfiles/opencode/Dockerfile.node"]:
    match = re.search(r"^ARG OPENCODE_VERSION=(\S+)$", pathlib.Path(path).read_text(), re.M)
    assert match and match.group(1) == expected, (path, match and match.group(1), expected)
print("opencode pins match", expected)
EOF
```

Expected: `opencode pins match v1.19.6`.

- [ ] **Step 4: Commit**

```bash
git add .github/workflows/pr.yml .github/workflows/version-bump.yml
git commit -m "build(opencode): check and bump the Dockerfile.node version pin"
```

---

### Task 6: CLI guard for unsupported architectures

**Files:**
- Modify: `inject-tool/registry.json` (opencode `patch`)

**Interfaces:**
- Consumes: the existing `init` pattern patch shape
- Produces: exit 1 with a readable message on s390x/ppc64le; unchanged copy on amd64/arm64

- [ ] **Step 1: Replace the injector container command**

In `inject-tool/registry.json`, replace the `opencode` injector container block's `command`/`args`:

```json
            "container": {
              "image": "quay.io/che-incubator/tools-injector/opencode:next",
              "command": ["/bin/sh", "-c"],
              "args": [
                "case \"$(uname -m)\" in x86_64|amd64|aarch64|arm64) cp /usr/local/bin/opencode /injected-tools/opencode ;; *) echo \"OpenCode native binary is unavailable on $(uname -m); use the Dashboard 'OpenCode (headless)' entry\" >&2; exit 1 ;; esac"
              ],
              "memoryLimit": "64Mi",
              "mountSources": false,
              "volumeMounts": [{ "name": "injected-tools", "path": "/injected-tools" }]
            }
```

Keep every other field of the `opencode` entry (description, pattern, src, binary, version, editor) unchanged.

- [ ] **Step 2: Verify the guard branch and that the JSON matches the CLI pattern**

```bash
python3 -c "import json; json.load(open('inject-tool/registry.json'))"
args=$(python3 -c "import json; print(json.load(open('inject-tool/registry.json'))['tools']['opencode']['patch'][0]['value']['container']['args'][0])")
tmp=$(mktemp -d)
printf '#!/bin/sh\necho s390x\n' > "$tmp/uname" && chmod +x "$tmp/uname"
PATH="$tmp:$PATH" /bin/sh -c "$args"; echo "exit=$?"
```

Expected: the message `OpenCode native binary is unavailable on s390x; use the Dashboard 'OpenCode (headless)' entry` and `exit=1`.

- [ ] **Step 3: Commit**

```bash
git add inject-tool/registry.json
git commit -m "fix(opencode): fail clearly on architectures without the native binary"
```

---

### Task 7: Documentation and PR body source

**Files:**
- Modify: `README.md`
- Modify: `CONTRIBUTING.md`

**Interfaces:**
- Consumes: Task 2 registry names, Task 3/4 architecture behavior
- Produces: docs that match the shipped behavior

- [ ] **Step 1: Update the README tool table**

Adopt main's full table (including the `codex` row and `python3` as `bundle`) and set these rows:

```markdown
| opencode | init (amd64, arm64), bundle (s390x, ppc64le) | `quay.io/che-incubator/tools-injector/opencode:next` | amd64, arm64, s390x, ppc64le |
| gemini-cli | bundle | `quay.io/che-incubator/tools-injector/gemini-cli:next` | amd64, arm64, s390x, ppc64le |
```

Add below the table:

```markdown
On s390x and ppc64le the `opencode:next` index serves the Node headless bundle
(`run`, `serve`, `models`, `providers`, `--version`, `--help`); the interactive
OpenTUI is unavailable there. The `inject-tool` CLI keeps the native `init`
pattern and fails with an explanatory message on those architectures.
```

- [ ] **Step 2: Fix the dashboard/registry naming**

Replace the `tools-injector-registry` bullet and label text with `ai-tool-registry` (labels `app.kubernetes.io/component=ai-tool-registry`, `app.kubernetes.io/part-of=che.eclipse.org`) and add:

```markdown
The registry lists Claude Code, Gemini CLI, and OpenCode only; other tools are
CLI-only. `ai-tool-registry` replaces the never-shipped `tools-injector-registry`
name.
```

- [ ] **Step 3: Document the dashboard tools and `--hot` limit**

Add a section after "How Tool Injection Works" describing the three dashboard tools with their `arch` values and the OpenCode headless limitations. In the CLI section, state that `--hot` works only for `init` tools and requires a workspace restart for `bundle` tools.

- [ ] **Step 4: Fix CONTRIBUTING**

In `CONTRIBUTING.md`:
- Replace "### 5. Tool list — 4 locations to update" and its table with: the PR/release build matrices are derived from `inject-tool/registry.json` at run time; the MANUAL lists are `Makefile` `TOOLS`, `version-bump.yml` matrix/dispatch choices, and the `inject-tool/README.md` table (enforced by `check-tool-registration`).
- Replace "Tool list matches in all 4 locations (Makefile, pr.yml, release.yml, version-bump.yml)" with "`check-tool-registration` passes (Makefile, version-bump, inject-tool README)".
- In the dashboard section, state that one slug may have several entries with disjoint `arch` lists (OpenCode init + bundle), keep the binary match rule, and mention `make validate-dashboard-registry` now also runs the validator unit tests.

- [ ] **Step 5: Verify and commit**

```bash
grep -c "tools-injector-registry" README.md CONTRIBUTING.md || true
grep -n "ai-tool-registry" README.md | head
grep -n "OpenCode (headless)" README.md
make validate-dashboard-registry
git diff --check
```

Expected: no `tools-injector-registry` left in `README.md`/`CONTRIBUTING.md` (or only an explicit "replaces" mention), the new names appear, validation passes.

```bash
git add README.md CONTRIBUTING.md
git commit -m "docs: document the three-tool dashboard registry and OpenCode variants"
```

---

### Task 8: Final verification, push, and PR body

**Files:**
- Modify (remote): PR #72 body

**Interfaces:**
- Consumes: all previous tasks
- Produces: a pushed branch and an updated PR

- [ ] **Step 1: Run the full local verification**

```bash
make validate-dashboard-registry
python3 -c "import json; json.load(open('inject-tool/registry.json')); json.load(open('dashboard/registry.json'))"
bash -n inject-tool/setup.sh tests/opencode-injection-smoke.sh dockerfiles/opencode/node/opencode.sh
for f in .github/workflows/*.yml; do ruby -ryaml -e 'YAML.load_file(ARGV[0])' "$f" || exit 1; done
git diff --check
git status --short
```

Expected: validator and unit tests pass, both JSON files parse, all shell files parse, all workflows load, no whitespace errors, clean tree.

- [ ] **Step 2: Confirm where PR #72's head lives**

```bash
gh pr view 72 --repo che-incubator/tools-injector \
  --json headRepositoryOwner,headRepository,maintainerCanModify,mergeable
```

If `headRepositoryOwner.login` is `che-incubator`, push to `origin`; otherwise push to `fork`:

```bash
git push origin feat/dashboard-registry   # or: git push fork feat/dashboard-registry
```

- [ ] **Step 3: Update the PR body**

```bash
cat > /tmp/pr72-body.md <<'BODY'
## Summary
- Add a hand-maintained `dashboard/registry.json` for the Che Dashboard `ai-tool-registry` ConfigMap: Claude Code, Gemini CLI, and OpenCode, with `arch` filtering.
- Publish one `opencode:next` multi-arch index: native binary on amd64/arm64, Node headless bundle on s390x/ppc64le, smoke-tested on all four architectures.
- Keep the `inject-tool` CLI registry focused on its existing tools; OpenCode injection fails clearly on architectures without the native binary and points at the dashboard headless entry.

## Testing
- `make validate-dashboard-registry` (validator + unit tests)
- PR CI builds the OpenCode index by digest, smoke-tests every architecture, and merges one tag
- OpenCode compatibility workflow builds each architecture on OpenCode changes

## Notes
- Requires Che Dashboard 7.122.0+ for architecture-aware filtering.
- Replaces the retired `che-ai-tool-images` registry; the Dashboard reads the `ai-tool-registry` name.
BODY
gh pr edit 72 --repo che-incubator/tools-injector --body-file /tmp/pr72-body.md
```

- [ ] **Step 4: Confirm CI**

```bash
gh pr checks 72 --repo che-incubator/tools-injector --watch
```

Expected: existing checks plus `build-opencode` and `OpenCode injection compatibility` pass.

---

## Self-Review Notes

- Spec coverage: merge (T1), registry+validator (T2), Node image+tests (T3), one index + compatibility (T4), version pins (T5), CLI guard (T6), docs/PR body (T7, T8), non-goals untouched.
- QEMU-only s390x/ppc64le verification is a known gap; the compatibility and multiarch workflows cover it.
- `dockerfiles/opencode/node/` (not `dockerfiles/opencode-node/`) keeps `check-tool-registration`'s "dockerfiles dirs == registry tools" rule true.
