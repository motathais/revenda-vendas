"""Verificação da assinatura das notificações de pagamento.

O meio de pagamento assina cada notificação com HMAC-SHA256 usando um segredo
compartilhado. A assinatura cobre o instante do envio e o corpo exato da requisição:

    X-Webhook-Instante:   1763500000
    X-Webhook-Assinatura: sha256=<hex de HMAC(segredo, "<instante>.<corpo>")>

Isso garante que a notificação veio de quem conhece o segredo, que o corpo não foi
alterado e que ela não é uma cópia antiga reenviada (instantes fora da janela de
tolerância são recusados).
"""

import hashlib
import hmac
import time

from vendas.dominio.erros import AssinaturaInvalida


def assinar(segredo: str, instante: str, corpo: bytes) -> str:
    mensagem = instante.encode("utf-8") + b"." + corpo
    resumo = hmac.new(segredo.encode("utf-8"), mensagem, hashlib.sha256).hexdigest()
    return f"sha256={resumo}"


def verificar_assinatura(
    *,
    segredo: str,
    instante: str | None,
    assinatura: str | None,
    corpo: bytes,
    tolerancia_segundos: int,
    agora: float | None = None,
) -> None:
    if not instante or not assinatura:
        raise AssinaturaInvalida()
    try:
        enviado_em = int(instante)
    except ValueError as erro:
        raise AssinaturaInvalida() from erro
    atual = agora if agora is not None else time.time()
    if abs(atual - enviado_em) > tolerancia_segundos:
        raise AssinaturaInvalida()
    esperada = assinar(segredo, instante, corpo)
    if not hmac.compare_digest(esperada, assinatura):
        raise AssinaturaInvalida()
