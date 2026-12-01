"""Raiz de composição do serviço de vendas.

Aqui as portas recebem suas implementações concretas. Cada caso de uso é criado
com uma unidade de trabalho nova, então cada requisição tem a sua própria transação.
"""

from sqlalchemy.orm import Session, sessionmaker

from vendas.adaptadores.autenticacao.verificador_jwt import VerificadorJwt
from vendas.adaptadores.persistencia.unidade_de_trabalho import UnidadeDeTrabalhoSqlAlchemy
from vendas.aplicacao.casos_de_uso.compras import (
    CancelarCompra,
    ComprarVeiculo,
    ListarCompras,
    ObterCompra,
    ProcessarNotificacaoPagamento,
)
from vendas.aplicacao.casos_de_uso.veiculos import (
    AtualizarVeiculo,
    CadastrarVeiculo,
    ListarVeiculosPorStatus,
    ObterVeiculo,
)
from vendas.aplicacao.portas import Relogio, VerificadorToken
from vendas.infraestrutura.configuracao import Configuracao
from vendas.infraestrutura.relogio import RelogioSistema


class Conteiner:
    def __init__(
        self,
        configuracao: Configuracao,
        fabrica_sessoes: sessionmaker[Session],
        verificador_token: VerificadorToken | None = None,
        relogio: Relogio | None = None,
    ) -> None:
        self.configuracao = configuracao
        self.fabrica_sessoes = fabrica_sessoes
        self.relogio = relogio or RelogioSistema()
        self.verificador_token = verificador_token or VerificadorJwt.a_partir_do_jwks(
            configuracao.url_jwks_identidade,
            emissor=configuracao.emissor_identidade,
            audiencia=configuracao.audiencia_identidade,
        )

    def _uow(self) -> UnidadeDeTrabalhoSqlAlchemy:
        return UnidadeDeTrabalhoSqlAlchemy(self.fabrica_sessoes)

    def cadastrar_veiculo(self) -> CadastrarVeiculo:
        return CadastrarVeiculo(self._uow(), self.relogio)

    def atualizar_veiculo(self) -> AtualizarVeiculo:
        return AtualizarVeiculo(self._uow(), self.relogio)

    def obter_veiculo(self) -> ObterVeiculo:
        return ObterVeiculo(self._uow())

    def listar_veiculos(self) -> ListarVeiculosPorStatus:
        return ListarVeiculosPorStatus(self._uow())

    def comprar_veiculo(self) -> ComprarVeiculo:
        return ComprarVeiculo(self._uow(), self.relogio)

    def processar_pagamento(self) -> ProcessarNotificacaoPagamento:
        return ProcessarNotificacaoPagamento(self._uow(), self.relogio)

    def cancelar_compra(self) -> CancelarCompra:
        return CancelarCompra(self._uow(), self.relogio)

    def obter_compra(self) -> ObterCompra:
        return ObterCompra(self._uow())

    def listar_compras(self) -> ListarCompras:
        return ListarCompras(self._uow())
