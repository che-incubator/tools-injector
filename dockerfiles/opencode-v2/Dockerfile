ARG OPENCODE_V2_VERSION=v2.4.3

# Stage 1: Download and extract OpenCode v2.
# Use Alpine because UBI10's x86-64-v3 requirement prevents QEMU cross-builds
# of the amd64 builder stage on ARM hosts.
FROM alpine:3.21 AS builder

ARG OPENCODE_V2_VERSION
ARG TARGETARCH

RUN apk add --no-cache curl tar gzip

# Keep grep as a separate step: no matching checksum entry returns a nonzero
# status, so the && chain fails the build before sha256sum runs. The pattern
# starts at the checksum delimiter and ends at the filename, so neither a
# prefixed nor a suffixed sibling asset (opencode-linux-${ARCH}.tar.gz.sig,
# debug-opencode-linux-${ARCH}.tar.gz) can add a second line that sha256sum -c
# would fail on.
RUN set -e && \
    case "${TARGETARCH}" in \
      amd64) ARCH="x64" ;; \
      arm64) ARCH="arm64" ;; \
      *) echo "Unsupported architecture: ${TARGETARCH}" && exit 1 ;; \
    esac && \
    cd /tmp && \
    curl -fsSL --retry 3 --retry-delay 5 -O \
      "https://github.com/anomalyco/opencode/releases/download/${OPENCODE_V2_VERSION}/opencode-linux-${ARCH}.tar.gz" && \
    curl -fsSL --retry 3 --retry-delay 5 -O \
      "https://github.com/anomalyco/opencode/releases/download/${OPENCODE_V2_VERSION}/SHA256SUMS" && \
    grep -E " opencode-linux-${ARCH}\.tar\.gz$" SHA256SUMS > opencode.sha256 && \
    sha256sum -c opencode.sha256 && \
    tar -xzf "opencode-linux-${ARCH}.tar.gz" -C /tmp && \
    mv /tmp/opencode /usr/local/bin/opencode && \
    chmod +x /usr/local/bin/opencode

# Stage 2: Minimal runtime image. Preserve the upstream command name.
FROM registry.access.redhat.com/ubi10/ubi-minimal:10.0

COPY --from=builder /usr/local/bin/opencode /usr/local/bin/opencode

ARG OPENCODE_V2_VERSION
ENV TOOL_NAME=opencode-v2 TOOL_VERSION=${OPENCODE_V2_VERSION}

LABEL org.opencontainers.image.description="OpenCode v2 CLI tool for DevWorkspace injection" \
      org.opencontainers.image.source="https://github.com/che-incubator/tools-injector"
