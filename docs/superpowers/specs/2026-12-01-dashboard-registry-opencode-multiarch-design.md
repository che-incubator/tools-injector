# Dashboard Registry and OpenCode Multi-Architecture Design

## Summary

Finish PR #72 so `tools-injector` is a strict replacement of the retired
`che-ai-tool-images` repository: a dashboard-compatible `ai-tool-registry`
ConfigMap, and one `opencode:next` multi-arch index that also runs on
s390x and ppc64le.

## Approved Decisions

- Strict replacement of `che-ai-tool-images`.
- Dashboard registry exposes only Claude Code, Gemini CLI, and OpenCode;
  Goose and Kilocode stay in the CLI registry but leave the dashboard.
- OpenCode publishes one `opencode:next` index:
  amd64/arm64 use the native binary (`init`), s390x/ppc64le use the Node
  headless bundle (`bundle`), both from the same tag.
- CLI keeps the native `init` pattern everywhere; s390x/ppc64le get an
  explicit failure that points at the dashboard headless variant. No
  architecture-aware CLI schema and no `--hot` expansion.
- IBM Bob CLI is out of scope; separate PR.

## Merge With Main

The branch is 98 commits behind `origin/main`. Merge `origin/main` once
into `feat/dashboard-registry`; do not replay the 11 PR commits.

Conflicts and their resolution:

- `.github/workflows/pr.yml`, `version-bump.yml`: keep main's
  registry-driven matrix and `check-registry-versions` job, add the
  dashboard validation job and the OpenCode multiarch handling below.
- `README.md`: keep main's structure, apply the documentation changes
  described here.
- `dockerfiles/gemini-cli/Dockerfile`: take main's `sh` wrapper version
  (main's #197 superseded the PR's symlink copy) and main's four-arch
  platform list.
- `Makefile`: keep the auto-merged `validate-dashboard-registry` target.

## Dashboard Registry

`dashboard/registry.json` keeps three providers (`anthropic/claude`,
`google/gemini`, `opencodeai/opencode`) and four tools, each with an
`arch` array:

| Tool | Pattern | Arch | Env var |
|---|---|---|---|
| Claude Code | `init` | amd64, arm64 | `ANTHROPIC_API_KEY` |
| Gemini CLI | `bundle` | amd64, arm64, s390x, ppc64le | `GEMINI_API_KEY` |
| OpenCode | `init` | amd64, arm64 | `GOOGLE_GENERATIVE_AI_API_KEY` |
| OpenCode (headless) | `bundle` | s390x, ppc64le | `GOOGLE_GENERATIVE_AI_API_KEY` |

`defaultAiProviders` stays `["anthropic/claude"]`. Both OpenCode entries
point at `quay.io/che-incubator/tools-injector/opencode:next`.

Gemini's `setupCommand` becomes idempotent and writes `$HOME/.gemini`,
matching the retired registry so re-running it never truncates state:

```sh
mkdir -p "$HOME/.gemini"; [ -f "$HOME/.gemini/projects.json" ] || echo '{"projects":{}}' > "$HOME/.gemini/projects.json"
```

OpenCode headless advertises only `run`, `serve`, `models`, `providers`,
`--version`, and `--help`. Interactive OpenTUI is not available.

### Validator

`scripts/validate-dashboard-registry.py` currently requires each
dashboard `pattern` to equal the CLI registry `pattern`, which rejects
OpenCode's two patterns. Relax it to: one CLI slug may appear in several
dashboard entries; every entry must still resolve to a CLI tool with a
matching binary and a valid provider; at least one entry per slug must
match the CLI pattern; and the arch arrays of one slug must be disjoint.

## OpenCode Image

Port from current `che-ai-tool-images` main, adapted to this repo:

- `dockerfiles/opencode/Dockerfile.node`
- `dockerfiles/opencode/node/{build.ts,node-cli.ts,opencode.sh,package.json,package-lock.json}`
- `tests/opencode-injection-smoke.sh`, `tests/opencode-node-acceptance.mjs`

Set `OPENCODE_VERSION` to the current tools-injector pin (`v1.19.6`) in
both Dockerfiles and `dockerfiles/opencode/VERSION`. The smoke test's
init branch currently expects `opencode-bin`; relax it to accept the
single `/usr/local/bin/opencode` binary this repo ships.

## CI

OpenCode gets digest builds and a tag merge in `pr.yml` and
`release.yml`; every other tool keeps the existing single build step.

- Native build (amd64, arm64) by digest.
- Node headless build (s390x, ppc64le) by digest.
- Smoke test each digest with read-only root and arbitrary UID; run the
  Node acceptance test on s390x/ppc64le.
- `docker buildx imagetools create` both digests into one tag, with a
  dry-run assertion that the manifest contains exactly the four
  platforms.
- `check-registry-versions` and `version-bump.yml` also cover the
  `ARG OPENCODE_VERSION` in `Dockerfile.node`.

Add `.github/workflows/opencode-compatibility.yml` adapted from
`che-ai-tool-images` (per-arch build, injection smoke, read-only root),
pointed at this repo's paths and version source.

## CLI Guard

In `inject-tool/registry.json`, OpenCode's injector container command
becomes a shell check on `uname -m`: `x86_64`/`aarch64` copy the binary
as before; anything else exits non-zero with a message pointing at the
dashboard headless variant. `--hot` stays init-only and unchanged.

## Documentation

- `README.md`: three dashboard tools, `arch` field, OpenCode variants and
  headless limitations, `--hot` limitation, setup creates two ConfigMaps
  (`inject-tool`, `ai-tool-registry`).
- `CONTRIBUTING.md`: drop the stale "4 hardcoded tool lists" claim —
  PR/release matrices now come from `inject-tool/registry.json`; the
  Makefile and version-bump matrix are still manual.
- `inject-tool/setup.sh`: remove the dead `setup-dev.sh` reference.
- Note that `ai-tool-registry` replaces the `tools-injector-registry`
  ConfigMap created by earlier `setup.sh` versions.
- Update the PR body to match (hand-maintained registry, no generator,
  two ConfigMaps, one OpenCode index).

## Testing

- `make validate-dashboard-registry` and JSON parse of both registries.
- `actionlint` on changed workflows when available.
- Local native OpenCode build + smoke test on the host arch; s390x and
  ppc64le stay with CI/QEMU.
- `inject-tool` guard exercised by running the container command with a
  stubbed `uname` where feasible; otherwise the shell branch is inspected.

## Non-Goals

- IBM Bob CLI, Goose/Kilocode dashboard entries, `--hot` for bundle
  tools, architecture-aware CLI schema, changes in `che-dashboard`.

## Risks

- Dashboard arch filtering requires Dashboard 7.122.0 or newer.
- QEMU cross-builds of the Node bundle are slow and occasionally flaky;
  the compatibility workflow must not block unrelated PRs.
- The OpenCode upstream workspace layout may change; the Node build
  pins an exact tag (`v1.19.6`) for that reason.
