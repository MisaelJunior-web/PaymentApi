# Payments API

**Desenvolvido por Misael Souza Braga Junior**

API REST desenvolvida em Python com FastAPI para gerenciamento de transações de pagamento, integrada ao ambiente de staging do gateway **Juntos Se Faz**.

Projeto desenvolvido como desafio técnico de Back-end Júnior.

## 1. Objetivo do projeto

Desenvolver uma API de pagamentos capaz de gerenciar o ciclo de vida das transações, mantendo a consistência entre o banco de dados local e o gateway externo.

A aplicação permite criar, consultar, sincronizar e cancelar pagamentos, além de processar notificações por webhooks.

O projeto busca aplicar boas práticas de desenvolvimento Back-end, organização em camadas, segurança, tratamento de erros, integração com serviços externos e confiabilidade no processamento de pagamentos.

## 2. Tecnologias utilizadas

| Camada | Tecnologia | Finalidade |
|---|---|---|
| Linguagem | Python 3.11 | Desenvolvimento do backend |
| Framework | FastAPI | Construção da API REST |
| Validação | Pydantic | Validação dos dados de entrada e saída |
| Banco de dados | PostgreSQL 16 | Persistência das transações |
| ORM | SQLAlchemy 2 | Mapeamento objeto-relacional |
| Migrations | Alembic | Versionamento da estrutura do banco |
| HTTP Client | httpx | Comunicação com o gateway |
| Segurança | API Key e HMAC-SHA256 | Autenticação e validação de webhooks |
| Infraestrutura | Docker e Docker Compose | Containerização da aplicação e do banco |

## 3. Arquitetura

O projeto utiliza uma arquitetura organizada em camadas, separando as responsabilidades de comunicação HTTP, regras de negócio, persistência de dados e integração externa.

### Estrutura de pastas

```text
Desafio/
├── alembic/
│   ├── versions/
│   └── env.py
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
├── .env.example
├── .gitignore
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── gerar_assinatura.py
├── requirements.txt
└── requirements-dev.txt
```

### Responsabilidade das camadas

- **Core:** configurações, segurança, logs e tratamento de exceções.
- **Domain:** estados e regras do domínio de pagamentos.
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

A integração com o gateway é isolada da lógica de negócio, facilitando a manutenção e possíveis adaptações futuras.

## 4. Integração com Juntos Se Faz

**Gateway escolhido:** Juntos Se Faz — ambiente de staging.

Documentação: https://www.juntosefaz.com.br/gateway/docs

Base URL:

```text
https://www.juntosefaz.com.br/gateway/api/v1
```

A comunicação com o gateway utiliza autenticação Bearer Token.

```http
Authorization: Bearer SEU_TOKEN
```

### Endpoints utilizados no gateway

| Método | Endpoint | Finalidade |
|---|---|---|
| POST | `/payments` | Criar pagamento |
| GET | `/payments/{id}` | Consultar pagamento |
| POST | `/payments/{id}/cancel` | Cancelar pagamento |

### Fluxo de pagamento

1. O cliente envia uma solicitação de pagamento para a API.
2. A API valida os dados recebidos.
3. O pagamento é registrado no PostgreSQL.
4. A aplicação realiza a comunicação com o gateway.
5. O retorno do gateway é processado e o status local é atualizado.
6. O cliente recebe a resposta da operação.

O registro local é realizado antes da comunicação com o gateway, permitindo manter um histórico da transação mesmo quando ocorre uma falha na integração.

## 5. Funcionalidades

### Criação de pagamentos

- Criação de pagamentos via Pix.
- Validação dos dados recebidos.
- Integração com o gateway externo.
- Armazenamento dos dados da transação.
- Controle de idempotência por meio do header `Idempotency-Key`.

### Consulta de pagamentos

- Consulta individual por identificador.
- Listagem do histórico de pagamentos.
- Filtros por status, método e período.
- Paginação dos resultados.

### Sincronização

Permite consultar o estado atual do pagamento no gateway e atualizar o registro local quando existe uma transição válida.

### Cancelamento

Permite solicitar o cancelamento de pagamentos que estejam em um estado compatível com a operação.

### Webhooks

O endpoint de webhook recebe notificações e realiza:

