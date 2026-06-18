# LinkedIn Jobs API

API REST construída com **FastAPI** que permite buscar vagas do LinkedIn programaticamente — por cargo, stack, nível, localidade, ou qualquer combinação — com suporte a múltiplas buscas simultâneas e deduplicação automática.

> Baseada em engenharia reversa da Voyager API interna do LinkedIn (interceptação real de rede, junho/2026).

---

## O que você pode fazer

### 🎛️ Filtros disponíveis

Descobertos via interceptação real de rede no browser (jun/2026):

### 🔐 API Key (autenticação)

Se `API_KEY` estiver definida no `.env`, todos os endpoints `/jobs/*` exigem autenticação:

```bash
# Via Bearer token
curl -H "Authorization: Bearer SEU_TOKEN" http://localhost:8001/jobs/search?keywords=python

# Via header direto
curl -H "X-Api-Key: SEU_TOKEN" http://localhost:8001/jobs/search?keywords=python
```

`/health` e `/auth/*` são públicos (sem auth).

**Gerar uma chave segura:**
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

#### workplace_type — Modalidade de trabalho
| Valor | Significado |
|-------|-------------|
| `1` | Presencial (On-site) |
| `2` | Remoto |
| `3` | Híbrido |

Aceita múltiplos valores: `?workplace_type=1&workplace_type=3`

#### time_posted — Data do anúncio
| Valor | Período |
|-------|---------|
| `DAY` | Últimas 24 horas |
| `WEEK` | Última semana (7 dias) |
| `MONTH` | Último mês (30 dias) |

#### experience_level — Nível de experiência
| Valor | Nível |
|-------|-------|
| `1` | Estágio |
| `2` | Júnior / Entry Level |
| `3` | Pleno / Associate |
| `4` | Sênior |
| `5` | Diretor |
| `6` | Executivo / C-Level |

Aceita múltiplos valores: `?experience_level=2&experience_level=3`

#### commitment — Compromissos da empresa (inclui PCD)

> O LinkedIn não tem um filtro "PCD" explícito. O filtro equivalente é **DEI (Diversidade, equidade e inclusão)** — `commitment=1` — que filtra empresas com esse compromisso declarado, incluindo vagas PCD.

| Valor | Significado |
|-------|-------------|
| `1` | **Diversidade, equidade e inclusão (DEI/PCD)** |
| `2` | Equilíbrio entre vida pessoal e profissional |
| `3` | Impacto social |
| `4` | Plano de carreira e aprendizagem |
| `5` | Sustentabilidade ambiental |

#### job_type — Tipo de contratação
| Valor | Tipo |
|-------|------|
| `F` | Tempo integral |
| `P` | Meio período |
| `C` | Contrato |
| `T` | Temporário |
| `I` | Estágio |
| `V` | Voluntário |

#### easy_apply — Candidatura Simplificada
```bash
?easy_apply=true   # apenas vagas com LinkedIn Easy Apply
```

> Todos os filtros são **combináveis** entre si e com múltiplas buscas no multi-search.

---

### 🔍 Busca simples por keyword
Qualquer palavra ou frase funciona como keyword — o LinkedIn faz busca full-text no título, empresa e descrição da vaga.

```bash
# Por cargo
GET /jobs/search?keywords=desenvolvedor+python

# Por stack
GET /jobs/search?keywords=react+typescript+next.js

# Por nível
GET /jobs/search?keywords=engenheiro+de+dados+senior

# Por empresa
GET /jobs/search?keywords=google

# Por modalidade
GET /jobs/search?keywords=desenvolvedor+backend+remoto

# Por área
GET /jobs/search?keywords=machine+learning

# Combinações livres
GET /jobs/search?keywords=fullstack+node+react+pleno+remoto
```

---

### 🌍 Busca por localização (geoId)

```bash
# Brasil (padrão)
GET /jobs/search?keywords=python&geo_id=106057199

# São Paulo
GET /jobs/search?keywords=python&geo_id=101506549

# Rio de Janeiro
GET /jobs/search?keywords=python&geo_id=100369466

# Portugal (vagas para brasileiros no exterior)
GET /jobs/search?keywords=desenvolvedor&geo_id=100364837

# Estados Unidos
GET /jobs/search?keywords=software+engineer&geo_id=103644278

# Alemanha
GET /jobs/search?keywords=entwickler&geo_id=101282230
```

