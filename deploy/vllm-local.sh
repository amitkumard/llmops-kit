#!/usr/bin/env bash
# One GPU, OpenAI-compatible API on :8000. Then point OpenAICompatibleProvider at it.
# usage: MODEL=your-org/your-model ./deploy/vllm-local.sh
set -euo pipefail
: "${MODEL:?set MODEL to a Hugging Face model id}"
exec vllm serve "$MODEL" --host 127.0.0.1 --port 8000 \
  --max-model-len 8192 --gpu-memory-utilization 0.90 --enable-prefix-caching
