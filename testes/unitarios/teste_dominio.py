from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from vendas.dominio.erros import (
    DadosVeiculoInvalidos,
    TransicaoInvalida,
    VeiculoIndisponivel,
    VeiculoNaoEditavel,
)
from vendas.dominio.veiculo import StatusVeiculo, Veiculo
from vendas.dominio.venda import StatusVenda, Venda

AGORA = datetime(2026, 6, 1, tzinfo=UTC)


def criar_veiculo(**alteracoes: object) -> Veiculo:
    dados: dict[str, object] = {
        "marca": "Toyota",
        "modelo": "Corolla",
        "ano": 2022,
        "cor": "Prata",
        "preco": "118900",
        "agora": AGORA,
    }
    dados.update(alteracoes)
    return Veiculo.criar(**dados)  # type: ignore[arg-type]


class TesteVeiculo:
    def teste_cria_disponivel_com_preco_em_centavos(self) -> None:
        veiculo = criar_veiculo(preco="99999.999", marca="  Fiat   Uno ")
        assert veiculo.status is StatusVeiculo.DISPONIVEL
        assert veiculo.preco == Decimal("100000.00")
        assert veiculo.marca == "Fiat Uno"

    @pytest.mark.parametrize(
        "campo,valor",
        [
            ("preco", "0"),
            ("preco", "-1"),
            ("preco", "abc"),
            ("ano", 1899),
            ("ano", 2028),
            ("marca", "   "),
            ("cor", "x" * 31),
        ],
    )
    def teste_rejeita_dados_invalidos(self, campo: str, valor: object) -> None:
        with pytest.raises(DadosVeiculoInvalidos):
            criar_veiculo(**{campo: valor})

    def teste_aceita_ano_seguinte(self) -> None:
        assert criar_veiculo(ano=2027).ano == 2027

    def teste_edicao_parcial(self) -> None:
        veiculo = criar_veiculo()
        veiculo.atualizar(agora=AGORA, preco=Decimal("100000"), cor="Preto")
        assert (veiculo.preco, veiculo.cor, veiculo.modelo) == (
            Decimal("100000.00"),
            "Preto",
            "Corolla",
        )

    def teste_edicao_invalida_nao_altera_nada(self) -> None:
        veiculo = criar_veiculo()
        with pytest.raises(DadosVeiculoInvalidos):
            veiculo.atualizar(agora=AGORA, cor="Azul", preco=Decimal("-5"))
        assert veiculo.cor == "Prata"

    def teste_nao_edita_veiculo_reservado(self) -> None:
        veiculo = criar_veiculo()
        veiculo.reservar(AGORA)
        with pytest.raises(VeiculoNaoEditavel):
            veiculo.atualizar(agora=AGORA, preco=Decimal("1"))

    def teste_transicoes_invalidas(self) -> None:
        veiculo = criar_veiculo()
        with pytest.raises(TransicaoInvalida):
            veiculo.marcar_como_vendido(AGORA)
        with pytest.raises(TransicaoInvalida):
            veiculo.liberar(AGORA)
        veiculo.reservar(AGORA)
        with pytest.raises(VeiculoIndisponivel):
            veiculo.reservar(AGORA)


class TesteVenda:
    def teste_inicio_reserva_veiculo_e_congela_preco(self) -> None:
        veiculo = criar_veiculo()
        comprador = uuid4()
        venda = Venda.iniciar(veiculo=veiculo, comprador_id=comprador, agora=AGORA)
        assert venda.status is StatusVenda.AGUARDANDO_PAGAMENTO
        assert veiculo.status is StatusVeiculo.RESERVADO
        assert venda.preco == veiculo.preco
        assert venda.pertence_a(comprador)
        assert len(venda.codigo_pagamento) == 32

    def teste_conclusao_vende_veiculo(self) -> None:
        veiculo = criar_veiculo()
        venda = Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA)
        venda.concluir(veiculo, AGORA)
        assert venda.status is StatusVenda.CONCLUIDA
        assert venda.concluida_em == AGORA
        assert veiculo.status is StatusVeiculo.VENDIDO

    def teste_cancelamento_libera_veiculo(self) -> None:
        veiculo = criar_veiculo()
        venda = Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA)
        venda.cancelar(veiculo, "desistência", AGORA)
        assert venda.status is StatusVenda.CANCELADA
        assert venda.motivo_cancelamento == "desistência"
        assert veiculo.status is StatusVeiculo.DISPONIVEL

    def teste_venda_finalizada_nao_muda_mais(self) -> None:
        veiculo = criar_veiculo()
        venda = Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA)
        venda.concluir(veiculo, AGORA)
        with pytest.raises(TransicaoInvalida):
            venda.cancelar(veiculo, "tarde demais", AGORA)

    def teste_veiculo_vendido_nao_pode_ser_comprado(self) -> None:
        veiculo = criar_veiculo()
        Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA).concluir(veiculo, AGORA)
        with pytest.raises(VeiculoIndisponivel):
            Venda.iniciar(veiculo=veiculo, comprador_id=uuid4(), agora=AGORA)