- Validação da assinatura HMAC-SHA256.
- Identificação do pagamento pelo ID do gateway.
- Registro dos eventos recebidos.
- Prevenção de processamento duplicado por meio do `event_id`.
- Tratamento de eventos de pagamentos desconhecidos.
- Proteção contra notificações fora de ordem.

**Observação:** foi implementado um contrato de webhook próprio para a aplicação, pois a documentação consultada do ambiente de staging não define um contrato oficial para essa funcionalidade.

## 6. Estados dos pagamentos

A aplicação utiliza uma máquina de estados para controlar as transições permitidas.

| Estado | Descrição |
|---|---|
| `PENDING` | Pagamento registrado localmente |
| `PROCESSING` | Pagamento em processamento |
| `APPROVED` | Pagamento aprovado |
| `DECLINED` | Pagamento recusado |
| `FAILED` | Falha no processamento |
| `CANCELLED` | Pagamento cancelado |
| `EXPIRED` | Pagamento expirado |
| `REFUNDED` | Pagamento estornado |

### Mapeamento de status do gateway

| Status do gateway | Status interno |
|---|---|
| `pending` | `PROCESSING` |
| `approved` | `APPROVED` |
| `captured` | `APPROVED` |
| `confirmed` | `APPROVED` |
| `declined` | `DECLINED` |
| `failed` | `FAILED` |
| `cancelled` | `CANCELLED` |
| `expired` | `EXPIRED` |
| `refunded` | `REFUNDED` |

Status desconhecidos são ignorados e registrados nos logs.

Transições inválidas são bloqueadas, evitando que notificações antigas alterem incorretamente o estado de uma transação.

## 7. Segurança e tratamento de erros

A aplicação possui os seguintes mecanismos:

- Credenciais armazenadas em variáveis de ambiente.
- API Key exigida nos endpoints de pagamentos por meio do header `X-API-Key`.
- Validação HMAC-SHA256 para autenticação dos webhooks.
- Comparação segura de assinaturas utilizando `hmac.compare_digest`.
- Controle de idempotência nas solicitações de pagamento.
- Arquivo `.env` protegido pelo `.gitignore`.
- Tratamento de erros de comunicação com o gateway.
- Respostas padronizadas para erros da aplicação.

### Principais respostas HTTP

| Situação | HTTP |
|---|---:|
| Dados inválidos | 422 |
| Autenticação inválida | 401 |
| Pagamento não encontrado | 404 |
| Conflito de idempotência | 409 |
| Erro de integração | 502 |
| Gateway indisponível | 503 |
| Timeout do gateway | 504 |

## 8. Como executar o projeto

### Pré-requisitos

- Docker Desktop.
- Docker Compose.
- Conta no gateway Juntos Se Faz para obter o token de staging.

### 8.1. Clonar o repositório

```powershell
git clone https://github.com/MisaelJunior-web/PaymentApi.git
```

Entre na pasta do projeto:

```powershell
cd PaymentApi
```

### 8.2. Configurar as variáveis de ambiente

O projeto disponibiliza um arquivo `.env.example` com o modelo das variáveis necessárias.

Crie seu arquivo `.env` a partir dele:

```powershell
Copy-Item .env.example .env
```

Em seguida, edite o arquivo `.env` e configure suas credenciais.

| Variável | Descrição |
|---|---|
| `ENVIRONMENT` | Ambiente de execução |
| `LOG_LEVEL` | Nível de detalhamento dos logs |
| `DATABASE_URL` | URL de conexão com o PostgreSQL |
| `POSTGRES_USER` | Usuário do banco de dados |
| `POSTGRES_PASSWORD` | Senha do banco de dados |
| `POSTGRES_DB` | Nome do banco de dados |
| `API_KEY` | Chave de autenticação dos endpoints de pagamento |
| `GATEWAY_BASE_URL` | Endereço do gateway Juntos Se Faz |
| `GATEWAY_TOKEN` | Token de autenticação do gateway |
| `GATEWAY_TIMEOUT_SECONDS` | Tempo limite das chamadas ao gateway |
| `WEBHOOK_SECRET` | Segredo utilizado na assinatura dos webhooks |

Para gerar valores seguros para `API_KEY` e `WEBHOOK_SECRET`, execute o comando abaixo duas vezes, utilizando um valor diferente para cada variável:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

