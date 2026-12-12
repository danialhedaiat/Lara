# redis_exporter from the official GitHub release, checked against the release's
# sha256sums.txt. Neither Docker Hub mirror serves oliver006/redis_exporter.
FROM docker.abrha.net/library/alpine:3.20

ARG VERSION=v1.74.0

RUN set -eu; \
    name="redis_exporter-${VERSION}.linux-amd64"; \
    base="https://github.com/oliver006/redis_exporter/releases/download/${VERSION}"; \
    cd /tmp; \
    wget -q "${base}/${name}.tar.gz" "${base}/sha256sums.txt"; \
    grep " ${name}.tar.gz\$" sha256sums.txt | sha256sum -c -; \
    tar xzf "${name}.tar.gz"; \
    install -m 0755 "${name}/redis_exporter" /usr/bin/redis_exporter; \
    rm -rf /tmp/*; \
    adduser -D -H exporter

USER exporter
EXPOSE 9121
ENTRYPOINT ["/usr/bin/redis_exporter"]