**GeoIDs disponíveis:**

| Local | geoId |
|-------|-------|
| Brasil | `106057199` |
| São Paulo, SP | `101506549` |
| Rio de Janeiro, RJ | `100369466` |
| Belo Horizonte, MG | `101003477` |
| Curitiba, PR | `101019566` |
| Porto Alegre, RS | `103907277` |
| Florianópolis, SC | `103890747` |
| Recife, PE | `103397168` |
| Estados Unidos | `103644278` |
| Portugal | `100364837` |
| Alemanha | `101282230` |
| Reino Unido | `101165590` |
| Canada | `101174742` |
| Espanha | `105646813` |

---

### 🏠 Filtrar por modalidade

```bash
# Apenas remoto
GET /jobs/search?keywords=python&workplace_type=2

# Apenas presencial
GET /jobs/search?keywords=python&workplace_type=1

# Presencial OU Híbrido (múltiplos valores)
GET /jobs/search?keywords=python&workplace_type=1&workplace_type=3

# Todos (sem filtro)
GET /jobs/search?keywords=python
```

---

### 📅 Filtrar por data do anúncio

```bash
# Últimas 24 horas
GET /jobs/search?keywords=python&time_posted=DAY

# Última semana
GET /jobs/search?keywords=python&time_posted=WEEK

# Último mês
GET /jobs/search?keywords=python&time_posted=MONTH
```

---

### 🎓 Filtrar por nível de experiência

```bash
# Apenas Júnior
GET /jobs/search?keywords=python&experience_level=2

# Apenas Sênior
GET /jobs/search?keywords=python&experience_level=4

# Pleno OU Sênior (múltiplos valores)
GET /jobs/search?keywords=python&experience_level=3&experience_level=4

# Estágio
GET /jobs/search?keywords=python&experience_level=1
```

---

### ♿ Buscar vagas PCD

```bash
# Vagas com compromisso DEI/PCD
GET /jobs/search?keywords=desenvolvedor&commitment=1

# PCD + Remoto
GET /jobs/search?keywords=desenvolvedor&commitment=1&workplace_type=2

# PCD + Remoto + última semana
GET /jobs/search?keywords=desenvolvedor&commitment=1&workplace_type=2&time_posted=WEEK

# PCD + múltiplos cargos (multi-search)
POST /jobs/multi-search
{"searches":[
  {"keywords":"desenvolvedor","commitments":["1"],"workplace_types":["2"]},
  {"keywords":"analista dados","commitments":["1"],"workplace_types":["2"]},
  {"keywords":"QA","commitments":["1"]}
],"count":25,"deduplicate":true}
```

---

### 🔀 Combinando todos os filtros

```bash
# Remoto + última semana + sênior
GET /jobs/search?keywords=python&workplace_type=2&time_posted=WEEK&experience_level=4

# Remoto + 24h + pleno ou sênior
GET /jobs/search?keywords=react&workplace_type=2&time_posted=DAY&experience_level=3&experience_level=4

# Híbrido ou presencial + último mês + júnior ou pleno
GET /jobs/search?keywords=java&workplace_type=1&workplace_type=3&time_posted=MONTH&experience_level=2&experience_level=3
```

---

### 📄 Paginação

```bash
# Página 1 (vagas 1-25)
GET /jobs/search?keywords=python&start=0&count=25

# Página 2 (vagas 26-50)
GET /jobs/search?keywords=python&start=25&count=25

# Página 3 (vagas 51-75)
GET /jobs/search?keywords=python&start=50&count=25

# Buscar 50 de uma vez
GET /jobs/search?keywords=python&count=50
```

---

### ⚡ Multi-search — múltiplos termos em paralelo

O endpoint mais poderoso. Dispara até **10 buscas simultaneamente** e retorna tudo consolidado, com opção de remover vagas repetidas entre os termos.

#### Com filtros em cada busca

