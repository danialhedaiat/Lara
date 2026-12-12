# cAdvisor from the official GitHub release binary (statically linked), checked against
# the SHA-256 below. The upstream image lives on gcr.io, which the mirrors do not serve.
# v0.53+ is needed with Docker 29 (containerd image store); older versions see no containers.
# To upgrade: change VERSION and SHA256 (GitHub shows the asset digest on the release page,
# or: curl -s https://api.github.com/repos/google/cadvisor/releases/tags/<version>).
FROM docker.abrha.net/library/alpine:3.20

ARG VERSION=v0.61.1
ARG SHA256=6d7cbf3324c48bc122cd246845cb0ae682fa32145e80c8bc37f3a6f6047e97a3

RUN apk add --no-cache ca-certificates \
    && wget -q -O /usr/bin/cadvisor "https://github.com/google/cadvisor/releases/download/${VERSION}/cadvisor-${VERSION}-linux-amd64" \
    && echo "${SHA256}  /usr/bin/cadvisor" | sha256sum -c - \
    && chmod +x /usr/bin/cadvisor

EXPOSE 8080
ENTRYPOINT ["/usr/bin/cadvisor", "-logtostderr"]
