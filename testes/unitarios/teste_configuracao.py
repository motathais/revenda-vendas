import pytest
from pydantic import SecretStr, ValidationError

from vendas.infraestrutura.configuracao import Configuracao


def teste_producao_exige_segredo_do_webhook() -> None:
    with pytest.raises(ValidationError):
        Configuracao(ambiente="producao")
    valida = Configuracao(ambiente="producao", segredo_webhook_pagamento=SecretStr("forte"))
    assert valida.segredo_webhook_pagamento.get_secret_value() == "forte"
