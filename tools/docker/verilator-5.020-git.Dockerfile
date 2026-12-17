# RETRY ENVIRONMENT of the PE-1.5 Docker regression (docs/138): the established image plus git, and nothing else.
# The regression of the tag calls git (unit tests and report checks compare with earlier commits); the established image has none.
#   docker build -t aix-pe-verilator-5.020-git -f tools/docker/verilator-5.020-git.Dockerfile tools/docker
FROM aix-pe-verilator-5.020
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* && git config --system --add safe.directory /w
