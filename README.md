# LinkedIn Jobs API

API REST construída com **FastAPI** que permite buscar vagas do LinkedIn programaticamente — por cargo, stack, nível, localidade, filtros de modalidade, data, PCD e muito mais — com suporte a múltiplas buscas simultâneas e deduplicação automática.

> Baseada em engenharia reversa da Voyager API interna do LinkedIn (interceptação real de rede via Chrome, junho/2026).

---

## Funcionalidades

- **Busca por keyword** — cargo, empresa, stack, nível, qualquer combinação
- **Filtros avançados** — modalidade, data do anúncio, nível, PCD/DEI, tipo de contrato, easy apply
- **Multi-search paralelo** — até 10 termos simultâneos com deduplicação
- **Detalhe de vaga** — descrição completa, skills, benefícios
- **Autenticação via API Key** — proteja seus endpoints com Bearer token
- **Renovação de sessão** — endpoint para atualizar cookies sem editar arquivos
- **Retry automático** — backoff exponencial em rate-limit (429/503)
- **Swagger UI** em `/docs`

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
# Edite .env com seus cookies e API key
```

---

## Configuração

Edite `api/.env`:

```env
# Cookies LinkedIn (obrigatório)
# F12 → Application → Cookies → www.linkedin.com
LI_AT=seu_cookie_li_at_aqui
JSESSIONID=ajax:seu_jsessionid_aqui

