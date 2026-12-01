#!/usr/bin/env bash
# Cria (ou atualiza) o Secret do serviço de vendas sem gravar nada no repositório.
#
# Os valores vêm de variáveis de ambiente. No pipeline elas são preenchidas a
# partir dos GitHub Secrets. Localmente, o que não for informado é gerado na
# hora e, se o Secret já existir no cluster, ele é mantido (trocar a senha de
# um banco já inicializado quebraria a conexão).
#
# Variáveis: SENHA_BANCO_VENDAS, SEGREDO_WEBHOOK_PAGAMENTO
set -euo pipefail

NAMESPACE=revenda-vendas
SECRET=vendas-segredos

kubectl apply -f "$(dirname "$0")/../implantacao/k8s/base/namespace.yaml" >/dev/null

secret_existe() { kubectl -n "$NAMESPACE" get secret "$SECRET" >/dev/null 2>&1; }

if [[ -n "${SENHA_BANCO_VENDAS:-}" ]] || ! secret_existe; then
  kubectl -n "$NAMESPACE" create secret generic "$SECRET" \
    --from-literal=SENHA_BANCO="${SENHA_BANCO_VENDAS:-$(openssl rand -hex 24)}" \
    --from-literal=SEGREDO_WEBHOOK_PAGAMENTO="${SEGREDO_WEBHOOK_PAGAMENTO:-segredo-webhook-desenvolvimento}" \
    --dry-run=client -o yaml | kubectl apply -f - >/dev/null
  echo "Secret $NAMESPACE/$SECRET aplicado"
else
  echo "Secret $NAMESPACE/$SECRET já existe, mantido"
fi
