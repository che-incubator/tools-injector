# OpenCode v2 injector

UBI10-based init container containing the OpenCode v2 CLI for amd64 and arm64.
This is a temporary, explicit v2 option alongside the maintained `opencode` v1
entry, tracked in [issue #244](https://github.com/che-incubator/tools-injector/issues/244).

## Usage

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

Select one OpenCode stream per workspace. Both injectors write
`/injected-tools/opencode`, so configuring both would make the active version
depend on which injector runs last. To switch an existing v1 injection to v2:

```bash
inject-tool remove opencode
# After the workspace restarts:
inject-tool opencode-v2
# After the workspace restarts:
opencode --version
```

For dashboard-managed injection, deselect the v1 tool when selecting v2.
Both registry entries probe the same executable; use the Status column in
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
- `opencode:next` stays on v1; `opencode-v2:next` follows v2.
- The existing build workflows publish `pr-NUMBER`, `bump-v2.X.Y`, and `next`
  tags under the separate `quay.io/che-incubator/tools-injector/opencode-v2`
  image name. Use a published version-specific bump tag or digest when pinning.
- Update discovery filters non-draft, non-prerelease GitHub releases by major
  version and selects the highest numeric version. It does not rely on GitHub's
  `Latest` designation, which upstream currently reserves for v1.
- Older candidates do not trigger a bump if an upstream release disappears.

Maintainers must create the `che-incubator/tools-injector/opencode-v2` Quay
repository and make it public before publishing images for workspace use.

## Migration and eventual removal

The streams share the command name, configuration, credentials, and session
data. Review the [upstream v1 migration guide](https://opencode.ai/docs/migrate-v1/),
including plugin and server API changes, before using v2 with existing state.
Do not point v1 at configuration converted to the native v2 format.

When maintainers decide to move the canonical `opencode` entry to v2, update its
version discovery and pins, document the change, and migrate consumers back to
that image; the command remains `opencode`. Retire this temporary directory,
registry entry, and build/update registrations together after consumers have
migrated; changing upstream's default should not silently remove this image
or switch v1 users.

## Local build

```bash
make docker-build-local-opencode-v2
make docker-build-opencode-v2
```