# API Key para proteger seus endpoints (opcional)
# Gere com: python -c "import secrets; print(secrets.token_hex(32))"
API_KEY=seu_token_aqui
```

### Como obter os cookies
1. Abra [linkedin.com](https://linkedin.com) no browser **logado**
2. `F12` → **Application** → **Cookies** → `www.linkedin.com`
3. Copie `li_at` e `JSESSIONID`

> Os cookies expiram em ~30 dias. Use `POST /auth/update-cookies` para renovar sem editar o arquivo.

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

## Autenticação

Se `API_KEY` estiver definida no `.env`, todos os endpoints `/jobs/*` exigem autenticação:

```bash
# Via Bearer token
curl -H "Authorization: Bearer SEU_TOKEN" http://localhost:8001/jobs/search?keywords=python

# Via header direto
curl -H "X-Api-Key: SEU_TOKEN" http://localhost:8001/jobs/search?keywords=python
```

`/health` e `/auth/*` são públicos (sem autenticação).

**Gerar token seguro:**
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Filtros disponíveis

Todos descobertos via interceptação real de rede no browser (jun/2026).

### workplace_type — Modalidade
| Valor | Significado |
|-------|-------------|
| `1` | Presencial |
| `2` | Remoto |
| `3` | Híbrido |

Aceita múltiplos: `?workplace_type=1&workplace_type=3`

### time_posted — Data do anúncio
| Valor | Período |
|-------|---------|
| `DAY` | Últimas 24 horas |
| `WEEK` | Última semana |
| `MONTH` | Último mês |

### experience_level — Nível
| Valor | Nível |
|-------|-------|
| `1` | Estágio |
| `2` | Júnior |
| `3` | Pleno |
| `4` | Sênior |
| `5` | Diretor |
| `6` | Executivo |

Aceita múltiplos: `?experience_level=2&experience_level=3`

### commitment — Compromissos (inclui PCD)

> O LinkedIn não tem filtro "PCD" explícito. O equivalente é `commitment=1` (Diversidade, equidade e inclusão).

| Valor | Significado |
|-------|-------------|
| `1` | **Diversidade, equidade e inclusão (DEI / PCD)** |
| `2` | Equilíbrio vida pessoal e profissional |
| `3` | Impacto social |
| `4` | Plano de carreira e aprendizagem |
| `5` | Sustentabilidade ambiental |

### job_type — Tipo de contratação
| Valor | Tipo |
|-------|------|
| `F` | Tempo integral |
| `P` | Meio período |
| `C` | Contrato |
| `T` | Temporário |
| `I` | Estágio |
| `V` | Voluntário |

### easy_apply — Candidatura Simplificada
```
?easy_apply=true
```

---

## Todos os endpoints

| Método | Endpoint | Auth | Descrição |
|--------|----------|------|-----------|
| `GET` | `/health` | ❌ | Status da API (único endpoint público) |
| `GET` | `/auth/status` | ✅ | Diagnóstico dos cookies LinkedIn |
| `POST` | `/auth/update-cookies` | ✅ | Renova cookies no `.env` |
| `GET` | `/jobs/search` | ✅ | Busca com filtros |
| `POST` | `/jobs/multi-search` | ✅ | Múltiplas buscas em paralelo |
| `GET` | `/jobs/{job_id}` | ✅ | Detalhe completo de uma vaga |
| `GET` | `/jobs/search/autocomplete` | ✅ | Sugestões de busca |

---

## Exemplos de busca

### Busca simples
```bash
GET /jobs/search?keywords=python
GET /jobs/search?keywords=react+typescript
GET /jobs/search?keywords=engenheiro+de+dados
```

### Com filtros
```bash
# Remoto
GET /jobs/search?keywords=python&workplace_type=2

# Última semana
GET /jobs/search?keywords=python&time_posted=WEEK

# Sênior remoto + última semana
GET /jobs/search?keywords=python&workplace_type=2&time_posted=WEEK&experience_level=4

# Pleno ou sênior
GET /jobs/search?keywords=react&experience_level=3&experience_level=4

# Contrato ou tempo integral
GET /jobs/search?keywords=devops&job_type=F&job_type=C

# Apenas Easy Apply
GET /jobs/search?keywords=java&easy_apply=true
```

### Vagas PCD / DEI
```bash
# PCD (DEI)
GET /jobs/search?keywords=desenvolvedor&commitment=1

# PCD + Remoto
GET /jobs/search?keywords=desenvolvedor&commitment=1&workplace_type=2

# PCD + Remoto + última semana
GET /jobs/search?keywords=desenvolvedor&commitment=1&workplace_type=2&time_posted=WEEK

# PCD + Pleno/Sênior
GET /jobs/search?keywords=desenvolvedor&commitment=1&experience_level=3&experience_level=4
```

### Paginação
```bash
GET /jobs/search?keywords=python&start=0&count=25   # página 1
GET /jobs/search?keywords=python&start=25&count=25  # página 2
GET /jobs/search?keywords=python&start=50&count=25  # página 3
```

### Multi-search
```bash
POST /jobs/multi-search
Content-Type: application/json

{
  "searches": [
    {"keywords": "python backend", "workplace_types": ["2"], "time_posted": "WEEK"},
    {"keywords": "react frontend", "workplace_types": ["2"], "time_posted": "WEEK"},
    {"keywords": "devops", "workplace_types": ["2"], "experience_levels": ["4"]}
  ],
  "count": 25,
  "deduplicate": true
}
```

Multi-search com PCD:
```json
{
  "searches": [
    {"keywords": "desenvolvedor", "commitments": ["1"], "workplace_types": ["2"]},
    {"keywords": "analista", "commitments": ["1"], "workplace_types": ["2"]},
    {"keywords": "QA", "commitments": ["1"]}
  ],
  "count": 25,
  "deduplicate": true
}
```

---

## GeoIDs comuns

| Local | geoId |
|-------|-------|
| Brasil | `106057199` |
| São Paulo, SP | `101506549` |
| Rio de Janeiro, RJ | `100369466` |
| Estados Unidos | `103644278` |
| Portugal | `100364837` |
| Alemanha | `101282230` |
| Reino Unido | `101165590` |

```bash
GET /jobs/search?keywords=python&geo_id=101506549  # São Paulo
```

---

## Renovando cookies

```bash
# Diagnóstico
curl http://localhost:8001/auth/status

# Renovar (após copiar novos valores do browser)
curl -X POST "http://localhost:8001/auth/update-cookies?li_at=NOVO_LI_AT&jsessionid=ajax:NOVO_JSESSIONID"
```

---

## Postman

Importe os arquivos da pasta `api/postman/`:

| Arquivo | Conteúdo |
|---------|----------|
| `linkedin-jobs-api.postman_collection.json` | 23 requests organizadas em grupos |
| `linkedin-jobs-api.postman_environment.json` | Variáveis de ambiente |

**Como importar:**
1. Postman → **Import** → arrastar os 2 arquivos
2. Selecionar environment **"LinkedIn Jobs API — Local"**
3. Preencher as variáveis: `api_key`, `li_at`, `jsessionid`

A collection usa Bearer auth configurado no nível da collection — todas as requests herdam automaticamente.

---

## Estrutura do projeto

```
linkedin-jobs-api/
├── api/
│   ├── main.py              # FastAPI — rotas, auth, endpoints
│   ├── linkedin_client.py   # Cliente da Voyager API (2 etapas)
│   ├── schemas.py           # Modelos Pydantic + enums de filtros
│   ├── browser_proxy.py     # Proxy via Chrome CDP (modo alternativo)
│   ├── requirements.txt
│   ├── .env.example         # Template de configuração
│   └── postman/
│       ├── linkedin-jobs-api.postman_collection.json
│       └── linkedin-jobs-api.postman_environment.json
├── linkedin-jobs-api.md     # Documentação técnica da Voyager API
└── README.md
```

---

## Como funciona

A API usa a **Voyager API interna** do LinkedIn em dois passos por busca:

```
1. GET voyagerJobsDashJobCards
   └─ Retorna IDs das vagas com selectedFilters aplicados

2. GET graphql prefetch
   └─ Retorna dados ricos em lote: título, empresa,
      localização, workplace type, descrição
```

O multi-search executa o fluxo em paralelo com semáforo (máx 3 simultâneas) e retry automático com backoff exponencial em rate-limit (2s → 4s → 8s).

### Filtros descobertos via browser

| Filtro UI | Parâmetro Voyager API | Parâmetro URL |
|-----------|----------------------|---------------|
| Remoto | `workplaceType:List(2)` | `f_WT=2` |
| Última semana | `timePostedRange:List(r604800)` | `f_TPR=r604800` |
| Sênior | `experienceLevel:List(4)` | — |
| DEI/PCD | `commitments:List(1)` | `f_CM=1` |
| Easy Apply | `easyApply:List(true)` | `f_EA=true` |
| Tempo integral | `jobType:List(F)` | — |

---

## Limitações

- Requer conta LinkedIn válida com cookies ativos (~30 dias)
- Rate-limit do LinkedIn em uso intensivo (~1-2 min de espera)
- A Voyager API não é pública e pode mudar sem aviso

---

## Aviso legal

Este projeto é para fins educacionais e de uso pessoal. O uso automatizado do LinkedIn pode violar os [Termos de Serviço](https://www.linkedin.com/legal/user-agreement). Use com responsabilidade.