```json
POST /jobs/multi-search
{
  "searches": [
    {
      "keywords": "python",
      "workplace_types": ["2"],
      "time_posted": "WEEK",
      "experience_levels": ["3", "4"]
    },
    {
      "keywords": "react",
      "workplace_types": ["2"],
      "time_posted": "WEEK",
      "experience_levels": ["2", "3"]
    },
    {
      "keywords": "devops",
      "workplace_types": ["2"],
      "time_posted": "DAY",
      "experience_levels": ["4"]
    }
  ],
  "count": 25,
  "deduplicate": true
}
```

> Cada busca no multi-search tem seus próprios filtros independentes.

---

#### Cobrir uma stack completa de uma vez

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "python backend" },
    { "keywords": "python django" },
    { "keywords": "python fastapi" },
    { "keywords": "python flask" }
  ],
  "count": 25,
  "deduplicate": true
}
```

#### Buscar o mesmo cargo em vários países

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "desenvolvedor", "geo_id": 106057199 },
    { "keywords": "developer",     "geo_id": 103644278 },
    { "keywords": "developer",     "geo_id": 100364837 },
    { "keywords": "entwickler",    "geo_id": 101282230 }
  ],
  "count": 20,
  "deduplicate": false
}
```

#### Varredura completa de data science

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "data scientist" },
    { "keywords": "machine learning engineer" },
    { "keywords": "data analyst" },
    { "keywords": "MLOps" },
    { "keywords": "engenheiro de dados" },
    { "keywords": "analytics engineer" }
  ],
  "count": 25,
  "deduplicate": true
}
```

#### Buscar todos os níveis de uma vez

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "react junior" },
    { "keywords": "react pleno" },
    { "keywords": "react senior" },
    { "keywords": "react lead" }
  ],
  "count": 15,
  "deduplicate": true
}
```

#### Cobrir variações de nome do mesmo cargo

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "devops" },
    { "keywords": "site reliability engineer" },
    { "keywords": "SRE" },
    { "keywords": "platform engineer" },
    { "keywords": "infrastructure engineer" }
  ],
  "count": 20,
  "deduplicate": true
}
```

#### Buscar por empresas específicas

```json
POST /jobs/multi-search
{
  "searches": [
    { "keywords": "desenvolvedor nubank" },
    { "keywords": "desenvolvedor ifood" },
    { "keywords": "desenvolvedor mercado livre" },
    { "keywords": "desenvolvedor stone" },
    { "keywords": "desenvolvedor cloudwalk" }
  ],
  "count": 10,
  "deduplicate": true
}
```

---

### 🔎 Detalhe completo de uma vaga

```bash
GET /jobs/4409251893
```

Retorna:
- Título, empresa, localização, work type (remoto/presencial/híbrido)
- **Descrição completa** da vaga
- **Skills** exigidas
- **Benefícios**
- Data de publicação
- URL para candidatura

---

### 💡 Autocomplete

```bash
GET /jobs/search/autocomplete?keywords=eng
```

Retorna sugestões do LinkedIn para completar o termo de busca.

---

## Exemplos práticos

### Varredura de mercado para um perfil específico

```bash
# Busca todas as variações de backend python de uma vez
curl -X POST http://localhost:8001/jobs/multi-search \
  -H "Content-Type: application/json" \
  -d '{
    "searches": [
      {"keywords": "python senior remoto"},
      {"keywords": "backend python pleno remoto"},
      {"keywords": "engenheiro backend python"},
      {"keywords": "software engineer python"}
    ],
    "count": 25,
    "deduplicate": true
  }'
```

### Iterar todas as páginas de uma busca

```python
import httpx

all_jobs = []
start = 0
count = 25

while True:
    r = httpx.get(f"http://localhost:8001/jobs/search", params={
        "keywords": "python",
        "count": count,
        "start": start,
    })
    data = r.json()
    all_jobs.extend(data["jobs"])

    if start + count >= data["total"] or not data["jobs"]:
        break
    start += count

print(f"Total coletado: {len(all_jobs)} vagas")
```

### Buscar e filtrar por work_type local

```python
import httpx

r = httpx.post("http://localhost:8001/jobs/multi-search", json={
    "searches": [
        {"keywords": "desenvolvedor react"},
        {"keywords": "frontend react"},
        {"keywords": "react native developer"},
    ],
    "count": 50,
    "deduplicate": True,
})

vagas = r.json()["jobs"]

