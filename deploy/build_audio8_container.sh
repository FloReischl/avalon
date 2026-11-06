#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_PATH="${HOME}/.avalon/config.yaml"
IMAGE_TAG="avalon-audio8:latest"
CONTAINER_NAME="avalon-audio8"

if [[ ! -f "${CONFIG_PATH}" ]]; then
    echo "Avalon configuration not found: ${CONFIG_PATH}" >&2
    exit 1
fi

read_audio8_config() {
    python3 - "${CONFIG_PATH}" <<'PY'
import sys

import yaml

with open(sys.argv[1], encoding="utf-8") as config_file:
    audio8 = yaml.safe_load(config_file)["tts"]["audio8"]

print(f"host={audio8['host']}")
print(f"port={audio8['port']}")
PY
}

declare -A audio8_config=()
while IFS='=' read -r key value; do
    audio8_config["${key}"]="${value}"
done < <(read_audio8_config)

HOST="${audio8_config[host]:-}"
PORT="${audio8_config[port]:-}"
if [[ -z "${HOST}" || -z "${PORT}" ]]; then
    echo "Missing tts.audio8 host or port in ${CONFIG_PATH}" >&2
    exit 1
fi

API_URL="http://${HOST}:${PORT}"
RESPONSE_FILE="$(mktemp)"
trap 'rm -f "${RESPONSE_FILE}"' EXIT

docker build --tag "${IMAGE_TAG}" "${SCRIPT_DIR}/audio8"

if docker container inspect "${CONTAINER_NAME}" >/dev/null 2>&1; then
    if [[ "$(docker container inspect --format '{{.State.Running}}' "${CONTAINER_NAME}")" == "true" ]]; then
        docker stop "${CONTAINER_NAME}"
    fi
    docker rm "${CONTAINER_NAME}"
fi

docker run --detach \
    --volume /var/lib/models/Audio8-TTS-Realistic-0.6b:/opt/models/audio8:ro \
    --name "${CONTAINER_NAME}" \
    --gpus all \
    --publish "${HOST}:${PORT}:8000" \
    "${IMAGE_TAG}"

deadline=$((SECONDS + 60))
ready=false
while (( SECONDS < deadline )); do
    if [[ "$(curl --fail --silent --show-error \
        --max-time "$((deadline - SECONDS))" \
        --output /dev/null \
        --write-out '%{http_code}' \
        "${API_URL}/health")" == "200" ]]; then
        ready=true
        break
    fi
    sleep 1
done

if [[ "${ready}" != true ]]; then
    echo "Audio8 container did not become ready within 60 seconds" >&2
    exit 1
fi

if [[ "$(curl --fail --silent --show-error \
    --header 'Content-Type: application/json' \
    --data '{"text":"Hallo", "voice":"default"}' \
    --output "${RESPONSE_FILE}" \
    --write-out '%{http_code}' \
    "${API_URL}/synthesize")" != "200" ]]; then
    echo "Audio8 synthesis request did not return HTTP 200" >&2
    exit 1
fi

if [[ ! -s "${RESPONSE_FILE}" ]]; then
    echo "Audio8 synthesis response is empty" >&2
    exit 1
fi

docker stop "${CONTAINER_NAME}"
