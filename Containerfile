# MimeTestData toolbox image.
#
# Holds every detector plus the tools needed to fetch and unpack open datasets,
# so nothing lands on the host. The repo is mounted at /work at runtime; the
# pipeline writes the corpus, manifest and results back there. We do NOT
# generate files in here -- the corpus is real files sourced from open datasets.
# Delete the image and the host is clean.
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    VENV=/opt/venv \
    NODE_HOME=/opt/node \
    TIKA_JAR=/opt/tika/tika-app.jar \
    TIKA_SERVER_JAR=/opt/tika/tika-server.jar \
    FILETYPE_MODULE=/opt/node/node_modules/file-type/index.js \
    PATH=/opt/venv/bin:/usr/local/bin:/usr/bin:/bin

# --- detectors (C / Python / Java / Perl) + runtimes + fetch/unpack tools -
RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl git unzip \
        file \
        shared-mime-info \
        python3 python3-venv \
        nodejs npm \
        default-jre-headless \
        libimage-exiftool-perl \
        p7zip-full \
    && rm -rf /var/lib/apt/lists/*

# --- Python detector libs (independent pure-Python implementations) ------
RUN python3 -m venv "$VENV" \
    && "$VENV/bin/pip" install --no-cache-dir --upgrade pip \
    && "$VENV/bin/pip" install --no-cache-dir puremagic==1.30 filetype==1.2.0

# --- Node detector lib (file-type, independent JS implementation) --------
# Pinned to a line that runs on Debian's Node 18. Imported by absolute path
# from the adapter, so cwd/NODE_PATH quirks don't matter.
RUN mkdir -p "$NODE_HOME" \
    && cd "$NODE_HOME" \
    && npm init -y >/dev/null 2>&1 \
    && npm install --no-audit --no-fund file-type@19 \
    && test -f "$FILETYPE_MODULE"

# --- Apache Tika (Java ecosystem) ----------------------------------------
# tika-server gives us one JVM for the whole batch (HTTP /detect per file)
# instead of a JVM start per file; the app jar is kept as a fallback.
RUN mkdir -p /opt/tika \
    && curl -fsSL -o "$TIKA_JAR" \
        https://archive.apache.org/dist/tika/2.9.2/tika-app-2.9.2.jar \
    && curl -fsSL -o "$TIKA_SERVER_JAR" \
        https://archive.apache.org/dist/tika/2.9.2/tika-server-standard-2.9.2.jar \
    && test -s "$TIKA_JAR" && test -s "$TIKA_SERVER_JAR"

# --- siegfried (Go, independent implementation) --------------------------
# A distinct codebase, so it votes like any other detector. It identifies via
# PRONOM; if you test a PRONOM-based tool, drop siegfried from the voter set so
# you aren't grading it against a shared signature source. Static binary +
# bundled signature data, so no runtime network needed.
ENV SIEGFRIED_HOME=/opt/siegfried
RUN set -e; \
    base="https://github.com/richardlehane/siegfried/releases/download/v1.11.9"; \
    (curl -fsSL "$base/siegfried_1-11-9_linux64_static.zip" -o /tmp/sf.zip \
        && unzip -o -q /tmp/sf.zip -d /tmp/sf && cp /tmp/sf/sf /usr/local/bin/sf \
        && chmod +x /usr/local/bin/sf \
        && mkdir -p "$SIEGFRIED_HOME" \
        && curl -fsSL "$base/data_1-11-9.zip" -o /tmp/sfdata.zip \
        && unzip -o -q /tmp/sfdata.zip -d "$SIEGFRIED_HOME" \
        && sf -version) \
    || echo "siegfried unavailable; pipeline will skip it"; \
    rm -rf /tmp/sf.zip /tmp/sf /tmp/sfdata.zip

WORKDIR /work
CMD ["/bin/bash"]
