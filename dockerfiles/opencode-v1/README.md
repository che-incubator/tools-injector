# OpenCode v1 injector

UBI10-based init container image containing the [OpenCode](https://github.com/anomalyco/opencode) v1 CLI binary.
This is the explicit home for the v1 stream, tracking stable v1 releases
independently of the canonical [`opencode`](../opencode/README.md) entry, which
tracks v2 since December 2026. Use this entry (or a pinned v1 tag of the
canonical image) to stay on v1.

All OpenCode injectors provide the standard `opencode` command and write
`/injected-tools/opencode`, so select one stream per workspace. Follow the
[backup and migration instructions](../opencode/README.md#back-up-before-switching)
before switching streams.

## Usage in a DevWorkspace

```yaml
components:
  - name: injected-tools
    volume:
      size: 512Mi
  - name: opencode-v1-injector
    container:
      image: quay.io/che-incubator/tools-injector/opencode-v1:next
      command: ["/bin/cp"]
      args: ["/usr/local/bin/opencode", "/injected-tools/opencode"]
      memoryLimit: 128Mi
      mountSources: false
      volumeMounts:
        - name: injected-tools
          path: /injected-tools

commands:
  - id: install-opencode-v1
    apply:
      component: opencode-v1-injector

events:
  preStart:
    - install-opencode-v1
```

The editor container must mount the `injected-tools` volume to access the binary.
