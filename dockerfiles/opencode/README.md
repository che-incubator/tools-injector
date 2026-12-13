# OpenCode v1 injector

UBI10-based init container image containing the [OpenCode](https://github.com/anomalyco/opencode) v1 CLI binary.
This entry tracks stable v1 releases. The explicit
[`opencode-v1` injector](../opencode-v1/README.md) is the dedicated home for the
v1 stream; for v2, use the separate
[`opencode-v2` injector](../opencode-v2/README.md). All provide the `opencode`
command, so select one stream per workspace and follow the
[backup and migration instructions](../opencode-v2/README.md#back-up-before-switching)
before switching.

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