# Filtrar apenas remotas
remotas = [v for v in vagas if v["work_type"] == "Remoto"]
print(f"Remotas: {len(remotas)} de {len(vagas)}")
```

---

## Requisitos

- Python 3.11+
- Conta no LinkedIn

---

## Instalação

```bash
git clone https://github.com/seu-usuario/linkedin-jobs-api.git
cd linkedin-jobs-api/api

pip install -r requirements.txt

cp .env.example .env
# Edite .env com seus cookies (ver seção abaixo)
```

---

## Configuração — Cookies

Edite `api/.env`:

```env
# Cookies LinkedIn (obrigatório)
LI_AT=seu_cookie_li_at_aqui
JSESSIONID=ajax:seu_jsessionid_aqui

# API Key para proteger seus endpoints (opcional)
# Gere com: python -c "import secrets; print(secrets.token_urlsafe(32))"
API_KEY=seu_token_aqui
```

**Como obter:**
1. Abra [linkedin.com](https://linkedin.com) no browser **logado**
2. `F12` → **Application** → **Cookies** → `www.linkedin.com`
3. Copie os valores de `li_at` e `JSESSIONID`

**Alternativa — via header em cada request:**
```
X-Li-At: seu_cookie_li_at
X-Jsessionid: ajax:seu_jsessionid
```

> Os cookies expiram em ~30 dias. Use `POST /auth/update-cookies` para renovar.

---

## Executando

```bash
cd api
uvicorn main:app --reload --port 8001
```

| URL | Descrição |
|-----|-----------|
| `http://localhost:8001` | API |
| `http://localhost:8001/docs` | Swagger UI interativo |
| `http://localhost:8001/redoc` | Redoc |

---

## Todos os endpoints

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/health` | Status da API |
| `GET` | `/auth/status` | Diagnóstico dos cookies |
| `POST` | `/auth/update-cookies` | Renova cookies no `.env` |
| `GET` | `/jobs/search` | Busca por keyword + localização |
| `POST` | `/jobs/multi-search` | Múltiplas buscas em paralelo |
| `GET` | `/jobs/{job_id}` | Detalhe completo de uma vaga |
| `GET` | `/jobs/search/autocomplete` | Sugestões de busca |

---

## Renovando cookies (quando der 401/403)

```bash
# 1. Diagnosticar
curl http://localhost:8001/auth/status

# 2. Renovar (após copiar novos valores do browser)
curl -X POST "http://localhost:8001/auth/update-cookies?li_at=NOVO_LI_AT&jsessionid=ajax:NOVO_JSESSIONID"
```

---

## Postman

Importe os arquivos da pasta `api/postman/`:

| Arquivo | Conteúdo |
|---------|----------|
| `linkedin-jobs-api.postman_collection.json` | 20 requests prontas |
| `linkedin-jobs-api.postman_environment.json` | Variáveis de ambiente |

**Como importar:** Postman → **Import** → arrastar os 2 arquivos → selecionar environment **"LinkedIn Jobs API — Local"** → preencher `li_at` e `jsessionid`.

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

## Como funciona internamente

```
POST /jobs/multi-search
  │
  ├─ [paralelo, sem=3] busca 1: keywords=python
  │     ├─ GET voyagerJobsDashJobCards → IDs das vagas
  │     └─ GET graphql prefetch        → dados ricos (título, empresa, local, descrição)
  │
  ├─ [paralelo, sem=3] busca 2: keywords=react
  │     └─ ...
  │
  └─ deduplicação + ordenação → resposta consolidada
```

O cliente opera em **2 etapas** por busca:
1. `voyagerJobsDashJobCards` — retorna os IDs das vagas para o termo
2. `graphql prefetch` — retorna dados ricos em lote (título, empresa, localização, workplace type, descrição)

Retry automático com backoff exponencial em rate-limit (2s → 4s → 8s → erro).

---

## Limitações

- Requer conta LinkedIn válida com cookies ativos
- Cookies expiram em ~30 dias
- Rate-limit do LinkedIn em uso intensivo (~1-2 min de espera)
- A Voyager API não é pública e pode mudar sem aviso

---

## Aviso legal

Este projeto é para fins educacionais e de uso pessoal. O uso automatizado do LinkedIn pode violar os [Termos de Serviço](https://www.linkedin.com/legal/user-agreement). Use com responsabilidade.
