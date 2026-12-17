# REPAIRED environment of the PE-1.5 Docker regression (docs/143 items 1 and 3, docs/144). NOT the established image: that one is
# tools/docker/verilator-5.020.Dockerfile, unchanged. What is added and why:
#   git            the unit tests and report checks of the tag compare with earlier commits (invocation 1 failed without it)
#   Yosys, Z3      tools/pe1_5a_report.py prints the tool line of docs/55 from `yosys -V` and `z3 --version` (invocation 2 failed without them)
#   Python 3.11.4  the interpreter the PE-1.5 documents were generated with; docs/55 names it, and docs/87 has one total that Python >= 3.12 sums differently (docs/144 section 2)
# Verilator stays the Ubuntu 24.04 package (5.020), as in the established image and in CI. Sources are pinned by digest or sha256.
#   docker build -t aix-pe-pe1_5-repro -f tools/docker/pe1_5-repro.Dockerfile tools/docker
FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 AS build
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends build-essential cmake bison flex pkg-config curl ca-certificates python3 \
    libreadline-dev tcl-dev libffi-dev zlib1g-dev libssl-dev libbz2-dev liblzma-dev libsqlite3-dev libncurses-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN curl -fsSLO https://www.python.org/ftp/python/3.11.4/Python-3.11.4.tgz && echo "85c37a265e5c9dd9f75b35f954e31fbfc10383162417285e30ad25cc073a0d63  Python-3.11.4.tgz" | sha256sum -c - \
    && tar xzf Python-3.11.4.tgz && cd Python-3.11.4 && ./configure --prefix=/opt/py311 >/dev/null && make -j8 >/dev/null && make install >/dev/null
RUN curl -fsSL -o yosys.tar.gz https://github.com/YosysHQ/yosys/releases/download/v0.71/yosys.tar.gz && echo "2ec7c2ee63bb9b4065d6d5fff2786a1455e834f90ede8eb1d47791153ebef2a5  yosys.tar.gz" | sha256sum -c - \
    && mkdir yosys && tar xzf yosys.tar.gz -C yosys && cmake -S yosys -B yb -DYOSYS_WITHOUT_EDITLINE=ON -DYOSYS_WITHOUT_SLANG=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=/opt/yosys \
    && cmake --build yb -j6 && cmake --install yb

FROM ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends verilator g++ make cmake zlib1g-dev ca-certificates git \
    libreadline8t64 libtcl8.6 libffi8 libssl3t64 libbz2-1.0 liblzma5 libsqlite3-0 libncursesw6 && rm -rf /var/lib/apt/lists/* && git config --system --add safe.directory /w
COPY --from=build /opt/py311 /opt/py311
COPY --from=build /opt/yosys /opt/yosys
COPY pe1_5-repro.requirements.txt /opt/requirements.txt
RUN /opt/py311/bin/python3 -m pip install --no-cache-dir --no-deps --require-hashes -r /opt/requirements.txt
ENV PATH=/opt/py311/bin:/opt/yosys/bin:$PATH
