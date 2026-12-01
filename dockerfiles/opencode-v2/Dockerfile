ARG OPENCODE_V2_VERSION=v2.4.3

# Stage 1: Download and extract OpenCode v2.
# Use Alpine because UBI10's x86-64-v3 requirement prevents QEMU cross-builds
# of the amd64 builder stage on ARM hosts.
FROM alpine:3.21 AS builder

ARG OPENCODE_V2_VERSION
ARG TARGETARCH

RUN apk add --no-cache curl tar gzip

RUN set -e && \
    case "${TARGETARCH}" in \
      amd64) ARCH="x64" ;; \
      arm64) ARCH="arm64" ;; \
      *) echo "Unsupported architecture: ${TARGETARCH}" && exit 1 ;; \
    esac && \
    curl -fsSL -o /tmp/opencode.tar.gz \
      "https://github.com/anomalyco/opencode/releases/download/${OPENCODE_V2_VERSION}/opencode-linux-${ARCH}.tar.gz" && \
    tar -xzf /tmp/opencode.tar.gz -C /tmp && \
    mv /tmp/opencode /usr/local/bin/opencode-v2 && \
    chmod +x /usr/local/bin/opencode-v2

# Stage 2: Minimal runtime image. Keep the v2 binary distinct from v1.
FROM registry.access.redhat.com/ubi10/ubi-minimal:10.0

COPY --from=builder /usr/local/bin/opencode-v2 /usr/local/bin/opencode-v2

ARG OPENCODE_V2_VERSION
ENV TOOL_NAME=opencode-v2 TOOL_VERSION=${OPENCODE_V2_VERSION}

LABEL org.opencontainers.image.description="OpenCode v2 CLI tool for DevWorkspace injection" \
      org.opencontainers.image.source="https://github.com/che-incubator/tools-injector"
