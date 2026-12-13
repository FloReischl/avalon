#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_PATH="${HOME}/.avalon/config.yaml"
MODEL_PATH="/var/lib/models/Qwen3-TTS-12Hz-1.7B-Base"
IMAGE_TAG="avalon-faster-qwen3-tts:latest"
CONTAINER_NAME="avalon-faster-qwen3-tts"

if [[ ! -f "${CONFIG_PATH}" ]]; then
    echo "Avalon configuration not found: ${CONFIG_PATH}" >&2
    exit 1
fi
if [[ ! -d "${MODEL_PATH}" ]]; then
    echo "Model directory not found: ${MODEL_PATH}" >&2
    exit 1
fi

read_config() {
    python3 - "${CONFIG_PATH}" <<'PY'
import sys
import yaml

with open(sys.argv[1], encoding="utf-8") as config_file:
    config = yaml.safe_load(config_file)["tts"]["faster_qwen3_tts"]
print(f"host={config['host']}")
print(f"port={config['port']}")
PY
}

declare -A config=()
while IFS='=' read -r key value; do
    config["${key}"]="${value}"
done < <(read_config)
HOST="${config[host]:-}"
PORT="${config[port]:-}"
if [[ -z "${HOST}" || -z "${PORT}" ]]; then
    echo "Missing tts.faster_qwen3_tts host or port in ${CONFIG_PATH}" >&2
    exit 1
fi

API_URL="http://${HOST}:${PORT}"
RESPONSE_FILE="$(mktemp)"
trap 'rm -f "${RESPONSE_FILE}"' EXIT

docker build --tag "${IMAGE_TAG}" "${SCRIPT_DIR}/faster_qwen3_tts"
if docker container inspect "${CONTAINER_NAME}" >/dev/null 2>&1; then
    if [[ "$(docker container inspect --format '{{.State.Running}}' "${CONTAINER_NAME}")" == "true" ]]; then
        docker stop "${CONTAINER_NAME}"
    fi
    docker rm "${CONTAINER_NAME}"
fi
docker run --detach \
    --volume "${MODEL_PATH}:/opt/models/qwen3-tts:ro" \
    --name "${CONTAINER_NAME}" --gpus all \
    --publish "${HOST}:${PORT}:8000" "${IMAGE_TAG}"

deadline=$((SECONDS + 60))
ready=false
while (( SECONDS < deadline )); do
    if curl --fail --silent --max-time 1 --output /dev/null "${API_URL}/health"; then
        ready=true
        break
    fi
    sleep 1
done
if [[ "${ready}" != true ]]; then
    echo "Qwen TTS container did not become ready within 60 seconds" >&2
    exit 1
fi

curl --fail --silent --show-error \
    --header 'Content-Type: application/json' \
    --data '{"text":"Hallo", "voice":"josie"}' \
    --output "${RESPONSE_FILE}" "${API_URL}/synthesize_streaming"
if [[ ! -s "${RESPONSE_FILE}" ]]; then
    echo "Qwen TTS synthesis response is empty" >&2
    exit 1
fi
python3 - "${RESPONSE_FILE}" <<'PY'
import struct
import sys

with open(sys.argv[1], "rb") as response:
    count = 0
    while True:
        header = response.read(4)
        if len(header) != 4:
            raise RuntimeError("Incomplete Qwen TTS stream")
        size = struct.unpack("!I", header)[0]
        if size == 0:
            if not count:
                raise RuntimeError("Qwen TTS produced no audio")
            break
        if size == 0xffffffff:
            length = struct.unpack("!I", response.read(4))[0]
            raise RuntimeError(response.read(length).decode("utf-8"))
        if len(response.read(size)) != size:
            raise RuntimeError("Incomplete Qwen TTS audio chunk")
        count += 1
PY
docker stop "${CONTAINER_NAME}"
