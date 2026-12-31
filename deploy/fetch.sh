#!/bin/sh
# Processus de préparation isolé. Aucun port publié ni accès à la clé.
set -eu
dir=/models/manifests/registry.ollama.ai/library
if test -f "$dir/qwen2.5/3b" && test -f "$dir/bge-m3/latest"; then exit 0; fi
ollama serve >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in $(seq 1 45); do
    if ollama list >/dev/null 2>&1; then break; fi
    sleep 1
done
ollama list >/dev/null
ollama pull bge-m3:latest
ollama pull qwen2.5:3b
