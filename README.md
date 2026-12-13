# tools-injector

Container images and `inject-tool` CLI for injecting AI CLI tools into Eclipse Che DevWorkspaces via init containers.

## Tool Images

| Tool | Pattern | Image | Architectures |
|------|---------|-------|---------------|
| opencode | init | `quay.io/che-incubator/tools-injector/opencode:next` | amd64, arm64 |
| opencode-v1 | init | `quay.io/che-incubator/tools-injector/opencode-v1:next` | amd64, arm64 |
| opencode-v2 | init | `quay.io/che-incubator/tools-injector/opencode-v2:next` | amd64, arm64 |
| goose | init | `quay.io/che-incubator/tools-injector/goose:next` | amd64, arm64 |
| codex | init | `quay.io/che-incubator/tools-injector/codex:next` | amd64, arm64 |
| claude-code | init | `quay.io/che-incubator/tools-injector/claude-code:next` | amd64, arm64 |
| gemini-cli | bundle | `quay.io/che-incubator/tools-injector/gemini-cli:next` | amd64, arm64 |
| kilocode | bundle | `quay.io/che-incubator/tools-injector/kilocode:next` | amd64, arm64 |
| tmux | init | `quay.io/che-incubator/tools-injector/tmux:next` | amd64, arm64 |
| python3 | bundle | `quay.io/che-incubator/tools-injector/python3:next` | amd64, arm64 |

**Init pattern**: Single binary copied to a shared volume via preStart init container.
**Bundle pattern**: Tool + runtime bundled at `/opt/<tool>/`, copied via init container.

`opencode` now tracks OpenCode v2. The explicit `opencode-v1` entry is the
dedicated home for the v1 stream, and the temporary `opencode-v2` entry remains
for pinned rollback until it is retired (#266). All streams install the standard
`opencode` command; select one stream per workspace.
See the [OpenCode injector](dockerfiles/opencode/README.md) and
[OpenCode v1 injector](dockerfiles/opencode-v1/README.md) for usage, pinning,
and migration.

## Prerequisites

Container images used as DevWorkspace editor or main components must meet these requirements for inject-tool to work correctly. Any Linux base image works (UBI, Alpine, Debian, etc.):

- **Writable HOME directory** — `HOME` env var must point to a writable path (e.g., `/home/user`). Tools like Claude Code write config/cache files on startup and will hang or crash if HOME is read-only.
- **OpenShift arbitrary UID support** — the home directory must be writable by group `0` (`chgrp -R 0 /home/user && chmod -R g=u /home/user`), since OpenShift assigns random UIDs that are always in group 0.
- **passwd entry** — a `/etc/passwd` entry for the container user with a proper home and shell (e.g., `user:x:1001:0:user:/home/user:/bin/bash`).

> **Note:** Most injected tools are statically linked and work on any Linux distro, including Alpine (musl libc). If a tool fails with a dynamic linker error on Alpine, it may need to be rebuilt as a static binary.

## Setup

Deploy `inject-tool` and the tool registry to a Che namespace (requires `kubectl` or `oc` with cluster access):

```bash
inject-tool/setup.sh <namespace>
```

This creates two ConfigMaps in the namespace:
- **`inject-tool`** — automounted into every workspace at `/usr/local/bin/` via DWO labels
- **`tools-injector-registry`** — exposes the tool registry to Che Dashboard (labeled `app.kubernetes.io/part-of=tools-injector`)

After setup, `inject-tool` is available in every new or restarted workspace in that namespace.

## inject-tool CLI

A Python3 CLI (deployed via ConfigMap) that automates tool injection into running DevWorkspaces:

```bash
inject-tool list              # List available tools
inject-tool <tool>            # Inject a tool
inject-tool remove <tool>     # Remove an injected tool
inject-tool <tool> --hot      # Hot-inject into running workspace
```

Features:
- Auto PATH setup via `$HOME/.bashrc`
- Auto env vars per tool (TOOL_ENV registry)
- Auto config pre-seeding (TOOL_SETUP registry)
- Auto memory bump +512Mi for bundle tools (overridable per tool via `editor.memoryBump`; python3 sets 0Mi)

See [inject-tool/README.md](inject-tool/README.md) for details.

## Building

```bash
# Build a single tool for current platform
make docker-build-local-opencode

# Build multi-arch (amd64+arm64), no push
make docker-build-opencode

# Build and push multi-arch (requires docker buildx + registry login)
make docker-opencode

# Build all tools
make docker-build-all
```

## Vertex AI Authentication

See [docs/guides/vertex-ai-setup.md](docs/guides/vertex-ai-setup.md) for setting up Google Cloud ADC authentication in DevWorkspaces.

## License

[EPL-2.0](LICENSE)
