#!/bin/bash
# Catraca em duas etapas para uma ou mais candidatas (protocolo de docs/CATRACA.md,
# versão 2026-12-02). Sem pré-seleção: cada candidata faz a etapa rápida, em ordem,
# até a primeira promovida.
#
# Uso: tools/catraca.sh PASTA_SAIDA ETAPA1 CANDIDATA1.json [CANDIDATA2.json ...]
#   ETAPA1: treino (pesos da avaliação) ou tempo:3 (genes de busca)
#
# Retomável: rode de novo depois de um reinício; cada candidata continua dos pares já
# gravados e pula as que já têm resultado-catraca.json. Rode a partir da raiz do
# repositório.
set -euo pipefail
OUT=${1:?pasta de saída}
STAGE1=${2:?busca da etapa rápida: treino ou tempo:3}
shift 2
[ $# -ge 1 ] || { echo "dê pelo menos uma candidata" >&2; exit 2; }
mkdir -p "$OUT"
for cand in "$@"; do
  name=$(basename "$cand" .json)
  dir="$OUT/$name"
  [ -f "$dir/resultado-catraca.json" ] || python3 -m luna catraca --candidate "$cand" \
    --etapa1 "$STAGE1" --out "$dir"
  if python3 -c "import json,sys;sys.exit(0 if json.load(open(sys.argv[1]))['promoted'] else 1)" \
      "$dir/resultado-catraca.json"; then
    echo "$name promovida"
    exit 0
  fi
  echo "$name não promovida"
done
