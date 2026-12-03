# Payments API

API REST de **transações de pagamento** integrada ao sandbox do gateway **Juntos Se Faz**.
Desenvolvida como desafio técnico de Back-end Júnior.

## Objetivo

Permitir que uma aplicação (loja virtual, marketplace, plataforma de serviços...) **crie e consulte pagamentos**,
mantendo o estado de cada transação consistente entre o nosso banco e o gateway, mesmo diante de falhas de rede,
reenvios de requisição e eventos de webhook duplicados ou fora de ordem.

## Tecnologias

| Camada | Escolha | Por quê |
|---|---|---|
| Linguagem / framework | Python 3.12 + **FastAPI** | Gera OpenAPI/Swagger UI automaticamente a partir dos schemas |
| Validação | Pydantic v2 | Contratos tipados de entrada e saída |
| Banco | **PostgreSQL 16** | `NUMERIC` para dinheiro, constraints `UNIQUE` para idempotência |
| ORM / migrations | SQLAlchemy 2 + Alembic | Schema versionado e reproduzível |
| HTTP client | httpx | Timeouts explícitos e tratamento de erros de transporte |
| Testes | pytest + respx | Gateway simulado, sem chamadas de rede reais |
| Infra | Docker + Docker Compose | Subir API + banco com um comando |

## Arquitetura

```# Payments API

API REST para gerenciamento de transações de pagamento, integrada ao ambiente de staging do gateway **Juntos Se Faz**.

Projeto desenvolvido como desafio técnico de Back-end Júnior.

## Objetivo

Permitir que aplicações, como lojas virtuais, marketplaces e plataformas de serviços, criem, consultem, sincronizem e cancelem pagamentos.

A API mantém o estado das transações consistente entre o banco de dados local e o gateway, tratando falhas de comunicação, requisições duplicadas e notificações de webhook fora de ordem.

## Tecnologias

| Camada         | Tecnologia              | Finalidade                                    |
| -------------- | ----------------------- | --------------------------------------------- |
| Linguagem      | Python                  | Desenvolvimento do backend                    |
| Framework      | FastAPI                 | Construção da API REST e documentação OpenAPI |
| Validação      | Pydantic                | Validação dos dados de entrada e saída        |
| Banco de dados | PostgreSQL 16           | Persistência das transações                   |
| ORM            | SQLAlchemy 2            | Mapeamento objeto-relacional                  |
| Migrations     | Alembic                 | Versionamento da estrutura do banco           |
| HTTP Client    | httpx                   | Comunicação com o gateway                     |
| Segurança      | API Key e HMAC-SHA256   | Autenticação e validação de webhooks          |
| Infraestrutura | Docker e Docker Compose | Containerização da aplicação e do banco       |

## Arquitetura

O projeto utiliza uma arquitetura organizada em camadas, separando responsabilidades de comunicação HTTP, regras de negócio, persistência e integração externa.

```text
Desafio/
├── app/
│   ├── core/
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   └── security.py
│   ├── db/
│   ├── domain/
│   │   └── status.py
│   ├── integrations/
│   │   └── gateway.py
│   ├── models/
│   ├── repositories/
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── alembic/
│   └── versions/
├── .env
├── .gitignore
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── requirements-dev.txt
```

### Responsabilidade das camadas

- **Core:** configurações, segurança, logs e tratamento de exceções.
- **Domain:** regras e estados do domínio de pagamentos.
- **Models:** entidades e mapeamento das tabelas do banco.
- **Schemas:** contratos de entrada e saída da API.
- **Repositories:** operações de acesso aos dados.
- **Services:** regras de negócio e orquestração dos pagamentos.
- **Integrations:** comunicação com o gateway Juntos Se Faz.
- **Routers:** endpoints HTTP e suas dependências.
- **DB:** conexão, sessão e configuração do banco.
- **Alembic:** controle das alterações do banco de dados.

O fluxo principal de dependências é:

`Router → Service → Repository / Gateway`

A integração utiliza o contrato `PaymentGateway` (Protocol), permitindo separar as regras de negócio da implementação concreta do gateway.

## Integração com Juntos Se Faz

**Gateway:** Juntos Se Faz — ambiente de staging.

Documentação: [https://www.juntosefaz.com.br/gateway/docs](https://www.juntosefaz.com.br/gateway/docs)

Base URL:

```text
https://www.juntosefaz.com.br/gateway/api/v1
```

Autenticação do gateway:

```http
Authorization: Bearer SEU_TOKEN
```

Endpoints utilizados:

| Método | Endpoint                | Finalidade          |
| ------ | ----------------------- | ------------------- |
| POST   | `/payments`             | Criar pagamento     |
| GET    | `/payments/{id}`        | Consultar pagamento |
| POST   | `/payments/{id}/cancel` | Cancelar pagamento  |

### Fluxo de pagamento

```text
Cliente
   |
   | POST /payments
   v
