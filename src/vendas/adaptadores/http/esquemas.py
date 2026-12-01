from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from vendas.aplicacao.dtos import ResultadoPagamento


class VeiculoCadastroRequisicao(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "marca": "Toyota",
                "modelo": "Corolla XEi 2.0",
                "ano": 2022,
                "cor": "Prata",
                "preco": "118900.00",
            }
        }
    )

    marca: str = Field(min_length=1, max_length=60)
    modelo: str = Field(min_length=1, max_length=60)
    ano: int = Field(description="Ano do modelo")
    cor: str = Field(min_length=1, max_length=30)
    preco: Decimal = Field(gt=0, max_digits=10, decimal_places=2, description="Preço em reais")


class VeiculoAtualizacaoRequisicao(BaseModel):
    """Edição parcial. Apenas os campos enviados são alterados."""

    model_config = ConfigDict(json_schema_extra={"example": {"preco": "112500.00", "cor": "Preto"}})

    marca: str | None = Field(default=None, min_length=1, max_length=60)
    modelo: str | None = Field(default=None, min_length=1, max_length=60)
    ano: int | None = None
    cor: str | None = Field(default=None, min_length=1, max_length=30)
    preco: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)

    @model_validator(mode="after")
    def pelo_menos_um_campo(self) -> "VeiculoAtualizacaoRequisicao":
        if not self.model_fields_set:
            raise ValueError("Informe ao menos um campo para alterar.")
        for campo in self.model_fields_set:
            if getattr(self, campo) is None:
                raise ValueError(f"O campo {campo} não pode ser nulo.")
        return self


class VeiculoResposta(BaseModel):
    id: UUID
    marca: str
    modelo: str
    ano: int
    cor: str
    preco: Decimal
    status: str
    criado_em: datetime
    atualizado_em: datetime


class PaginaVeiculosResposta(BaseModel):
    itens: list[VeiculoResposta]
    total: int
    limite: int
    deslocamento: int


class CompraRequisicao(BaseModel):
    veiculo_id: UUID


class CancelamentoRequisicao(BaseModel):
    motivo: str | None = Field(default=None, max_length=255)


class CompraResposta(BaseModel):
    id: UUID
    veiculo_id: UUID
    comprador_id: UUID
    preco: Decimal
    status: str
    codigo_pagamento: str
    criado_em: datetime
    concluida_em: datetime | None
    cancelada_em: datetime | None
    motivo_cancelamento: str | None
    veiculo: VeiculoResposta | None


class PaginaComprasResposta(BaseModel):
    itens: list[CompraResposta]
    total: int
    limite: int
    deslocamento: int


class NotificacaoPagamentoRequisicao(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"example": {"codigo_pagamento": "3f2b...", "status": "aprovado"}}
    )

    codigo_pagamento: str = Field(min_length=1, max_length=64)
    status: ResultadoPagamento
