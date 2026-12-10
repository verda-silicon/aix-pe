# The simulator of CI (Ubuntu 24.04 package: Verilator 5.020), for cross-version checks on a developer machine:
#   docker build -t aix-pe-verilator-5.020 -f tools/docker/verilator-5.020.Dockerfile tools/docker
#   docker run --rm -v "$PWD":/w -w /w aix-pe-verilator-5.020 python3 tools/fwd_versions.py inner
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends verilator g++ make cmake zlib1g-dev python3 python3-numpy python3-yaml python3-pytest ca-certificates && rm -rf /var/lib/apt/lists/*
