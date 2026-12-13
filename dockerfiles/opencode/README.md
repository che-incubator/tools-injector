# OpenCode injector (canonical)

UBI10-based init container image containing the [OpenCode](https://github.com/anomalyco/opencode) CLI binary.
This canonical entry tracks stable **v2** releases and provides the standard
`opencode` command.

- **v1:** use the explicit [`opencode-v1` injector](../opencode-v1/README.md) or
  pin a published v1 tag of the canonical image.
- **Retired v2 entry:** the temporary `opencode-v2` injector is no longer built
  or registered; its published images remain available for pinned rollback.

All OpenCode injectors provide the same `opencode` command and write
`/injected-tools/opencode`, so select one stream per workspace. Follow the
[backup and migration guidance](#back-up-before-switching) before switching.

## Usage in a DevWorkspace

```yaml
components:
  - name: injected-tools
    volume:
      size: 512Mi
  - name: opencode-injector
    container:
      image: quay.io/che-incubator/tools-injector/opencode:next
      command: ["/bin/cp"]
      args: ["/usr/local/bin/opencode", "/injected-tools/opencode"]
      memoryLimit: 128Mi
      mountSources: false
      volumeMounts:
        - name: injected-tools
          path: /injected-tools

commands:
  - id: install-opencode
    apply:
      component: opencode-injector

events:
  preStart:
    - install-opencode
```

The editor container must mount the `injected-tools` volume to access the binary.

## Pinning and migration

`opencode:next` follows v2 since December 2026 (the transition is tracked in
[issue #263](https://github.com/che-incubator/tools-injector/issues/263)).
Unpinned consumers move to v2 once the node pulls the updated `:next` tag. With
the default `imagePullPolicy: IfNotPresent`, a node that cached the pre-cutover
`next` image keeps installing v1 until it pulls the new image; pin a v2 digest
(or set `Always`) for a predictable cutover.

- **Stay on v1:** inject `opencode-v1`
  (`quay.io/che-incubator/tools-injector/opencode-v1:next`) or pin a published
  v1 tag of the canonical image, such as `opencode:bump-v1.19.6`. The canonical
  stream no longer publishes new v1 tags.
- **Migrating from the retired `opencode-v2` image:** remove the old injector,
  then inject the canonical one:

  ```bash
  inject-tool remove opencode-v2   # accepted after retirement for cleanup
  inject-tool opencode
  ```

  The executable name (`opencode`) and the `/injected-tools/opencode` path are
  unchanged. Published `opencode-v2` tags remain available for pinned rollback.
- **Switching between v1 and v2:** remove the configured injector first, then
  inject the other stream. All entries write the same executable, so configuring
  two makes the active version depend on which injector ran last. For
  dashboard-managed injection, deselect the old tool when selecting the new one.
  Hot injection replaces the shared executable without changing the configured
  stream; use the regular injection flow for a persistent switch.

Review the [upstream v1 migration guide](https://opencode.ai/docs/migrate-v1/),
including plugin and server API changes, before using v2 with existing state.
V2 supports existing v1 configuration; conversion to native v2 format is optional.
Do not point v1 at configuration converted to the native v2 format.

## Back up before switching

Stop OpenCode clients and servers before copying configuration and session
data. From the project root, run this in the workspace before switching streams.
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

## Releases and updates

- Current pin: see [`VERSION`](VERSION).
- `opencode:next` follows v2. The version-bump workflow publishes
  `bump-v2.X.Y` tags for pinning; `opencode:bump-v2.4.5` is already published.
- `opencode-v1:next` follows v1 at `v1.19.6`. The canonical image keeps its
  published v1 tags (for example `opencode:bump-v1.19.6`) for pinned rollback.
- The temporary `opencode-v2` entry is retired; its published tags remain
  available for pinned rollback.
- Update discovery filters non-draft, non-prerelease GitHub releases by major
  version and selects the highest numeric version. It does not rely on GitHub's
  `Latest` designation, which can point at any maintained major (upstream moved
  it to v2 in December 2026).
- Older candidates do not trigger a bump if an upstream release disappears.

## Notes

- The injected binary is glibc-linked: the workspace image must be glibc based
  (UBI/RHEL), not Alpine/musl. An Alpine workspace accepts the injection and then
  fails with a dynamic-linker error.

## Local build

```bash
make docker-build-local-opencode
make docker-build-opencode
```
