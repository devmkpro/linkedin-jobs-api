# LinkedIn Jobs API

API REST construída com **FastAPI** que permite buscar vagas do LinkedIn programaticamente, incluindo busca por múltiplos termos em paralelo.

> Baseada em engenharia reversa da Voyager API interna do LinkedIn (interceptação real de rede via browser).

---

## Funcionalidades

- **Busca simples** — vagas por keyword e localização com paginação
- **Multi-search** — até 10 termos em paralelo com deduplicação automática
- **Detalhe de vaga** — descrição completa, skills e benefícios
- **Gerenciamento de sessão** — endpoints para renovar cookies sem editar arquivos
- **Retry automático** — backoff exponencial em rate-limit (429/503)
- **Docs interativos** — Swagger UI em `/docs`

---

## Requisitos

- Python 3.11+
- Conta no LinkedIn (cookies de sessão)

---

## Instalação

```bash
git clone https://github.com/seu-usuario/linkedin-jobs-api.git
cd linkedin-jobs-api/api

pip install -r requirements.txt

cp .env.example .env
```

---

## Configuração

Edite o arquivo `api/.env`:

```env
LI_AT=seu_cookie_li_at_aqui
JSESSIONID=ajax:seu_jsessionid_aqui
```

### Como obter os cookies

1. Abra [linkedin.com](https://linkedin.com) no browser **logado**
2. Pressione `F12` → aba **Application** → **Cookies** → `www.linkedin.com`
3. Copie os valores de `li_at` e `JSESSIONID`

> Os cookies expiram em ~30 dias. Use `POST /auth/update-cookies` para renovar sem editar o arquivo.

---

## Executando

```bash
cd api
uvicorn main:app --reload --port 8001
```

Acesse:
- **API:** `http://localhost:8001`
- **Docs:** `http://localhost:8001/docs`
- **Redoc:** `http://localhost:8001/redoc`

---

## Endpoints

### System

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/health` | Status da API |
| `GET` | `/auth/status` | Testa se os cookies estão válidos |
| `POST` | `/auth/update-cookies` | Renova cookies no `.env` |

---

### Jobs

#### `GET /jobs/search` — Buscar vagas

```
GET /jobs/search?keywords=python&count=10&start=0&geo_id=106057199
```

| Parâmetro | Tipo | Padrão | Descrição |
|-----------|------|--------|-----------|
| `keywords` | string | — | Cargo, competência ou empresa |
| `geo_id` | int | `106057199` | ID geográfico (Brasil) |
| `count` | int | `25` | Vagas por página (máx 100) |
| `start` | int | `0` | Offset para paginação |

**Exemplo de resposta:**
```json
{
  "total": 320,
  "start": 0,
  "count": 10,
  "keywords": "python",
  "jobs": [
    {
      "job_id": "4409251893",
      "title": "Desenvolvedor(a) Python",
      "company": { "name": "Omie", "company_id": "123456" },
      "location": { "display": "Brasil" },
      "posted_at": "2026-06-10T12:00:00Z",
      "apply_url": "https://www.linkedin.com/jobs/view/4409251893/",
      "work_type": "Remoto",
      "description": "..."
    }
  ]
}
```

**Paginação:**
```
start=0   → página 1
start=25  → página 2
start=50  → página 3
```

---

#### `POST /jobs/multi-search` — Múltiplas buscas em paralelo

```
POST /jobs/multi-search
```

```json
{
  "searches": [
    { "keywords": "python backend" },
    { "keywords": "react frontend" },
    { "keywords": "devops kubernetes" },
    { "keywords": "data engineer", "geo_id": 106057199 }
  ],
  "count": 25,
  "deduplicate": true
}
```

| Campo | Tipo | Padrão | Descrição |
|-------|------|--------|-----------|
| `searches` | array | — | Lista de buscas (máx 10) |
| `searches[].keywords` | string | — | Termo de busca |
| `searches[].geo_id` | int | `106057199` | Localização |
| `searches[].start` | int | `0` | Offset |
| `count` | int | `25` | Vagas por busca |
| `deduplicate` | bool | `true` | Remove duplicatas entre buscas |

**Resposta:**
```json
{
  "total": 42,
  "jobs": [ ... ],
  "errors": []
}
```

---

#### `GET /jobs/{job_id}` — Detalhe de uma vaga

```
GET /jobs/4409251893
```

Retorna todos os campos incluindo `description`, `skills` e `benefits`.

---

#### `GET /jobs/search/autocomplete` — Sugestões de busca

```
GET /jobs/search/autocomplete?keywords=py
```

---

### Autenticação

Os cookies podem ser passados via **header** em vez do `.env`:

```
X-Li-At: seu_cookie_li_at
X-Jsessionid: ajax:seu_jsessionid
```

---

## Renovando cookies (quando der 401/403)

**Via endpoint (recomendado):**
```bash
curl -X POST "http://localhost:8001/auth/update-cookies?li_at=NOVO_LI_AT&jsessionid=ajax:NOVO_JSESSIONID"
```

**Diagnóstico:**
```bash
curl http://localhost:8001/auth/status
```

```json
{
  "authenticated": true,
  "li_at_prefix": "AQEDATDy...",
  "jsessionid": "ajax:038047...",
  "jobs_found": 50
}
```

---

## GeoIDs comuns

| País/Cidade | geoId |
|-------------|-------|
| Brasil | `106057199` |
| São Paulo, SP | `101506549` |
| Rio de Janeiro, RJ | `100369466` |
| Estados Unidos | `103644278` |
| Portugal | `100364837` |
| Alemanha | `101282230` |
| Reino Unido | `101165590` |

---

## Postman

Importe os arquivos da pasta `api/postman/`:

```
api/postman/
├── linkedin-jobs-api.postman_collection.json   ← collection com 16 requests
└── linkedin-jobs-api.postman_environment.json  ← variáveis de ambiente
```

**Como importar:**
1. Postman → **Import** → arrastar os 2 arquivos
2. Selecionar o environment **"LinkedIn Jobs API — Local"**
3. Preencher as variáveis `li_at` e `jsessionid`

---

## Estrutura do projeto

```
linkedin-jobs-api/
├── api/
│   ├── main.py              # FastAPI — rotas e endpoints
│   ├── linkedin_client.py   # Cliente da Voyager API (2 etapas)
│   ├── schemas.py           # Modelos Pydantic
│   ├── browser_proxy.py     # Proxy via Chrome CDP (modo alternativo)
│   ├── requirements.txt
│   ├── .env.example
│   └── postman/
│       ├── linkedin-jobs-api.postman_collection.json
│       └── linkedin-jobs-api.postman_environment.json
├── linkedin-jobs-api.md     # Documentação técnica da Voyager API
└── README.md
```

---

## Como funciona

A API usa a **Voyager API interna** do LinkedIn em dois passos:

```
1. GET /voyagerJobsDashJobCards
   └─ Retorna os IDs das vagas para o termo buscado

2. GET /graphql (prefetch)
   └─ Retorna dados ricos: título, empresa, localização,
      workplace type, descrição (em lote de até 25 vagas)
```

O multi-search executa o fluxo acima em paralelo com semáforo (máx 3 simultâneas) e retry automático com backoff exponencial em caso de rate-limit.

---

## Limitações

- Requer autenticação com conta LinkedIn válida
- Cookies expiram em ~30 dias
- Rate-limit do LinkedIn pode bloquear temporariamente (~1-2 min) em uso intensivo
- A Voyager API não é pública — pode mudar sem aviso

---

## Aviso legal

Este projeto é para fins educacionais e de uso pessoal. O uso automatizado do LinkedIn pode violar os [Termos de Serviço](https://www.linkedin.com/legal/user-agreement). Use com responsabilidade.
