# cAdvisor from the official GitHub release binary (statically linked), checked against
# the SHA-256 below. The upstream image lives on gcr.io, which the mirrors do not serve.
# To upgrade: change VERSION and SHA256 (sha256sum of cadvisor-<version>-linux-amd64).
FROM docker.abrha.net/library/alpine:3.20

ARG VERSION=v0.52.1
ARG SHA256=37b04a2c2e939966ff8ea17628afda5f3a24ca647be36b3ba3748ed016a15ecc

RUN apk add --no-cache ca-certificates \
    && wget -q -O /usr/bin/cadvisor "https://github.com/google/cadvisor/releases/download/${VERSION}/cadvisor-${VERSION}-linux-amd64" \
    && echo "${SHA256}  /usr/bin/cadvisor" | sha256sum -c - \
    && chmod +x /usr/bin/cadvisor

EXPOSE 8080
ENTRYPOINT ["/usr/bin/cadvisor", "-logtostderr"]
