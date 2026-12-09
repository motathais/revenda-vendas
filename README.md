# Revenda de Veículos | Serviço de Vendas

Microsserviço responsável pelo **catálogo de veículos e pelas vendas** da plataforma de revenda. Permite cadastrar e editar veículos, listar os veículos à venda e os vendidos (do mais barato para o mais caro) e realizar a compra por compradores previamente cadastrados, incluindo a efetivação da compra quando o pagamento é confirmado.

Este repositório faz parte de uma solução com três repositórios independentes.

| Repositório | Responsabilidade |
|---|---|
| [revenda-identidade](https://github.com/motathais/revenda-identidade) | Cadastro, login e emissão de tokens |
| **revenda-vendas** | Veículos, compras e efetivação |
| [revenda-plataforma](https://github.com/motathais/revenda-plataforma) | Ponto de entrada, ambiente completo, teste ponta a ponta e documentação geral |

## O que é

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| POST | `/veiculos` | ADMINISTRADOR | Cadastra veículo (marca, modelo, ano, cor, preço) |
| PATCH | `/veiculos/{id}` | ADMINISTRADOR | Edita dados do veículo (somente se estiver disponível) |
| GET | `/veiculos/{id}` | público | Detalha um veículo |
| GET | `/veiculos/disponiveis` | público | Veículos à venda, do mais barato para o mais caro |
| GET | `/veiculos/vendidos` | público | Veículos vendidos, do mais barato para o mais caro |
| POST | `/compras` | comprador | Inicia a compra e reserva o veículo |
| GET | `/compras` | autenticado | Compras do comprador (ADMINISTRADOR vê todas) |
| GET | `/compras/{id}` | dono ou ADMINISTRADOR | Detalha uma compra |
| POST | `/compras/{id}/cancelar` | dono ou ADMINISTRADOR | Cancela compra pendente e libera o veículo |
| POST | `/webhooks/pagamentos` | assinatura HMAC | Pagamento aprovado efetiva a compra; recusado cancela |
| GET | `/saude/vivo` e `/saude/pronto` | público | Saúde do processo e do banco |

A documentação (Swagger) fica em `/docs`. As listagens aceitam `limite` (1 a 100, padrão 20) e `deslocamento`. Valores monetários possuem formato de texto e duas casas decimais (`"98990.00"`), evitando erros de arredondamento.

Este serviço **não guarda dados pessoais**. Ele conhece o comprador apenas pelo identificador (`sub`) presente no token emitido pelo serviço de identidade.

## Como foi implementado

* **Estado do veículo** (`DISPONIVEL`, `RESERVADO`, `VENDIDO`). É o que separa as duas listagens e impede vender o mesmo carro duas vezes.
* **Compra em duas etapas.** `POST /compras` reserva o veículo e cria a venda em `AGUARDANDO_PAGAMENTO`, com um `codigo_pagamento`. O meio de pagamento confirma em `POST /webhooks/pagamentos`. Aprovado leva a venda para `CONCLUIDA` e o veículo para `VENDIDO`. Recusado leva a venda para `CANCELADA` e o veículo de volta para `DISPONIVEL`.
* **Preço congelado na venda**, para que editar o veículo depois não altere o histórico.
* **Veículo reservado ou vendido não pode ser editado.**
* **Concorrência.** Dois compradores tentando o mesmo carro ao mesmo tempo resultam em uma compra aceita e outra recusada com 409. Isso é garantido por controle de versão otimista na aplicação e por um índice único parcial no banco (uma venda ativa por veículo).
* **Webhook seguro e idempotente.** A notificação é assinada com HMAC-SHA256 sobre `instante.corpo`, com tolerância de 5 minutos, e reenvios da mesma notificação não geram efeito duplicado.

### Autenticação

O serviço valida os tokens JWT (RS256) buscando a chave pública no endpoint JWKS do serviço de identidade, com cache de 5 minutos. São conferidos assinatura, emissor, audiência e validade. Se o serviço de identidade estiver fora do ar e a chave ainda não estiver em cache, a resposta é 503, e não 401, para não confundir falha de infraestrutura com credencial inválida.

### Arquitetura

O código segue Clean Architecture, com as dependências sempre apontando para o domínio.

```
src/vendas/
├── dominio/            Entidades Veiculo e Venda, ciclos de vida e erros de negócio
├── aplicacao/          Casos de uso (veículos e compras) e portas (UnidadeDeTrabalho, VerificadorToken, Relogio)
├── adaptadores/
│   ├── http/           FastAPI: rotas, esquemas, erros, autorização e assinatura do webhook
│   ├── persistencia/   SQLAlchemy: modelos, repositórios com versão, unidade de trabalho
│   └── autenticacao/   Validação de JWT via JWKS
├── infraestrutura/     Configuração e raiz de composição
└── principal.py        Criação da aplicação
```

Toda transição da compra altera também o veículo, dentro da mesma transação de banco. Nunca existe uma compra concluída com o carro ainda disponível.

### Tecnologias

Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, PyJWT, pytest e ruff. A imagem Docker é construída em dois estágios e roda com usuário sem privilégios.

### Configuração

| Variável | Padrão | Descrição |
|---|---|---|
| `AMBIENTE` | `desenvolvimento` | `desenvolvimento`, `teste` ou `producao` |
| `URL_BANCO` | `sqlite:///./vendas.db` | Conexão com o banco |
| `URL_JWKS_IDENTIDADE` | `http://localhost:8001/identidade/.well-known/jwks.json` | Endpoint de chaves do serviço de identidade |
| `EMISSOR_IDENTIDADE` / `AUDIENCIA_IDENTIDADE` | `revenda-identidade` / `revenda-api` | Emissor e audiência esperados |
| `SEGREDO_WEBHOOK_PAGAMENTO` | `segredo-webhook-desenvolvimento` | Segredo do HMAC. Obrigatório definir em produção |
| `TOLERANCIA_WEBHOOK_SEGUNDOS` | `300` | Janela aceita para o instante do webhook |

## Como usar localmente

### Só este serviço

```bash
python3 -m venv .venv && source .venv/bin/activate
make instalar
make executar    # aplica as migrações em SQLite e sobe em http://localhost:8002
```

Abra http://localhost:8002/docs. As rotas públicas funcionam sozinhas. Para as rotas autenticadas, o serviço de identidade precisa estar rodando em `http://localhost:8001` (`make executar` no repositório dele).

### A plataforma completa

Para subir este serviço junto com o serviço de identidade, os bancos e o ponto de entrada, clone os três repositórios lado a lado e siga o README do [revenda-plataforma](https://github.com/motathais/revenda-plataforma).

```
revenda/
├── revenda-identidade/
├── revenda-vendas/
└── revenda-plataforma/
```

## Como testar

```bash
make verificar   # ruff (estilo e formatação)
make testar      # 62 testes unitários e de integração, com cobertura
```

* Os **testes unitários** cobrem as entidades e seus ciclos de vida, os casos de uso, a validação de JWT e a assinatura do webhook.
* Os **testes de integração** sobem a aplicação FastAPI completa com banco SQLite em memória e validação real de JWT RS256. Eles exercitam o fluxo de venda, permissões, ordenação, paginação, edição, cancelamento, webhook e concorrência no banco.
* O **fluxo ponta a ponta** com o serviço de identidade fica no repositório da plataforma e roda automaticamente no CI deste repositório.

Para efetivar uma compra manualmente com a plataforma no ar, use o simulador do meio de pagamento do repositório da plataforma.

```bash
python3 ../revenda-plataforma/scripts/simular_pagamento.py <codigo_pagamento> aprovado
```

## CI/CD e Pull Requests

Toda mudança entra por Pull Request. A `main` é protegida e só aceita merge com os checks verdes e uma revisão aprovada.

| Workflow | Quando roda | O que faz |
|---|---|---|
| `ci.yml` | Em cada Pull Request | Qualidade e testes com cobertura mínima de 85%, migrações em PostgreSQL real, build e verificação de saúde da imagem, teste ponta a ponta da plataforma com docker compose e implantação completa em Kubernetes (kind) seguida do teste ponta a ponta no cluster |
| `cd.yml` | No merge para a `main` | Reexecuta o CI, publica a imagem em `ghcr.io/<dono>/revenda-vendas` com a tag do commit, aplica o Secret e os manifests deste serviço no cluster de produção e roda o teste ponta a ponta no endereço público |

Os dois últimos jobs do CI baixam o serviço de identidade e o repositório da plataforma. Assim, uma mudança aqui que quebre a integração é barrada no próprio PR. 

### Kubernetes

Os manifests em `implantacao/k8s` criam o namespace `revenda-vendas`, o banco (StatefulSet com volume persistente), o serviço e as NetworkPolicies. O banco somente aceita conexões do próprio serviço, e o serviço só aceita tráfego do ponto de entrada. O ambiente `kind` serve para o ambiente local e para o CI. O ambiente `producao` usa a imagem do GHCR e adiciona escala automática por CPU.

## Estrutura do repositório

```
.
├── src/vendas/                     Código do serviço
├── testes/                         Testes unitários e de integração
├── migracoes/                      Migrações do banco (Alembic)
├── implantacao/k8s/                Manifests Kubernetes (base e ambientes kind e producao)
├── scripts/criar-segredos-k8s.sh   Criação do Secret fora do repositório
├── .github/                        CI, CD, template de PR, CODEOWNERS e Dependabot
├── Dockerfile
├── Makefile
└── pyproject.toml
```
