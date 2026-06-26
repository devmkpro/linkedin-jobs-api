"""
LinkedIn Jobs API — FastAPI wrapper sobre a Voyager API interna do LinkedIn.

Uso:
    uvicorn main:app --reload --port 8001

Configuração:
    Defina LI_AT e JSESSIONID no arquivo .env
    Ou passe via headers X-Li-At / X-Jsessionid em cada request.

Modo browser proxy (sem .env):
    Adicione ?use_browser=true em qualquer endpoint.
    Requer Chrome aberto na porta 9222 com o LinkedIn logado.
"""

from fastapi import FastAPI, Query, Header, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import secrets
from typing import Optional, List
import asyncio
import os
from dotenv import load_dotenv, set_key

from .schemas import (
    JobSearchResponse,
    JobDetailResponse,
    MultiSearchResponse,
    MultiSearchRequest,
    WorkplaceType,
    TimePostedRange,
    ExperienceLevel,
    JobCommitment,
    JobType,
)
from .linkedin_client import LinkedInClient

ENV_PATH = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(ENV_PATH)

app = FastAPI(
    title="LinkedIn Jobs API",
    description=(
        "Wrapper sobre a Voyager API interna do LinkedIn para busca de vagas.\n\n"
        "## Autenticação\n"
        "Configure `LI_AT` e `JSESSIONID` no `.env`, ou passe via headers `X-Li-At` / `X-Jsessionid`.\n\n"
        "## Modo Browser Proxy\n"
        "Adicione `?use_browser=true` para usar o Chrome aberto como proxy (não precisa de cookies no .env)."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# API Key auth (opcional — ativa se API_KEY estiver definida no .env)
# ---------------------------------------------------------------------------

_bearer = HTTPBearer(auto_error=False)

def verify_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer),
    x_api_key: Optional[str] = Header(default=None),
) -> None:
    """
    Verifica API key quando API_KEY está definida no .env.
    Aceita via:
      - Header Authorization: Bearer <token>
      - Header X-Api-Key: <token>
    Se API_KEY não estiver definida, todos os requests passam sem auth.
    """
    expected = os.getenv("API_KEY", "").strip().strip("'\"")  # remove aspas residuais do .env
    if not expected:
        return  # Auth desativada

    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif x_api_key:
        token = x_api_key

    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(
            status_code=401,
            detail="API key inválida. Passe via 'Authorization: Bearer <key>' ou header 'X-Api-Key'.",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------------------------------------------------------------------------
# Dependency
# ---------------------------------------------------------------------------

def get_client(
    x_li_at: Optional[str] = Header(default=None),
    x_jsessionid: Optional[str] = Header(default=None),
    use_browser: bool = Query(False, description="Usa o Chrome aberto como proxy (ignora cookies do .env)"),
) -> LinkedInClient:
    """
    Resolve credenciais:
    1. Headers X-Li-At / X-Jsessionid  (prioridade máxima)
    2. Variáveis LI_AT / JSESSIONID no .env
    3. use_browser=true → usa Chrome via CDP (não precisa de cookies)
    """
    if use_browser:
        return LinkedInClient(li_at="", jsessionid="", use_browser_proxy=True)

    li_at = x_li_at or os.getenv("LI_AT", "").strip().strip("'\"")
    jsessionid = x_jsessionid or os.getenv("JSESSIONID", "ajax:0").strip().strip("'\"")

    if not li_at:
        raise HTTPException(
            status_code=401,
            detail=(
                "Cookie li_at não configurado. "
                "Opções: (1) defina LI_AT no .env, "
                "(2) passe o header X-Li-At, "
                "(3) use ?use_browser=true se tiver o Chrome aberto com o LinkedIn."
            ),
        )
    return LinkedInClient(li_at=li_at, jsessionid=jsessionid)


# ---------------------------------------------------------------------------
# Auth / System
# ---------------------------------------------------------------------------

@app.get("/health", tags=["System"])
async def health():
    """Verifica se a API está rodando."""
    return {"status": "ok"}


@app.get("/auth/status", tags=["System"], summary="Diagnóstico de autenticação", dependencies=[Depends(verify_api_key)])
async def auth_status():
    """
    Testa se as credenciais do .env estão válidas.
    Faz uma request leve à Voyager API e retorna o resultado.
    """
    li_at = os.getenv("LI_AT", "")
    jsessionid = os.getenv("JSESSIONID", "ajax:0")
    has_li_at = bool(li_at)

    if not has_li_at:
        return {
            "authenticated": False,
            "error": "LI_AT não definido no .env",
            "instructions": (
                "1. Abra o LinkedIn no browser\n"
                "2. F12 → Application → Cookies → www.linkedin.com\n"
                "3. Copie li_at e JSESSIONID para o .env\n"
                "4. Ou use POST /auth/update-cookies com os valores"
            ),
        }

    # Testa com uma request leve
    try:
        client = LinkedInClient(li_at=li_at, jsessionid=jsessionid)
        result = await client.search_jobs(keywords="python", count=1)
        return {
            "authenticated": True,
            "li_at_prefix": li_at[:20] + "...",
            "jsessionid": jsessionid,
            "test_query": "python",
            "jobs_found": result.total,
        }
    except HTTPException as e:
        return {
            "authenticated": False,
            "status_code": e.status_code,
            "error": e.detail,
            "instructions": (
                "Cookies expirados. Use POST /auth/update-cookies para atualizar."
            ),
        }


@app.post("/auth/update-cookies", tags=["System"], summary="Atualizar cookies no .env", dependencies=[Depends(verify_api_key)])
async def update_cookies(
    li_at: str = Query(..., description="Valor do cookie li_at"),
    jsessionid: str = Query("ajax:0", description="Valor do JSESSIONID (sem aspas)"),
):
    """
    Atualiza os cookies no arquivo `.env` sem precisar editar manualmente.

    Como obter os valores:
    1. Abra o LinkedIn logado no browser
    2. F12 → Application → Cookies → www.linkedin.com
    3. Copie `li_at` e `JSESSIONID`
    """
    try:
        set_key(ENV_PATH, "LI_AT", li_at)
        set_key(ENV_PATH, "JSESSIONID", jsessionid.strip('"'))
        # Recarrega as vars de ambiente
        load_dotenv(override=True)
        os.environ["LI_AT"] = li_at
        os.environ["JSESSIONID"] = jsessionid.strip('"')
        return {
            "ok": True,
            "message": "Cookies atualizados no .env com sucesso.",
            "li_at_prefix": li_at[:20] + "...",
            "jsessionid": jsessionid.strip('"'),
        }
    except Exception as e:
        raise HTTPException(500, f"Erro ao salvar no .env: {e}")


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

@app.get(
    "/jobs/search",
    response_model=JobSearchResponse,
    summary="Buscar vagas por keyword e localização",
    tags=["Jobs"],
    dependencies=[Depends(verify_api_key)],
)
async def search_jobs(
    keywords: str = Query(..., description="Termo de busca (ex: 'desenvolvedor python')"),
    geo_id: int = Query(106057199, description="ID geográfico. 106057199=Brasil, 103644278=USA"),
    start: int = Query(0, ge=0, description="Offset para paginação (0, 25, 50...)"),
    count: int = Query(25, ge=1, le=100, description="Vagas por página (máx 100)"),
    workplace_type: Optional[List[WorkplaceType]] = Query(
        None,
        description="Modalidade: 1=Presencial, 2=Remoto, 3=Híbrido. Aceita múltiplos: ?workplace_type=2&workplace_type=3"
    ),
    time_posted: Optional[TimePostedRange] = Query(
        None,
        description="Data do anúncio: DAY=24h, WEEK=7 dias, MONTH=30 dias"
    ),
    experience_level: Optional[List[ExperienceLevel]] = Query(
        None,
        description="Nível: 1=Estágio, 2=Júnior, 3=Pleno, 4=Sênior, 5=Diretor, 6=Executivo"
    ),
    commitment: Optional[List[JobCommitment]] = Query(
        None,
        description="Compromissos: 1=DEI/PCD, 2=Work-life, 3=Impacto social, 4=Carreira, 5=Sustentabilidade"
    ),
    job_type: Optional[List[JobType]] = Query(
        None,
        description="Tipo: F=Integral, P=Meio período, C=Contrato, T=Temporário, I=Estágio"
    ),
    easy_apply: Optional[bool] = Query(
        None,
        description="true = apenas Candidatura Simplificada (Easy Apply)"
    ),
    client: LinkedInClient = Depends(get_client),
):
    """
    Busca vagas no LinkedIn com filtros.

    ## Filtros disponíveis

    ### workplace_type — Modalidade
    | Valor | Significado |
    |-------|-------------|
    | `1` | Presencial |
    | `2` | Remoto |
    | `3` | Híbrido |

    ### time_posted — Data do anúncio
    | Valor | Período |
    |-------|---------|
    | `DAY` | Últimas 24 horas |
    | `WEEK` | Última semana |
    | `MONTH` | Último mês |

    ### experience_level — Nível de experiência
    | Valor | Nível |
    |-------|-------|
    | `1` | Estágio |
    | `2` | Júnior |
    | `3` | Pleno |
    | `4` | Sênior |
    | `5` | Diretor |
    | `6` | Executivo |
    """
    return await client.search_jobs(
        keywords=keywords,
        geo_id=geo_id,
        start=start,
        count=count,
        workplace_types=[w.value for w in workplace_type] if workplace_type else None,
        time_posted=time_posted.to_api_value() if time_posted else None,
        experience_levels=[e.value for e in experience_level] if experience_level else None,
        commitments=[c.value for c in commitment] if commitment else None,
        job_types=[j.value for j in job_type] if job_type else None,
        easy_apply=easy_apply,
    )


@app.post(
    "/jobs/multi-search",
    response_model=MultiSearchResponse,
    summary="Buscar múltiplos termos simultaneamente",
    tags=["Jobs"],
    dependencies=[Depends(verify_api_key)],
)
async def multi_search(
    body: MultiSearchRequest,
    client: LinkedInClient = Depends(get_client),
):
    """
    Executa várias buscas **em paralelo** e retorna resultados consolidados.

    - Máximo de 10 buscas por request
    - `deduplicate: true` remove vagas repetidas entre as buscas
    """
    # Semáforo: máx 3 requests simultâneas para não disparar rate-limit do LinkedIn
    sem = asyncio.Semaphore(3)

    async def bounded_search(s):
        async with sem:
            return await client.search_jobs(
                keywords=s.keywords,
                geo_id=s.geo_id,
                start=s.start,
                count=body.count,
                workplace_types=[w.value for w in s.workplace_types] if s.workplace_types else None,
                time_posted=s.time_posted.to_api_value() if s.time_posted else None,
                experience_levels=[e.value for e in s.experience_levels] if s.experience_levels else None,
                commitments=[c.value for c in s.commitments] if s.commitments else None,
                job_types=[j.value for j in s.job_types] if s.job_types else None,
                easy_apply=s.easy_apply,
            )

    tasks = [bounded_search(s) for s in body.searches]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    all_jobs = []
    seen_ids = set()
    errors = []

    for search, result in zip(body.searches, results):
        if isinstance(result, Exception):
            errors.append({"search": search.keywords, "error": str(result)})
            continue
        for job in result.jobs:
            if body.deduplicate and job.job_id in seen_ids:
                continue
            seen_ids.add(job.job_id)
            all_jobs.append(job)

    return MultiSearchResponse(
        total=len(all_jobs),
        jobs=all_jobs,
        errors=errors,
    )


@app.get(
    "/jobs/search/autocomplete",
    summary="Autocomplete para o campo de busca",
    tags=["Jobs"],
    dependencies=[Depends(verify_api_key)],
)
async def autocomplete(
    keywords: str = Query(..., min_length=2, description="Termo parcial (mín. 2 chars)"),
    client: LinkedInClient = Depends(get_client),
):
    """Retorna sugestões de autocomplete para o campo de busca de vagas."""
    return await client.typeahead(keywords=keywords)


@app.get(
    "/jobs/{job_id}",
    response_model=JobDetailResponse,
    summary="Detalhes de uma vaga específica",
    tags=["Jobs"],
    dependencies=[Depends(verify_api_key)],
)
async def get_job_detail(
    job_id: int,
    client: LinkedInClient = Depends(get_client),
):
    """
    Retorna os detalhes completos de uma vaga: descrição, skills, benefícios.

    O `job_id` está disponível no campo `job_id` de qualquer resultado de busca,
    ou na URL do LinkedIn: `linkedin.com/jobs/view/**4409251893**/`
    """
    return await client.get_job_detail(job_id=job_id)

if __name__ == "__main__":
    import uvicorn
    # Usa a porta definida no .env ou 8000 como fallback
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("api.main:app", host="0.0.0.0", port=port, reload=True)
