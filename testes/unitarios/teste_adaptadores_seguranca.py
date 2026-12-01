import time
from uuid import uuid4

import pytest
from jwt import PyJWKClientConnectionError

from testes.tokens import AUDIENCIA, CHAVE_PUBLICA, EMISSOR, OUTRA_CHAVE, criar_token
from vendas.adaptadores.autenticacao.verificador_jwt import VerificadorJwt
from vendas.adaptadores.http.assinatura_webhook import assinar, verificar_assinatura
from vendas.aplicacao.portas import Papel
from vendas.dominio.erros import AssinaturaInvalida, DependenciaIndisponivel, TokenInvalido

SEGREDO = "segredo"
CORPO = b'{"codigo_pagamento":"abc","status":"aprovado"}'


def verificador() -> VerificadorJwt:
    return VerificadorJwt(lambda _: CHAVE_PUBLICA, emissor=EMISSOR, audiencia=AUDIENCIA)


class TesteVerificadorJwt:
    def teste_token_valido(self) -> None:
        sujeito = uuid4()
        solicitante = verificador().verificar(criar_token(sujeito, "ADMINISTRADOR"))
        assert solicitante.sujeito == sujeito
        assert solicitante.papel is Papel.ADMINISTRADOR

    @pytest.mark.parametrize(
        "opcoes",
        [
            {"validade": -10},
            {"emissor": "outro"},
            {"audiencia": "outra"},
            {"chave": OUTRA_CHAVE},
            {"papel": "SUPERUSUARIO"},
        ],
    )
    def teste_tokens_invalidos(self, opcoes: dict[str, object]) -> None:
        with pytest.raises(TokenInvalido):
            verificador().verificar(criar_token(uuid4(), **opcoes))  # type: ignore[arg-type]

    def teste_identidade_fora_do_ar_vira_indisponibilidade(self) -> None:
        def falhar(_: str) -> object:
            raise PyJWKClientConnectionError("fora do ar")

        with pytest.raises(DependenciaIndisponivel):
            VerificadorJwt(falhar, emissor=EMISSOR, audiencia=AUDIENCIA).verificar("x.y.z")


class TesteAssinaturaWebhook:
    def teste_assinatura_valida(self) -> None:
        instante = str(int(time.time()))
        verificar_assinatura(
            segredo=SEGREDO,
            instante=instante,
            assinatura=assinar(SEGREDO, instante, CORPO),
            corpo=CORPO,
            tolerancia_segundos=300,
        )

    @pytest.mark.parametrize(
        "instante,assinatura,corpo",
        [
            (None, "sha256=x", CORPO),
            ("abc", "sha256=x", CORPO),
            ("{agora}", "sha256=errada", CORPO),
            ("{agora}", "{valida}", b'{"codigo_pagamento":"abc","status":"recusado"}'),
            ("{antigo}", "{valida_antiga}", CORPO),
        ],
    )
    def teste_assinaturas_invalidas(
        self, instante: str | None, assinatura: str, corpo: bytes
    ) -> None:
        agora = str(int(time.time()))
        antigo = str(int(time.time()) - 3600)
        substituicoes = {
            "{agora}": agora,
            "{antigo}": antigo,
            "{valida}": assinar(SEGREDO, agora, CORPO),
            "{valida_antiga}": assinar(SEGREDO, antigo, CORPO),
        }
        valor_instante = substituicoes.get(instante, instante) if instante else None
        valor_assinatura = substituicoes.get(assinatura, assinatura)
        with pytest.raises(AssinaturaInvalida):
            verificar_assinatura(
                segredo=SEGREDO,
                instante=valor_instante,
                assinatura=valor_assinatura,
                corpo=corpo,
                tolerancia_segundos=300,
            )