API FastAPI
   |
   | 1. Validação dos dados
   | 2. Registro local do pagamento
   v
PostgreSQL
   |
   | 3. Comunicação com o gateway
   v
Juntos Se Faz
   |
   | Retorno do pagamento
   v
API
   |
   | Atualização do status
   v
Cliente
```

O pagamento é registrado localmente antes da chamada ao gateway. Dessa forma, caso ocorra uma falha durante a integração, existe um registro local para análise e conciliação.

## Estados dos pagamentos

A aplicação utiliza uma máquina de estados para controlar as transições permitidas.

| Estado       | Descrição                             |
| ------------ | ------------------------------------- |
| `PENDING`    | Pagamento registrado localmente       |
| `PROCESSING` | Pagamento em processamento no gateway |
| `APPROVED`   | Pagamento aprovado                    |
| `DECLINED`   | Pagamento recusado                    |
| `FAILED`     | Falha no processamento                |
| `CANCELLED`  | Pagamento cancelado                   |
| `EXPIRED`    | Pagamento expirado                    |
| `REFUNDED`   | Pagamento estornado                   |

### Transições

```text
PENDING
   ├── PROCESSING
   ├── APPROVED
   ├── DECLINED
   └── FAILED

PROCESSING
   ├── APPROVED
   ├── DECLINED
   ├── FAILED
   ├── CANCELLED
   └── EXPIRED

APPROVED
   └── REFUNDED
```

Transições inválidas são bloqueadas pela máquina de estados.

Nos processos de sincronização e webhook, transições inválidas são ignoradas e registradas nos logs, evitando que notificações antigas alterem incorretamente o estado de uma transação.

### Mapeamento de status do gateway

| Status do gateway | Status interno |
| ----------------- | -------------- |
| `pending`         | `PROCESSING`   |
| `approved`        | `APPROVED`     |
| `captured`        | `APPROVED`     |
| `confirmed`       | `APPROVED`     |
| `declined`        | `DECLINED`     |
| `failed`          | `FAILED`       |
| `cancelled`       | `CANCELLED`    |
| `expired`         | `EXPIRED`      |
| `refunded`        | `REFUNDED`     |

Status desconhecidos são ignorados e registrados nos logs.

## Funcionalidades

### Criação de pagamentos

- Criação de pagamentos por Pix.
- Validação dos dados recebidos.
- Integração com o gateway.
- Armazenamento dos dados da transação.
- Controle de idempotência por meio do header `Idempotency-Key`.

### Consulta de pagamentos

- Consulta individual por identificador.
- Histórico de pagamentos.
- Filtros por status, método e período.
- Paginação dos resultados.

### Sincronização

Permite consultar o estado atual do pagamento no gateway e atualizar o registro local quando existe uma transição válida.

### Cancelamento

Permite solicitar o cancelamento de pagamentos que estejam em um estado compatível com a operação.

### Webhooks

O endpoint de webhook recebe notificações do gateway e:

- Valida a assinatura HMAC-SHA256.
- Identifica o pagamento pelo ID do gateway.
- Registra os eventos recebidos.
- Evita processamento duplicado por meio do `event_id`.
- Ignora eventos de pagamentos desconhecidos.
- Protege o estado contra notificações fora de ordem.

**Observação:** a documentação consultada do sandbox não define um contrato oficial de webhooks. Portanto, foi implementado um contrato próprio para esta aplicação, adaptável em `app/schemas/webhook.py`.

## Segurança

- Credenciais armazenadas em variáveis de ambiente.
- API Key exigida nos endpoints de pagamentos por meio do header `X-API-Key`.
- Validação HMAC-SHA256 para autenticação dos webhooks.
- Comparação segura da assinatura HMAC utilizando `hmac.compare_digest`.
- Segredos protegidos com `SecretStr`.
- Arquivo `.env` ignorado pelo Git.
- Respostas de erro sem exposição de tokens ou detalhes internos.
- Container executado com usuário sem privilégios administrativos.

## Tratamento de erros

A API utiliza respostas padronizadas:

```json
{
  "error": {
    "code": "gateway_error",
    "message": "O gateway retornou um erro inesperado.",
    "details": null
  }
}
```

Principais situações tratadas:

| Situação                                     | HTTP |
| -------------------------------------------- | ---: |
| Dados inválidos                              |  422 |
| Autenticação inválida                        |  401 |
| Pagamento não encontrado                     |  404 |
| Conflito de idempotência                     |  409 |
| Erro de integração                           |  502 |
| Gateway indisponível / limite de requisições |  503 |
| Timeout do gateway                           |  504 |

## Como executar

### Pré-requisitos

- Docker Desktop e Docker Compose.
- Conta no gateway Juntos Se Faz para obter o token de staging.

### 1. Configurar as credenciais

Crie uma conta em:

[https://www.juntosefaz.com.br/gateway/conta](https://www.juntosefaz.com.br/gateway/conta)

Obtenha o token de staging no painel do gateway.

Na raiz do projeto, crie um arquivo `.env` com as seguintes variáveis:

```env
ENVIRONMENT=development
LOG_LEVEL=INFO

