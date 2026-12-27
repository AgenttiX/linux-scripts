#!/usr/bin/env bash
set -euo pipefail

# Run all the Geekbench versions downloaded with download_geekbench.sh.
# A failing benchmark does not prevent running the others, as e.g. some of the GPU APIs may not be available.

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
REPO_DIR="$(dirname "$(dirname "$(dirname "${SCRIPT_DIR}")")")"
DIR="${REPO_DIR}/reports/report/geekbench"
mkdir -p "${DIR}"

# Run a Geekbench binary once for each of the given argument strings and save the output.
# Usage: run-geekbench NAME PATH ARGS...
function run-geekbench() {
  local NAME="$1" BINARY="$2" OUTPUT="${DIR}/$1.txt" ARGS_STR
  local -a ARGS
  shift 2
  if [ ! -x "${BINARY}" ]; then
    echo "${NAME} was not found. Skipping."
    return
  fi
  : > "${OUTPUT}"
  for ARGS_STR in "$@"; do
    read -r -a ARGS <<< "${ARGS_STR}"
    echo "Running ${NAME} ${ARGS_STR}"
    # Geekbench AI searches for its libraries in the working directory.
    if ! ( cd "$(dirname "${BINARY}")" && "./$(basename "${BINARY}")" "${ARGS[@]}" ) |& tee -a "${OUTPUT}"; then
      echo "Running ${NAME} ${ARGS_STR} failed." |& tee -a "${OUTPUT}"
    fi
  done
}

# Print the path of the x86_64 binary of the given major version.
function find-geekbench() {
  local -a SEARCH=( "${SCRIPT_DIR}/Geekbench-$1."*"/geekbench_x86_64" )
  echo "${SEARCH[0]}"
}

# The --save option is unavailable without a license.
# TODO: process the lists of GPUs and run on all of them

# The "banff" launcher selects the AVX2 version if the CPU supports it.
GEEKBENCH_AI=( "${SCRIPT_DIR}/GeekbenchAI-"*"/banff" )
run-geekbench "geekbench-ai" "${GEEKBENCH_AI[0]}" "--ai-list" "--ai"
run-geekbench "geekbench-6" "$(find-geekbench 6)" "--sysinfo" "--gpu-list" "--cpu" "--gpu OpenCL" "--gpu Vulkan"
run-geekbench "geekbench-5" "$(find-geekbench 5)" \
  "--sysinfo" "--compute-list" "--cpu" "--compute CUDA" "--compute OpenCL" "--compute Vulkan"
run-geekbench "geekbench-4" "$(find-geekbench 4)" \
  "--sysinfo" "--compute-list" "--cpu" "--compute CUDA" "--compute OpenCL"
# These don't have GPU benchmarks.
run-geekbench "geekbench-3" "$(find-geekbench 3)" "--sysinfo" "--benchmark"
run-geekbench "geekbench-2" "$(find-geekbench 2)" "--sysinfo" "--benchmark"
