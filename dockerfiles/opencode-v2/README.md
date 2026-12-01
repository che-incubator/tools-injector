# OpenCode v2 injector

UBI10-based init container containing the OpenCode v2 CLI for amd64 and arm64.
This is a temporary, explicit v2 option alongside the maintained `opencode` v1
entry, tracked in [issue #244](https://github.com/che-incubator/tools-injector/issues/244).

## Usage

```bash
inject-tool opencode-v2
# After the workspace restarts:
opencode-v2 --version
opencode-v2
```

The upstream `opencode` executable is installed as `/usr/local/bin/opencode-v2`.
The distinct name prevents the shared volume and PATH symlink from overwriting
the v1 binary. It also keeps `inject-tool list` version probes and hot removal
independent for each entry. For a Dev Spaces AI tool registry, use
`binary: opencode-v2`, `pattern: init`, and the `opencode-v2` injector image.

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
      args: ["/usr/local/bin/opencode-v2", "/injected-tools/opencode-v2"]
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

- Initial pin: [OpenCode v2.4.3 release notes](https://github.com/anomalyco/opencode/releases/tag/v2.4.3).
- `opencode:next` stays on v1; `opencode-v2:next` follows v2.
- The existing build workflows publish `pr-NUMBER`, `bump-v2.X.Y`, and `next`
  tags under the separate `quay.io/che-incubator/tools-injector/opencode-v2`
  image name. Use a published version-specific bump tag or digest when pinning.
- Update discovery filters non-draft, non-prerelease GitHub releases by major
  version and selects the highest numeric version. It does not rely on GitHub's
  `Latest` designation, which upstream currently reserves for v1.

Maintainers must create the `che-incubator/tools-injector/opencode-v2` Quay
repository and make it public before publishing images for workspace use.

## Migration and eventual removal

The separate executable name does not isolate configuration, credentials, or
session data. Review the [upstream v1 migration guide](https://opencode.ai/docs/migrate-v1/),
including plugin and server API changes, before using v2 with existing state.
Do not point v1 at configuration converted to the native v2 format.

When maintainers decide to move the canonical `opencode` entry to v2, update its
version discovery and pins, document the change, and migrate consumers back to
that image and command. Retire this temporary directory, registry entry, and
build/update registrations together after consumers have migrated; changing
upstream's default should not silently remove this image or switch v1 users.

## Local build

```bash
make docker-build-local-opencode-v2
make docker-build-opencode-v2
```