**Importante:** o arquivo `.env` contém informações sensíveis e não deve ser compartilhado ou enviado ao GitHub. Utilize apenas o `.env.example` como referência.

### 8.3. Executar com Docker Compose

Na raiz do projeto, execute:

```powershell
docker compose up --build -d
```

O Docker Compose irá:

1. Criar o container do PostgreSQL.
2. Construir a imagem da API.
3. Executar as migrations do Alembic.
4. Iniciar o servidor FastAPI.

Para verificar os containers:

```powershell
docker compose ps
```

Para visualizar os logs da API:

```powershell
docker compose logs -f api
```

Para encerrar os serviços:

```powershell
docker compose down
```

## 9. Documentação da API

Com a aplicação em execução, os seguintes endereços estarão disponíveis:

| Recurso | URL |
|---|---|
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| OpenAPI JSON | http://localhost:8000/openapi.json |
| Health Check | http://localhost:8000/health |

### Como testar pelo Swagger UI

1. Acesse `http://localhost:8000/docs`.
2. Clique em **Authorize**.
3. Informe sua API Key.
4. Selecione o endpoint desejado.
5. Clique em **Try it out**.
6. Preencha os dados e execute a requisição.

## 10. Endpoints disponíveis

| Método | Rota | Descrição |
|---|---|---|
| POST | `/payments` | Criar pagamento |
| GET | `/payments` | Listar pagamentos |
| GET | `/payments/{payment_id}` | Consultar pagamento |
| POST | `/payments/{payment_id}/sync` | Sincronizar pagamento |
| POST | `/payments/{payment_id}/cancel` | Cancelar pagamento |
| POST | `/webhooks/juntosefaz` | Receber notificações do gateway |
| GET | `/health` | Verificar saúde da API e do banco |

Os endpoints de pagamento exigem o header `X-API-Key`. O webhook utiliza autenticação própria por assinatura HMAC.

## 11. Testes e validações realizadas

Durante o desenvolvimento, foram realizados testes manuais utilizando o Swagger UI e scripts Python.

Os cenários verificados incluem:

| Cenário | Resultado observado |
|---|---|
| Health check da aplicação | HTTP 200 |
| Conexão com PostgreSQL | Funcionando |
| Criação de pagamento no sandbox | Sucesso |
| Sincronização de pagamento | Sucesso |
| Cancelamento de pagamento | Sucesso |
| Reenvio com mesma chave e mesmos dados | Mesmo ID retornado |
| Reutilização da chave com dados diferentes | HTTP 409 |
| Webhook com assinatura válida | Evento processado |
| Reenvio de webhook duplicado | Identificado como duplicado |
| Evento fora de ordem | Ignorado |
| Assinatura inválida | HTTP 401 |
| Webhook de pagamento inexistente | Ignorado |

**Importante:** os testes realizados até o momento foram manuais. O projeto ainda não possui uma suíte automatizada com pytest.

## 12. Limitações do ambiente de staging

O ambiente de staging do Juntos Se Faz possui comportamento simulado.

Durante os testes, foram observadas respostas com status `pending` e códigos Pix identificados como simulados e não pagáveis.

Por isso, os testes no ambiente de staging não representam necessariamente uma transação financeira real.

## 13. Uso de Inteligência Artificial

Ferramentas de inteligência artificial foram utilizadas como apoio durante o desenvolvimento e a revisão do projeto.

As atividades realizadas com esse auxílio incluíram:

- Planejamento da arquitetura e organização das camadas.
- Apoio na implementação de modelos, serviços e rotas.
- Desenvolvimento da integração com o gateway.
- Revisão de código e correção de erros.
- Apoio na elaboração da documentação.

As ferramentas utilizadas incluíram ChatGPT (OpenAI) e Claude (Anthropic).

O desenvolvimento também envolveu análise manual do código, execução da aplicação, investigação de erros e validação dos comportamentos observados.

## 14. Melhorias futuras

Algumas melhorias que podem ser implementadas em versões futuras:

- Criar uma suíte automatizada de testes com pytest.
- Implementar testes de integração automatizados.
- Criar um processo automático de conciliação de pagamentos pendentes.
- Implementar endpoint de estorno.
- Adicionar rate limiting.
- Melhor