DATABASE_URL=postgresql+psycopg://payments:payments@localhost:5432/payments

POSTGRES_USER=payments
POSTGRES_PASSWORD=payments
POSTGRES_DB=payments

API_KEY=gere_uma_chave_segura
GATEWAY_BASE_URL=https://www.juntosefaz.com.br/gateway/api/v1
GATEWAY_TOKEN=seu_token_de_staging
GATEWAY_TIMEOUT_SECONDS=10
WEBHOOK_SECRET=gere_outro_segredo_seguro
```

Para gerar valores seguros para `API_KEY` e `WEBHOOK_SECRET`, execute duas vezes:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Utilize valores diferentes para cada variável.

**Nunca compartilhe ou versione o arquivo `.env`.**

### 2. Executar com Docker Compose

Na raiz do projeto, execute:

```powershell
docker compose up --build -d
```

O Docker Compose irá:

1. Criar o container do PostgreSQL.
2. Aguardar a disponibilidade do banco.
3. Construir a imagem da API.
4. Executar as migrations do Alembic.
5. Iniciar o servidor FastAPI.

A API ficará disponível em:

```text
http://localhost:8000
```

Para verificar os containers:

```powershell
docker compose ps
```

Para visualizar os logs:

```powershell
docker compose logs -f api
```

Para encerrar os serviços:

```powershell
docker compose down
```

### 3. Executar localmente (opcional)

Caso prefira executar a API fora do Docker, mantenha o PostgreSQL em execução e utilize uma URL de banco com `localhost`.

Crie um ambiente virtual:

```powershell
python -m venv .venv
```

Ative o ambiente:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instale as dependências:

```powershell
pip install -r requirements.txt
```

Execute as migrations:

```powershell
alembic upgrade head
```

Inicie a aplicação:

```powershell
uvicorn app.main:app --reload
```

## Documentação da API

Com a aplicação em execução:

| Recurso      | URL                                                                      |
| ------------ | ------------------------------------------------------------------------ |
| Swagger UI   | [http://localhost:8000/docs](http://localhost:8000/docs)                 |
| ReDoc        | [http://localhost:8000/redoc](http://localhost:8000/redoc)               |
| OpenAPI JSON | [http://localhost:8000/openapi.json](http://localhost:8000/openapi.json) |
| Health Check | [http://localhost:8000/health](http://localhost:8000/health)             |

Para testar os endpoints pelo Swagger:

1. Acesse `/docs`.
2. Clique em **Authorize**.
3. Informe sua API Key.
4. Selecione o endpoint desejado.
5. Clique em **Try it out** e execute a requisição.

## Endpoints disponíveis

| Método | Rota                            | Descrição                                 |
| ------ | ------------------------------- | ----------------------------------------- |
| POST   | `/payments`                     | Criar pagamento                           |
| GET    | `/payments`                     | Listar pagamentos com filtros e paginação |
| GET    | `/payments/{payment_id}`        | Consultar pagamento                       |
| POST   | `/payments/{payment_id}/sync`   | Sincronizar pagamento com o gateway       |
| POST   | `/payments/{payment_id}/cancel` | Cancelar pagamento                        |
| POST   | `/webhooks/juntosefaz`          | Receber notificações do gateway           |
| GET    | `/health`                       | Verificar saúde da API e do banco         |

Os endpoints de pagamento exigem o header `X-API-Key`. O webhook utiliza autenticação própria por assinatura HMAC.

## Exemplos de requisição

### Criar pagamento

```json
{
  "amount": 149.90,
  "currency": "BRL",
  "method": "pix",
  "description": "Pedido #1042",
  "customer_name": "Maria Silva",
  "customer_email": "maria@example.com"
}
```

Header opcional:

```http
Idempotency-Key: pedido-1042
```

### Consultar pagamento

```http
GET /payments/{payment_id}
```

### Cancelar pagamento

```json
{
  "reason": "Cliente desistiu da compra"
}
```

### Webhook

Contrato adotado pela aplicação:

```json
{
  "event_id": "evt_20261203_0001",
  "type": "payment.updated",
  "data": {
    "id": "payments_0123456789abcdef",
    "status": "approved"
  }
}
```

Header de autenticação:

```http
X-Signature: sha256=HMAC_SHA256_DO_CORPO
```

A assinatura é calculada sobre o corpo bruto da requisição utilizando o segredo configurado em `WEBHOOK_SECRET`.

## Testes e validações realizadas

Durante o desenvolvimento, foram realizados testes manuais utilizando Swagger UI e scripts Python.

Os cenários verificados incluem:

| Cenário                                      | Resultado observado |
| -------------------------------------------- | ------------------- |
| Health check da aplicação                    | HTTP 200            |
| Conexão com PostgreSQL                       | Funcionando         |
| Criação de pagamento no sandbox              | Sucesso             |
| Sincronização de pagamento                   | Sucesso             |
| Cancelamento de pagamento                    | Sucesso             |
| Reenvio de pagamento com mesma chave e dados | Mesmo ID retornado  |
| Reutilização da chave com dados diferentes   | HTTP 409            |
| Webhook com assinatura válida                | Evento processado   |
| Reenvio de webhook duplicado                 | `duplicate`         |
| Evento fora de ordem                         | `ignored`           |
| Assinatura inválida                          | HTTP 401            |
| Webhook de pagamento inexistente             | `ignored`           |

**Importante:** os testes realizados até o momento foram manuais. O projeto ainda não possui uma suíte automatizada com pytest.

## Limitações do ambiente de staging

O ambiente de staging do Juntos Se Faz possui comportamento simulado.

Durante os testes, foram observadas respostas com status `pending` e códigos Pix identificados como simulados e não pagáveis.

O campo opcional `sandbox_simulate_status` foi implementado para permitir a simulação de diferentes resultados, conforme o comportamento aceito pelo gateway.

A sincronização respeita a máquina de estados da aplicação, impedindo regressões de pagamentos já finalizados.

## Uso de Inteligência Artificial

Ferramentas de IA foram utilizadas como apoio durante o desenvolvimento e a revisão do projeto.

As atividades realizadas com esse auxílio incluíram:

- Planejamento da arquitetura e organização das camadas.
- Apoio na implementação de modelos, serviços e rotas.
- Desenvolvimento da integração com o gateway.
- Revisão de código e correção de erros.
- Apoio na elaboração da documentação.
- Orientação na execução e validação dos fluxos da API.

As ferramentas utilizadas incluíram Claude (Anthropic) e ChatGPT (OpenAI).

O desenvolvimento também envolveu análise manual do código, execução da aplicação, investigação de erros e validação dos comportamentos observados.

## Melhorias futuraspod

Algumas melhorias que podem ser implementadas em versões futuras:

- Criar uma suíte automatizada de testes com pytest.
- Implementar testes de integração com o gateway simulado.
- Criar um processo automático de conciliação de pagamentos pendentes.
- Implementar endpoint de estorno.
- Adicionar rate limiting.
- Melhorar o gerenciamento e a rotação de chaves de API.
- Implementar monitoramento e métricas da aplicação.

## Hospedagem

O projeto é executado localmente utilizando Docker Compose. Não possui deploy em ambiente de produção.

app/
├── main.py              # criação do app, middlewares, handlers de erro, OpenAPI
├── core/                # config (env vars), logs JSON, segurança (API key / HMAC), exceções
├── routers/             # camada HTTP: parse, status codes e documentação dos endpoints
├── schemas/             # contratos Pydantic (request/response)
├── services/            # regras de negócio (criação, sync, cancelamento, webhook)
├── domain/status.py     # estados de pagamento + máquina de estados + mapeamento do gateway
├── integrations/        # cliente do Juntos Se Faz (isolado atrás de um Protocol)
├── repositories/        # acesso a dados
├── models/              # entidades SQLAlchemy
└── db/                  # engine/sessão
alembic/                 # migrations
tests/                   # suíte automatizada
```

