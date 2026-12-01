"""Configuração lida de variáveis de ambiente (ou de um arquivo .env local).

O nome de cada variável é o nome do campo em maiúsculas. Por exemplo, o campo
segredo_webhook_pagamento é lido da variável SEGREDO_WEBHOOK_PAGAMENTO.
"""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SEGREDO_WEBHOOK_DESENVOLVIMENTO = "segredo-webhook-desenvolvimento"


class Configuracao(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ambiente: Literal["desenvolvimento", "teste", "producao"] = "desenvolvimento"
    nivel_log: str = "INFO"
    url_banco: str = "sqlite:///./vendas.db"

    url_jwks_identidade: str = "http://localhost:8001/identidade/.well-known/jwks.json"
    emissor_identidade: str = "revenda-identidade"
    audiencia_identidade: str = "revenda-api"

    segredo_webhook_pagamento: SecretStr = SecretStr(_SEGREDO_WEBHOOK_DESENVOLVIMENTO)
    tolerancia_webhook_segundos: int = 300

    @model_validator(mode="after")
    def exige_segredo_real_em_producao(self) -> "Configuracao":
        if (
            self.ambiente == "producao"
            and self.segredo_webhook_pagamento.get_secret_value()
            == _SEGREDO_WEBHOOK_DESENVOLVIMENTO
        ):
            raise ValueError("SEGREDO_WEBHOOK_PAGAMENTO precisa ser definido em produção.")
        return self


@lru_cache
def obter_configuracao() -> Configuracao:
    return Configuracao()
