# OpenCode v2 injector

UBI10-based init container containing the OpenCode v2 CLI for amd64 and arm64.
This is a temporary entry: the canonical
[`opencode`](../opencode/README.md) injector now tracks v2, and this image is
retired in [issue #266](https://github.com/che-incubator/tools-injector/issues/266).
Prefer the canonical image; this entry remains only for pinned rollback.

## Usage

If the workspace already has OpenCode configuration or session data,
[back it up before switching](#back-up-before-switching), including before
the first v2 launch or a hot injection.

```bash
inject-tool opencode-v2
# After the workspace restarts:
opencode --version
opencode
```

The image and registry entry are named `opencode-v2`, while the executable keeps
its upstream name at `/usr/local/bin/opencode`. Injection makes v2 available as
the standard `opencode` command, so existing terminal commands and integrations
do not need an executable-name change. For a Dev Spaces AI tool registry, use
`binary: opencode`, `pattern: init`, and the `opencode-v2` injector image.

Select one OpenCode stream per workspace. All injectors write
`/injected-tools/opencode`, so configuring two would make the active version
depend on which injector runs last. To switch an existing v1 injection to v2,
remove the configured v1 entry first. Which entry that is depends on how v1 was
injected:

```bash
# v1 was injected through the explicit opencode-v1 entry:
inject-tool remove opencode-v1
# or, if the canonical opencode entry is pinned to a v1 tag:
inject-tool remove opencode

# After the workspace restarts:
inject-tool opencode            # canonical v2 image
# After the workspace restarts:
opencode --version
```

For a declarative devfile, update the `opencode-injector` image reference to
`opencode:next` (or a v2 digest) instead of re-injecting.

For dashboard-managed injection, deselect the v1 tool when selecting v2.
All registry entries probe the same executable; use the Status column in
`inject-tool list` to identify the configured stream. Hot injection also
replaces this shared executable and does not change the configured stream;
use the regular injection flow for a persistent switch.

## Usage in a DevWorkspace

```yaml
components:
  - name: injected-tools
    volume:
      size: 512Mi
  - name: opencode-v2-injector
    container:
      image: quay.io/che-incubator/tools-injector/opencode-v2:next
      command: ["/bin/cp"]
      args: ["/usr/local/bin/opencode", "/injected-tools/opencode"]
      memoryLimit: 64Mi
      mountSources: false
      volumeMounts:
        - name: injected-tools
          path: /injected-tools

commands:
  - id: install-opencode-v2
    apply:
      component: opencode-v2-injector

events:
  preStart:
    - install-opencode-v2
```

Mount `injected-tools` in the editor or development container too, and add
`/injected-tools` to its PATH. The `inject-tool` CLI handles the mount and PATH
setup automatically.

## Releases and updates

- Current pin: see [`VERSION`](VERSION).
- The canonical `opencode:next` now follows v2; `opencode-v2:next` remains for
  this temporary entry until retirement (#266).
- The existing build workflows publish `pr-NUMBER` and `next` tags under the
  separate `quay.io/che-incubator/tools-injector/opencode-v2` image name. Use a
  published tag or digest when pinning; the canonical `opencode` image is the
  forward path.
- Update discovery filters non-draft, non-prerelease GitHub releases by major
  version and selects the highest numeric version. It does not rely on GitHub's
  `Latest` designation, which can point at any maintained major (upstream moved it to v2 in December 2026).
- Older candidates do not trigger a bump if an upstream release disappears.

## Back up before switching

Stop OpenCode clients and servers before copying configuration and session
data. From the project root, run this in the workspace before switching to v2.
The example uses the persistent projects volume, since a workspace's home
directory may be ephemeral. If your workspace uses a different persistent
mount, change `backup_parent` accordingly.

```bash
(
  set -eu
  umask 077
  backup_parent="${PROJECTS_ROOT:-/projects}/.opencode-backups"
  mkdir -p "$backup_parent"
  backup_dir=$(mktemp -d "$backup_parent/v1.XXXXXX")
  config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"
  data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/opencode"
  state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/opencode"

  # Copy directory contents, including when the source directory is a symlink.
  [ ! -d "$config_dir" ] || cp -a "$config_dir/." "$backup_dir/config"
  [ ! -d "$data_dir" ] || cp -a "$data_dir/." "$backup_dir/data"
  [ ! -d "$state_dir" ] || cp -a "$state_dir/." "$backup_dir/state"
  for item in opencode.json opencode.jsonc .opencode; do
    if [ -e "$item" ]; then
      mkdir -p "$backup_dir/project"
      if [ -d "$item" ]; then
        cp -a "$item/." "$backup_dir/project/$item"
      else
        cp -L "$item" "$backup_dir/project/$item"
      fi
    fi
  done
  if [ -n "${OPENCODE_CONFIG:-}" ] && [ -f "$OPENCODE_CONFIG" ]; then
    cp -L "$OPENCODE_CONFIG" "$backup_dir/custom-config"
  fi
  if [ -n "${OPENCODE_CONFIG_DIR:-}" ] && [ -d "$OPENCODE_CONFIG_DIR" ]; then
    cp -a "$OPENCODE_CONFIG_DIR/." "$backup_dir/custom-config-dir"
  fi
  printf 'OpenCode v1 backup: %s\n' "$backup_dir"
)
```

Record the printed backup path and any XDG or custom configuration paths used;
shell variables do not survive the injection restart. Back up other projects'
OpenCode configuration separately if you will use v2 there too. Keep the backup
private: the data directory can contain provider credentials. If the backup
location is inside a git working tree, add `.opencode-backups/` to `.gitignore`
so the backup and its credentials are not committed.

To return to v1 after v2 has changed configuration or state, stop all OpenCode
processes, preserve the current v2 files separately, and restore the saved
directories and project/custom configuration to their original locations.
Replace the v2 contents rather than merging the backup into them, including
clearing v2-created configuration that was absent from the backup. For mounted
directories, restore their contents without removing the mount point. Then
remove the v2 injector and select v1 before launching OpenCode again.

## Migration and eventual removal

The streams share the command name, configuration, credentials, and session
data. Review the [upstream v1 migration guide](https://opencode.ai/docs/migrate-v1/),
including plugin and server API changes, before using v2 with existing state.
V2 supports existing v1 configuration; conversion to native v2 format is optional.
Do not point v1 at configuration converted to the native v2 format.

The transition is tracked in
[issue #263](https://github.com/che-incubator/tools-injector/issues/263).
The canonical [`opencode`](../opencode/README.md) entry now tracks v2, so use it
instead of this temporary image. This directory, its registry entry, Makefile
target, and workflow registration are retired in
[issue #266](https://github.com/che-incubator/tools-injector/issues/266).
Published `opencode-v2` tags remain available for pinned consumers and rollback;
only the build and registration surface is retired.

Migration and backup steps live in the
[canonical injector README](../opencode/README.md#back-up-before-switching).

## Notes

- The injected binary is glibc-linked: the workspace image must be glibc based
  (UBI/RHEL), not Alpine/musl. An Alpine workspace accepts the injection and then
  fails with a dynamic-linker error.

## Local build

```bash
make docker-build-local-opencode-v2
make docker-build-opencode-v2
```
