FROM python:3.12-slim-bookworm

ARG BITCOIN_VERSION=30.2
ARG TARGETARCH

RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates curl gnucobol gosu tini \
    && rm -rf /var/lib/apt/lists/* \
    && case "${TARGETARCH}" in \
         amd64) BITCOIN_ARCH=x86_64-linux-gnu; BITCOIN_SHA256=6aa7bb4feb699c4c6262dd23e4004191f6df7f373b5d5978b5bcdd4bb72f75d8 ;; \
         arm64) BITCOIN_ARCH=aarch64-linux-gnu; BITCOIN_SHA256=73e76c14edc79808a0511c744d102ffbb494807ee90cbcba176568243254b532 ;; \
         *) echo "Unsupported target architecture: ${TARGETARCH}" >&2; exit 2 ;; \
       esac \
    && curl --fail --show-error --location \
       "https://bitcoincore.org/bin/bitcoin-core-${BITCOIN_VERSION}/bitcoin-${BITCOIN_VERSION}-${BITCOIN_ARCH}.tar.gz" \
       --output /tmp/bitcoin.tar.gz \
    && echo "${BITCOIN_SHA256}  /tmp/bitcoin.tar.gz" | sha256sum --check --strict \
    && tar --extract --gzip --file /tmp/bitcoin.tar.gz --directory /tmp \
    && install -m 0755 "/tmp/bitcoin-${BITCOIN_VERSION}/bin/bitcoind" /usr/local/bin/bitcoind \
    && install -m 0755 "/tmp/bitcoin-${BITCOIN_VERSION}/bin/bitcoin-cli" /usr/local/bin/bitcoin-cli \
    && rm -rf /tmp/bitcoin.tar.gz "/tmp/bitcoin-${BITCOIN_VERSION}"

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin ibtcm

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY site ./site
COPY mainframe ./mainframe
COPY scripts ./scripts
RUN python -m pip install --no-cache-dir . \
    && mkdir -p /data /app/build \
    && chown -R ibtcm:ibtcm /data /app/build

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src \
    IBTCM_PUBLIC_MODE=true

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --retries=3 \
    CMD curl --fail --silent http://127.0.0.1:8080/api/v1/health >/dev/null || exit 1

ENTRYPOINT ["/usr/bin/tini", "--", "/app/scripts/fly-entrypoint.sh"]
