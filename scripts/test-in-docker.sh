#!/usr/bin/env bash
# Run the ltspice-pdk test suite in the pinned iic-osic-tools image.
#
#   scripts/test-in-docker.sh                 # fetch, reproduce, licenses, symbols, ngspice
#   scripts/test-in-docker.sh --quick         # same, with a 6-case ngspice subset
#   scripts/test-in-docker.sh --ltspice       # only the LTspice stage, in the LTspice image
#   scripts/test-in-docker.sh --stages licenses symbols
#
# The repository is mounted read-only. The tests run on a copy of its tracked and
# untracked-but-not-ignored files, so uncommitted changes are tested and nothing
# in the checkout is modified. Reports go to ./test-results (TEST_RESULTS to override).
set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
RESULTS=${TEST_RESULTS:-$REPO/test-results}
IMAGE=${LTSPICE_PDK_TEST_IMAGE:-hpretl/iic-osic-tools@sha256:bc8a36ad88a3c9a8edf24cb4fa97141aaa570e1243be50b28eb90f980498e380}
LTSPICE_IMAGE=${LTSPICE_PDK_LTSPICE_IMAGE:-ltspice-pdk-ltspice:local}

ARGS=()
LTSPICE=0
for a in "$@"; do
  if [ "$a" = "--ltspice" ]; then LTSPICE=1; else ARGS+=("$a"); fi
done
mkdir -p "$RESULTS"

# Copy the working tree (without .git internals) into the container's /tmp/work.
COPY='set -e
export HOME=/tmp
git config --global --add safe.directory /src
mkdir -p /tmp/work
cd /src && git ls-files -z --cached --others --exclude-standard | tar --null -T - -cf - | tar -C /tmp/work -xf -
cd /tmp/work && git init -q && git add -A && git -c user.name=test -c user.email=test@localhost commit -qm snapshot'

if [ "$LTSPICE" = 1 ]; then
  if ! docker image inspect "$LTSPICE_IMAGE" >/dev/null 2>&1; then
    echo "Building $LTSPICE_IMAGE (downloads LTspice from analog.com; see TESTING.md)" >&2
    docker build -t "$LTSPICE_IMAGE" "$REPO/docker/ltspice"
  fi
  # Wine needs the prefix owner to run it, so this container runs as root and
  # hands the reports back to the caller's uid at the end.
  exec docker run --rm -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" -v "$REPO:/src:ro" -v "$RESULTS:/results" \
    "$LTSPICE_IMAGE" bash -c "$COPY"'
status=0
python3 /tmp/work/tests/run_all.py --repo /tmp/work --results /results --stages ltspice "$@" || status=$?
chown -R "$HOST_UID:$HOST_GID" /results
exit $status' _ "${ARGS[@]}"
fi

exec docker run --rm --user "$(id -u):$(id -g)" -v "$REPO:/src:ro" -v "$RESULTS:/results" "$IMAGE" --skip \
  bash -c "$COPY"'
python3 /tmp/work/tests/run_all.py --repo /tmp/work --results /results "$@"' _ "${ARGS[@]}"