Fluxo de dependência: `router → service → (repository, gateway client)`. O serviço depende do `Protocol`
`PaymentGateway`, não do cliente concreto, então trocar de gateway ou mockar nos testes não exige tocar nas regras.

## Integração escolhida: **Juntos Se Faz (staging)**

Documentação: <https://www.juntosefaz.com.br/gateway/docs> · Base URL: `https://www.juntosefaz.com.br/gateway/api/v1`

Endpoints do gateway utilizados: `POST /payments`, `GET /payments/:id`, `POST /payments/:id/cancel`
(autenticação `Authorization: Bearer <token>`).

### Fluxo de pagamento

```
Cliente ──POST /payments──► API ──1. valida e grava (PENDING)──► PostgreSQL
                             │
                             ├──2. POST /payments no gateway (reference = ID local)
                             │       ├─ ok  → status do gateway define o estado local
                             │       └─ erro/timeout → FAILED + resposta 502/503/504
                             ▼
                        201 Created (PROCESSING | APPROVED | DECLINED | FAILED)

Gateway ──POST /webhooks/juntosefaz (HMAC)──► API ──► atualiza o status (idempotente)
Cliente ──POST /payments/{id}/sync──────────► API ──► consulta o gateway e reconcilia
Cliente ──POST /payments/{id}/cancel────────► API ──► cancela no gateway (só PROCESSING)
```

