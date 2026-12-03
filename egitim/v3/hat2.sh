#!/bin/bash
# Bellek sınırlı etiketleme hattı. Çalıştırma:
#   systemd-run --user --unit=kama-hat --collect -p MemoryMax=6G -p MemorySwapMax=2G --working-directory=$PWD ./hat2.sh
cd "$(dirname "$0")"
export OLLAMA_HOST=127.0.0.1:11435 OLLAMA_MODELS=${OLLAMA_MODELS:-$HOME/.ollama/models} OLLAMA_NOPRUNE=1 OLLAMA_NUM_PARALLEL=2 \
       OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_KEEP_ALIVE=24h OLLAMA_CONTEXT_LENGTH=2048
/usr/local/bin/ollama serve > ollama.log 2>&1 &
OP=$!; trap "kill $OP 2>/dev/null" EXIT
until curl -s localhost:11435/api/tags >/dev/null; do sleep 1; done
echo "[$(date +%H:%M)] sentez etiketleme ($(wc -l < veri/sentez.jsonl) mesaj)"
python3 tek_etiketle.py veri/sentez.jsonl veri/sentez_etiketli.jsonl 2
echo "[$(date +%H:%M)] havuz etiketleme"
python3 tek_etiketle.py veri/havuz_zararli.jsonl veri/etiketli_zararli.jsonl 2
echo "[$(date +%H:%M)] HAT BİTTİ"
