"""Casos de uso do catálogo de veículos."""

from uuid import UUID

from vendas.aplicacao.dtos import (
    AtualizacaoVeiculoEntrada,
    CadastroVeiculoEntrada,
    Pagina,
    VeiculoSaida,
)
from vendas.aplicacao.portas import Relogio, UnidadeDeTrabalho
from vendas.dominio.erros import VeiculoNaoEncontrado
from vendas.dominio.veiculo import StatusVeiculo, Veiculo


class CadastrarVeiculo:
    """Cadastra um veículo para venda. O veículo já nasce disponível."""

    def __init__(self, uow: UnidadeDeTrabalho, relogio: Relogio) -> None:
        self._uow = uow
        self._relogio = relogio

    def executar(self, dados: CadastroVeiculoEntrada) -> VeiculoSaida:
        veiculo = Veiculo.criar(
            marca=dados.marca,
            modelo=dados.modelo,
            ano=dados.ano,
            cor=dados.cor,
            preco=dados.preco,
            agora=self._relogio.agora(),
        )
        with self._uow as uow:
            uow.veiculos.adicionar(veiculo)
            uow.confirmar()
        return VeiculoSaida.de_entidade(veiculo)


class AtualizarVeiculo:
    """Edita os dados de um veículo. Só é permitido enquanto ele estiver disponível."""

    def __init__(self, uow: UnidadeDeTrabalho, relogio: Relogio) -> None:
        self._uow = uow
        self._relogio = relogio

    def executar(self, veiculo_id: UUID, dados: AtualizacaoVeiculoEntrada) -> VeiculoSaida:
        with self._uow as uow:
            veiculo = uow.veiculos.obter(veiculo_id)
            if veiculo is None:
                raise VeiculoNaoEncontrado()
            veiculo.atualizar(
                agora=self._relogio.agora(),
                marca=dados.marca,
                modelo=dados.modelo,
                ano=dados.ano,
                cor=dados.cor,
                preco=dados.preco,
            )
            uow.veiculos.salvar(veiculo)
            uow.confirmar()
        return VeiculoSaida.de_entidade(veiculo)


class ObterVeiculo:
    def __init__(self, uow: UnidadeDeTrabalho) -> None:
        self._uow = uow

    def executar(self, veiculo_id: UUID) -> VeiculoSaida:
        with self._uow as uow:
            veiculo = uow.veiculos.obter(veiculo_id)
        if veiculo is None:
            raise VeiculoNaoEncontrado()
        return VeiculoSaida.de_entidade(veiculo)


class ListarVeiculosPorStatus:
    """Lista veículos de um status, sempre do mais barato para o mais caro."""

    def __init__(self, uow: UnidadeDeTrabalho) -> None:
        self._uow = uow

    def executar(
        self, status: StatusVeiculo, limite: int, deslocamento: int
    ) -> Pagina[VeiculoSaida]:
        with self._uow as uow:
            veiculos, total = uow.veiculos.listar_por_status(status, limite, deslocamento)
        return Pagina(
            itens=[VeiculoSaida.de_entidade(v) for v in veiculos],
            total=total,
            limite=limite,
            deslocamento=deslocamento,
        )
