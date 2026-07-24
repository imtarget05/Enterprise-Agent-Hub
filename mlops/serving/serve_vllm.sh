#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(dirname "$SCRIPT_DIR")"

MODEL_NAME="${MODEL_NAME:-Qwen/Qwen2.5-7B-Instruct}"
LORA_ADAPTER_PATH="${LORA_ADAPTER_PATH:-${BASE_DIR}/checkpoints/qwen2.5-7b-instruct-lora/final}"
PORT="${PORT:-8000}"
HOST="${HOST:-0.0.0.0}"
MAX_MODEL_LEN="${MAX_MODEL_LEN:-2048}"
GPU_MEMORY_UTIL="${GPU_MEMORY_UTIL:-0.90}"
DTYPE="${DTYPE:-bfloat16}"
TENSOR_PARALLEL_SIZE="${TENSOR_PARALLEL_SIZE:-1}"
API_KEY="${API_KEY:-}"
SERVED_MODEL_NAME="${SERVED_MODEL_NAME:-enterprise-agent-hub-qwen}"
ENABLE_LORA="${ENABLE_LORA:-true}"
MAX_LORA_RANK="${MAX_LORA_RANK:-16}"
LOGDIR="${LOGDIR:-${BASE_DIR}/logs}"

mkdir -p "$LOGDIR"

if [ ! -d "$LORA_ADAPTER_PATH" ]; then
    echo "WARNING: LoRA adapter path '$LORA_ADAPTER_PATH' does not exist."
    echo "vLLM will load the base model without LoRA adapters."
    LORA_ARGS=""
else
    LORA_ARGS="--enable-lora \
        --lora-modules ${SERVED_MODEL_NAME}=${LORA_ADAPTER_PATH} \
        --max-lora-rank ${MAX_LORA_RANK}"
fi

if [ -n "$API_KEY" ]; then
    API_KEY_ARGS="--api-key ${API_KEY}"
else
    API_KEY_ARGS=""
fi

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
LOGFILE="${LOGDIR}/vllm_serve_${TIMESTAMP}.log"

echo "=========================================="
echo "Starting vLLM server"
echo "  Model:       ${MODEL_NAME}"
echo "  LoRA:        ${LORA_ADAPTER_PATH}"
echo "  Port:        ${PORT}"
echo "  GPU Memory:  ${GPU_MEMORY_UTIL}"
echo "  Dtype:       ${DTYPE}"
echo "  TP Size:     ${TENSOR_PARALLEL_SIZE}"
echo "  Log file:    ${LOGFILE}"
echo "=========================================="

CMD="python -m vllm.entrypoints.openai.api_server \
    --model ${MODEL_NAME} \
    --host ${HOST} \
    --port ${PORT} \
    --max-model-len ${MAX_MODEL_LEN} \
    --gpu-memory-utilization ${GPU_MEMORY_UTIL} \
    --dtype ${DTYPE} \
    --tensor-parallel-size ${TENSOR_PARALLEL_SIZE} \
    --trust-remote-code \
    --served-model-name ${SERVED_MODEL_NAME} \
    ${LORA_ARGS} \
    ${API_KEY_ARGS} \
    2>&1 | tee ${LOGFILE}"

echo "Running: python -m vllm.entrypoints.openai.api_server ..."
eval "$CMD"