O pagamento é **gravado antes** de chamar o gateway: se o processo cair no meio, existe um registro local para conciliação.

### Estados e transições

```
PENDING ──► PROCESSING ──► APPROVED ──► REFUNDED
   │            ├────────► DECLINED
   │            ├────────► FAILED
   │            ├────────► CANCELLED
   │            └────────► EXPIRED
   └──► APPROVED | DECLINED | FAILED   (quando o gateway já responde com o desfecho)
```

Estados terminais: `DECLINED`, `FAILED`, `CANCELLED`, `EXPIRED`, `REFUNDED`. Transições inválidas nunca são aplicadas:
via API retornam `409`; via webhook/sync são ignoradas e logadas (eventos atrasados não corrompem o estado).

### Mapeamento de status do gateway

| Gateway | Interno |
|---|---|
| `pending` | `PROCESSING` |
| `approved`, `captured`, `confirmed` | `APPROVED` |
| `declined` | `DECLINED` |
| `failed` | `FAILED` |
| `cancelled` | `CANCELLED` |
| `expired` | `EXPIRED` |
| `refunded` | `REFUNDED` |
| qualquer outro | ignorado (log de aviso) |

### Tratamento de erros de integração

| Situação no gateway | Resposta da nossa API |
|---|---|
| Timeout | `504 gateway_timeout` |
| Falha de conexão, 5xx, 401 (token inválido), 422, JSON inválido | `502 gateway_error` |
| 429 (rate limit) | `503 gateway_unavailable` (repassa `Retry-After`) |

Nos erros de criação o pagamento fica `FAILED` e o `payment_id` vem em `error.details`. Detalhes internos
(token, stack traces) nunca são devolvidos ao cliente.

### Limitações do sandbox (importante para quem avaliar)

- O staging do Juntos Se Faz é **simulado e sem persistência**: `GET /payments/:id` sempre devolve `pending`.
  Por isso `POST /payments/{id}/sync` **nunca regride** um pagamento já finalizado (a máquina de estados bloqueia).
- Para testar desfechos, a API aceita o campo opcional `sandbox_simulate_status` (`pending`, `approved`, `declined`,
  `failed`), repassado ao campo `status` aceito pelo gateway.
