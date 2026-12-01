"""Casos de uso de compra de veículos.

O fluxo de compra tem duas etapas:

1. ComprarVeiculo: o comprador autenticado inicia a compra. O veículo é reservado
   e é gerado um código de pagamento (codigo_pagamento).
2. ProcessarNotificacaoPagamento: o meio de pagamento avisa, via webhook, se o
   pagamento foi aprovado ou recusado. Aprovado efetiva a compra (veículo vendido).
   Recusado cancela a compra (veículo volta a ficar disponível).
"""

import logging
from uuid import UUID

from vendas.aplicacao.dtos import CompraSaida, Pagina, ResultadoPagamento
from vendas.aplicacao.portas import Relogio, Solicitante, UnidadeDeTrabalho
from vendas.dominio.erros import AcessoNegado, CompraNaoEncontrada, VeiculoNaoEncontrado
from vendas.dominio.venda import StatusVenda, Venda

registro = logging.getLogger(__name__)


class ComprarVeiculo:
    def __init__(self, uow: UnidadeDeTrabalho, relogio: Relogio) -> None:
        self._uow = uow
        self._relogio = relogio

    def executar(self, solicitante: Solicitante, veiculo_id: UUID) -> CompraSaida:
        if solicitante.e_administrador:
            raise AcessoNegado("Compras devem ser feitas por um comprador cadastrado.")

        with self._uow as uow:
            veiculo = uow.veiculos.obter(veiculo_id)
            if veiculo is None:
                raise VeiculoNaoEncontrado()
            venda = Venda.iniciar(
                veiculo=veiculo, comprador_id=solicitante.sujeito, agora=self._relogio.agora()
            )
            # salvar() falha se outra compra tiver reservado o veículo entre a leitura
            # e a gravação (controle de concorrência otimista).
            uow.veiculos.salvar(veiculo)
            uow.vendas.adicionar(venda)
            uow.confirmar()

        registro.info("Compra %s iniciada para o veículo %s", venda.id, veiculo.id)
        return CompraSaida.de_entidade(venda, veiculo)


class ProcessarNotificacaoPagamento:
    """Efetiva ou cancela a compra conforme o resultado do pagamento.

    A operação é idempotente: meios de pagamento costumam reenviar a mesma
    notificação, e um reenvio de uma compra já concluída apenas devolve o estado atual.
    """

    def __init__(self, uow: UnidadeDeTrabalho, relogio: Relogio) -> None:
        self._uow = uow
        self._relogio = relogio

    def executar(self, codigo_pagamento: str, resultado: ResultadoPagamento) -> CompraSaida:
        with self._uow as uow:
            venda = uow.vendas.obter_por_codigo_pagamento(codigo_pagamento)
            if venda is None:
                raise CompraNaoEncontrada()
            veiculo = uow.veiculos.obter(venda.veiculo_id)
            if veiculo is None:  # pragma: no cover (integridade garantida por chave estrangeira)
                raise VeiculoNaoEncontrado()

            ja_processada = (
                resultado is ResultadoPagamento.APROVADO and venda.status is StatusVenda.CONCLUIDA
            ) or (
                resultado is ResultadoPagamento.RECUSADO and venda.status is StatusVenda.CANCELADA
            )
            if ja_processada:
                return CompraSaida.de_entidade(venda, veiculo)

            agora = self._relogio.agora()
            if resultado is ResultadoPagamento.APROVADO:
                venda.concluir(veiculo, agora)
            else:
                venda.cancelar(veiculo, "Pagamento recusado", agora)
            uow.veiculos.salvar(veiculo)
            uow.vendas.salvar(venda)
            uow.confirmar()

        registro.info("Compra %s atualizada para %s", venda.id, venda.status.value)
        return CompraSaida.de_entidade(venda, veiculo)


class CancelarCompra:
    """Cancela uma compra pendente. Permitido ao próprio comprador ou a um administrador."""

    def __init__(self, uow: UnidadeDeTrabalho, relogio: Relogio) -> None:
        self._uow = uow
        self._relogio = relogio

    def executar(
        self, solicitante: Solicitante, compra_id: UUID, motivo: str | None
    ) -> CompraSaida:
        with self._uow as uow:
            venda = uow.vendas.obter(compra_id)
            if venda is None or not (
                solicitante.e_administrador or venda.pertence_a(solicitante.sujeito)
            ):
                raise CompraNaoEncontrada()
            veiculo = uow.veiculos.obter(venda.veiculo_id)
            if veiculo is None:  # pragma: no cover
                raise VeiculoNaoEncontrado()
            motivo_padrao = (
                "Cancelada pela revenda"
                if solicitante.e_administrador
                else "Cancelada pelo comprador"
            )
            venda.cancelar(veiculo, motivo or motivo_padrao, self._relogio.agora())
            uow.veiculos.salvar(veiculo)
            uow.vendas.salvar(venda)
            uow.confirmar()
        return CompraSaida.de_entidade(venda, veiculo)


class ObterCompra:
    """Consulta uma compra. Um comprador só enxerga as próprias compras.

    Para um comprador, a compra de outra pessoa responde como "não encontrada", e não
    como "acesso negado", para não revelar quais identificadores existem.
    """

    def __init__(self, uow: UnidadeDeTrabalho) -> None:
        self._uow = uow

    def executar(self, solicitante: Solicitante, compra_id: UUID) -> CompraSaida:
        with self._uow as uow:
            venda = uow.vendas.obter(compra_id)
            if venda is None or not (
                solicitante.e_administrador or venda.pertence_a(solicitante.sujeito)
            ):
                raise CompraNaoEncontrada()
            veiculo = uow.veiculos.obter(venda.veiculo_id)
        return CompraSaida.de_entidade(venda, veiculo)


class ListarCompras:
    """Comprador vê as próprias compras. Administrador vê todas."""

    def __init__(self, uow: UnidadeDeTrabalho) -> None:
        self._uow = uow

    def executar(
        self, solicitante: Solicitante, limite: int, deslocamento: int
    ) -> Pagina[CompraSaida]:
        filtro_comprador = None if solicitante.e_administrador else solicitante.sujeito
        with self._uow as uow:
            vendas, total = uow.vendas.listar(filtro_comprador, limite, deslocamento)
            veiculos = uow.veiculos.obter_varios({v.veiculo_id for v in vendas})
        return Pagina(
            itens=[CompraSaida.de_entidade(v, veiculos.get(v.veiculo_id)) for v in vendas],
            total=total,
            limite=limite,
            deslocamento=deslocamento,
        )
