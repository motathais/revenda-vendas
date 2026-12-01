# Atalhos do serviço de vendas. Rode "make ajuda" para ver a lista.
PYTHON ?= python3

.DEFAULT_GOAL := ajuda
.PHONY: ajuda instalar verificar formatar testar executar imagem

ajuda: ## Lista os comandos disponíveis
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

instalar: ## Instala as dependências de desenvolvimento
	$(PYTHON) -m pip install -e ".[dev]"

verificar: ## Verifica estilo e problemas comuns (ruff)
	ruff check . && ruff format --check .

formatar: ## Formata o código
	ruff format . && ruff check --fix .

testar: ## Roda os testes unitários e de integração com cobertura
	$(PYTHON) -m pytest --cov

executar: ## Sobe só este serviço em modo desenvolvimento (SQLite local, porta 8002)
	alembic upgrade head
	URL_JWKS_IDENTIDADE=http://localhost:8001/identidade/.well-known/jwks.json uvicorn --factory vendas.principal:criar_app --app-dir src --reload --port 8002

imagem: ## Constrói a imagem Docker local (revenda/vendas:local)
	docker build -t revenda/vendas:local .