- A documentação do sandbox **não define o formato dos webhooks**. O contrato adotado está descrito em
  [Webhook](#webhook) e é facilmente adaptável (`app/schemas/webhook.py`).

## Como executar

### Pré-requisitos
Docker e Docker Compose **ou** Python 3.12+ e um PostgreSQL.

### 1. Credenciais do gateway
Crie uma conta em <https://www.juntosefaz.com.br/gateway/conta> e copie o **token de staging**.

### 2. Variáveis de ambiente
```bash
cp .env.example .env
# edite .env: GATEWAY_TOKEN, API_KEY e WEBHOOK_SECRET
python -c "import secrets; print(secrets.token_urlsafe(32))"   # gera API_KEY / WEBHOOK_SECRET
```

| Variável | Descrição |
|---|---|
| `DATABASE_URL` | URL SQLAlchemy do PostgreSQL (`postgresql+psycopg://user:pass@host:5432/db`) |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Usadas pelo Compose para criar o banco |
| `API_KEY` | Chave exigida no header `X-API-Key` dos endpoints `/payments` |
| `GATEWAY_BASE_URL` | URL base do gateway (padrão: staging do Juntos Se Faz) |
| `GATEWAY_TOKEN` | Token Bearer de staging |
| `GATEWAY_TIMEOUT_SECONDS` | Timeout das chamadas ao gateway (padrão `10`) |
| `WEBHOOK_SECRET` | Segredo da assinatura HMAC dos webhooks |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`... |

O arquivo `.env` está no `.gitignore`; nenhum segredo é versionado.

### 3a. Docker Compose (recomendado)
```bash
docker compose up --build
```
Sobe PostgreSQL e API; as migrations rodam automaticamente na inicialização. API em <http://localhost:8000>.

### 3b. Local (sem Docker para a API)
```bash
docker compose up -d db                      # só o PostgreSQL (ou use um Postgres seu)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head                         # cria as tabelas
uvicorn app.main:app --reload
```

## Swagger / OpenAPI

| | URL |
|---|---|
| **Swagger UI** | <http://localhost:8000/docs> |
| ReDoc | <http://localhost:8000/redoc> |
| OpenAPI JSON | <http://localhost:8000/openapi.json> |

Para testar pelo Swagger UI: abra `/docs` → **Authorize** → informe o valor de `API_KEY` → use **Try it out** em
qualquer endpoint (todos têm exemplos de requisição/resposta e os códigos de status documentados).

## Endpoints

| Método | Rota | Descrição | Status |
|---|---|---|---|
| `POST` | `/payments` | Cria pagamento (header opcional `Idempotency-Key`) | 201, 200 (replay), 401, 409, 422, 502, 503, 504 |
| `GET` | `/payments` | Histórico paginado com filtros `status`, `method`, `created_from`, `created_to`, `page`, `page_size` | 200, 401, 422 |
| `GET` | `/payments/{id}` | Consulta um pagamento | 200, 401, 404 |
| `POST` | `/payments/{id}/sync` | Reconcilia o status com o gateway | 200, 401, 404, 409, 502, 503, 504 |
| `POST` | `/payments/{id}/cancel` | Cancela um pagamento `PROCESSING` | 200, 401, 404, 409, 502, 503, 504 |
| `POST` | `/webhooks/juntosefaz` | Recebe eventos do gateway | 200, 401, 422 |
| `GET` | `/health` | Saúde da API e do banco | 200, 503 |

Erros seguem sempre o formato `{"error": {"code": "...", "message": "...", "details": ...}}`.

### Exemplos com cURL

```bash
# Criar pagamento (Pix) com chave de idempotência
curl -X POST http://localhost:8000/payments \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" -H "Idempotency-Key: pedido-1042" \
  -d '{"amount": 149.90, "method": "pix", "customer_name": "Maria Silva", "customer_email": "maria@example.com"}'

# Simular recusa no sandbox
curl -X POST http://localhost:8000/payments -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"amount": 50, "method": "pix", "sandbox_simulate_status": "declined"}'

# Histórico com filtros
curl "http://localhost:8000/payments?status=APPROVED&created_from=2026-12-01T00:00:00Z&page_size=10" -H "X-API-Key: $API_KEY"

# Cancelar
curl -X POST http://localhost:8000/payments/<id>/cancel -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" -d '{"reason": "Cliente desistiu"}'
```

### Webhook

Contrato adotado (o corpo é validado e o `event_id` é a chave de idempotência):

```json
{ "event_id": "evt_1", "type": "payment.updated", "data": { "id": "<gateway_payment_id>", "status": "approved" } }
```

Autenticação: header `X-Signature: sha256=<HMAC-SHA256 do corpo bruto com WEBHOOK_SECRET>`.

```bash
BODY='{"event_id":"evt_1","type":"payment.updated","data":{"id":"payments_xxx","status":"approved"}}'
SIG=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" | sed 's/^.* //')
curl -X POST http://localhost:8000/webhooks/juntosefaz \
  -H "Content-Type: application/json" -H "X-Signature: sha256=$SIG" -d "$BODY"
```

- **Idempotência:** `event_id` possui constraint `UNIQUE`; reenvios retornam `200 {"status":"duplicate"}`.
- O evento e a atualização do pagamento são confirmados na **mesma transação**: se algo falhar, nada é gravado e o gateway pode reenviar.
- Eventos de pagamento desconhecido ou de tipo irrelevante retornam `200 ignored` (evita retentativas infinitas).

## Segurança

- Credenciais apenas em variáveis de ambiente (`SecretStr`, nunca logadas nem retornadas); `.env` ignorado pelo Git.
- API key comparada com `hmac.compare_digest` (resistente a timing attacks); webhooks com assinatura HMAC-SHA256.
- Validação estrita de entrada (`extra="forbid"`, valor `> 0` com até 2 casas decimais, e-mail, enums).
- Dinheiro armazenado como `NUMERIC(12,2)`/`Decimal`, nunca `float` no banco.
- Container executa como usuário sem privilégios; respostas de erro 500 não expõem detalhes internos.
- Logs estruturados em JSON com `request_id` (também devolvido no header `X-Request-ID`).

## Testes

```bash
pip install -r requirements-dev.txt
pytest
```

72 testes, sem rede e sem necessidade de `.env` (usam SQLite em memória e o gateway simulado com `respx`).
Cobrem: transições de estado, validação de entrada, autenticação, idempotência, filtros/paginação, cancelamento,
sincronização e todos os cenários de erro do gateway (timeout, 5xx, 401, 429, resposta inválida), além de webhooks
(assinatura inválida, duplicado, fora de ordem, pagamento desconhecido).

## Uso de Inteligência Artificial

**Ferramenta:** Claude (Anthropic), via chat.

**Etapas em que foi empregada**
- Planejamento: escolha da stack, desenho das camadas, endpoints e máquina de estados.
- Leitura da documentação do sandbox do Juntos Se Faz para definir o contrato da integração.
- Geração do código da aplicação (modelos, schemas, serviços, cliente do gateway, routers), da migration, do
  Dockerfile/Compose, dos testes e deste README.

**Trechos desenvolvidos com auxílio de IA:** praticamente todo o projeto foi gerado com IA a partir do enunciado do
desafio; a finalidade foi acelerar a implementação dentro do prazo.

**Como o código foi revisado, validado e testado**
- Suíte automatizada com 72 testes (`pytest`).
- *Mutation check* manual: desativei de propósito a máquina de estados, a validação de assinatura e a
  idempotência do webhook e confirmei que os testes falham.
- A migration foi comparada com os modelos via `alembic.autogenerate.compare_metadata` (sem diferenças) e
  executada (`upgrade`/`downgrade`) em **PostgreSQL real**, junto com o fluxo criar → replay idempotente →
  webhook → consulta → filtros → health.
- Servidor iniciado com `uvicorn` e endpoints exercitados via cURL.
- Revisão pessoal: **[PREENCHA: descreva o que você leu/entendeu/alterou por conta própria]**.

> Limite da validação: a integração foi testada contra um gateway **simulado** (`respx`) seguindo a documentação.
> A chamada real ao sandbox exige o token pessoal de staging e deve ser feita por quem for executar o projeto.

## Hospedagem

Não há deploy hospedado; a execução é local via Docker Compose.

## Decisões e melhorias futuras

- Sem retentativas automáticas em `POST /payments`: sem idempotência garantida no gateway, repetir poderia cobrar duas vezes.
- Um job de conciliação periódica (`sync` de pagamentos `PROCESSING` antigos) cobriria webhooks perdidos.
- Estorno (`REFUNDED`) está modelado na máquina de estados, mas ainda não possui endpoint.
- Rate limiting e rotação de API keys por cliente.