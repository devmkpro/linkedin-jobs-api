"""
Cliente assíncrono para a Voyager API interna do LinkedIn.
Estrutura JSON reversiamente engenheirada via interceptação real do browser (jun/2026).

Fluxo de busca descoberto:
  1. GET voyagerJobsDashJobCards  → retorna IDs das vagas (included com dados básicos)
  2. GET graphql prefetch          → retorna dados ricos (título, empresa, local, descrição)
"""

import asyncio
import httpx
import re
from typing import Optional
from fastapi import HTTPException

from .schemas import (
    JobCard, JobCompany, JobLocation,
    JobSearchResponse, JobDetail, JobDetailResponse,
)

BASE = "https://www.linkedin.com/voyager/api"

HEADERS_BASE = {
    "Accept": "application/vnd.linkedin.normalized+json+2.1",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "X-Li-Lang": "pt_BR",
    "X-RestLi-Protocol-Version": "2.0.0",
    "X-Li-Track": (
        '{"clientVersion":"1.13.16613","mpVersion":"1.13.16613",'
        '"osName":"web","timezoneOffset":-3,"timezone":"America/Sao_Paulo",'
        '"deviceFormFactor":"DESKTOP","mpName":"voyager-web","displayDensity":1,'
        '"displayWidth":1280,"displayHeight":800}'
    ),
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.linkedin.com/jobs/search/",
    "Origin": "https://www.linkedin.com",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}

# QueryIds capturados via interceptação de rede
QID_JOB_CARDS_PREFETCH = "voyagerJobsDashJobCards.9c135b2568ee44623733b4a578d25279"
QID_JOB_DETAIL_SECTIONS = "voyagerJobsDashJobPostingDetailSections.77cb64956921ef397a36de4f7f8bce47"
QID_JOB_POSTING = "voyagerJobsDashJobPostings.891aed7916d7453a37e4bbf5f1f60de4"
QID_TYPEAHEAD = "voyagerSearchDashReusableTypeahead.8e8044084ca0d35bea91f181d7b0688c"


def _urn_id(urn: str | None) -> str | None:
    """Extrai o ID numérico do final de uma URN."""
    if not urn:
        return None
    m = re.search(r":(\d+)$", urn)
    return m.group(1) if m else None


def _build_included_map(data: dict) -> dict:
    """Constrói mapa entityUrn → objeto a partir de 'included'."""
    return {
        item["entityUrn"]: item
        for item in data.get("included", [])
        if isinstance(item, dict) and "entityUrn" in item
    }


def _ms_to_iso(ms: int | None) -> str | None:
    """Converte timestamp em milissegundos para string ISO 8601."""
    if not ms:
        return None
    import datetime
    return datetime.datetime.utcfromtimestamp(ms / 1000).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# Parser da resposta de prefetch (dados ricos)
# ---------------------------------------------------------------------------

def _parse_rich_posting(posting: dict, inc: dict) -> JobCard:
    """
    Faz parsing de um fsd_jobPosting com dados ricos (companyDetails, *location,
    *jobWorkplaceTypes) retornado pelo endpoint graphql prefetch.
    """
    job_id = _urn_id(posting.get("entityUrn")) or ""

    title = posting.get("title")

    # Empresa via companyDetails → *company → fsd_company
    company_name = None
    company_id = None
    company_logo = None
    company_details = posting.get("companyDetails") or {}
    job_company = company_details.get("jobCompany") or {}
    company_urn = job_company.get("*company")
    if company_urn and company_urn in inc:
        co = inc[company_urn]
        company_name = co.get("name")
        company_id = _urn_id(co.get("entityUrn"))
        # Logo: logo.image.rootUrl ou logo.vectorImage.rootUrl
        logo_obj = co.get("logo") or {}
        img = logo_obj.get("image") or logo_obj.get("vectorImage") or {}
        company_logo = img.get("rootUrl")
    # Fallback: rawCompanyName
    if not company_name:
        company_name = job_company.get("rawCompanyName")

    # Localização via *location → fsd_geo
    location_display = None
    location_urn = posting.get("*location")
    if location_urn and location_urn in inc:
        geo = inc[location_urn]
        location_display = (
            geo.get("defaultLocalizedName")
            or geo.get("fullLocalizedName")
        )

    # Workplace type via *jobWorkplaceTypes → WorkplaceType
    work_type = None
    wpt_urns = posting.get("*jobWorkplaceTypes") or []
    if wpt_urns:
        wpt_urn = wpt_urns[0] if isinstance(wpt_urns, list) else wpt_urns
        wpt_obj = inc.get(wpt_urn) or {}
        work_type = wpt_obj.get("localizedName")  # "Remote", "On-site", "Hybrid"

    # Data de publicação
    posted_at = _ms_to_iso(posting.get("createdAt"))

    # Descrição curta (para JobCard sem detalhes)
    desc_urn = posting.get("description")
    description = None
    if isinstance(desc_urn, str) and desc_urn in inc:
        desc_obj = inc[desc_urn]
        text_obj = desc_obj.get("text") or {}
        description = text_obj.get("text")
    elif isinstance(desc_urn, dict):
        text_obj = desc_urn.get("text") or {}
        description = text_obj.get("text") if isinstance(text_obj, dict) else text_obj

    apply_url = f"https://www.linkedin.com/jobs/view/{job_id}/" if job_id else None

    return JobCard(
        job_id=job_id,
        title=title,
        company=JobCompany(
            name=company_name,
            logo_url=company_logo,
            company_id=company_id,
        ),
        location=JobLocation(display=location_display),
        posted_at=posted_at,
        apply_url=apply_url,
        work_type=work_type,
        description=description,
    )


# ---------------------------------------------------------------------------
# Cliente principal
# ---------------------------------------------------------------------------

class LinkedInClient:
    def __init__(self, li_at: str, jsessionid: str = "ajax:0", use_browser_proxy: bool = False):
        self.li_at = li_at
        self._csrf = jsessionid.strip('"')
        # use_browser_proxy=True → usa o Chrome aberto como proxy (ignora li_at)
        self.use_browser_proxy = use_browser_proxy

    def _headers(self) -> dict:
        h = dict(HEADERS_BASE)
        h["Cookie"] = f'li_at={self.li_at}; JSESSIONID="{self._csrf}"'
        h["Csrf-Token"] = self._csrf
        return h

    async def _get(
        self,
        url: str,
        params: dict | None = None,
        raw_url: bool = False,
        _retry: int = 0,
    ) -> dict:
        """
        Modos:
          - use_browser_proxy=False (padrão): httpx direto com li_at do .env
          - use_browser_proxy=True: delega ao Chrome via CDP (não precisa de li_at)

        raw_url=True: url já contém a query string literal (parênteses não codificados).
        O LinkedIn rejeita %28%29 com HTTP 400.

        Retry automático em 429/503 com backoff exponencial (máx 3 tentativas).
        """
        if self.use_browser_proxy:
            from browser_proxy import browser_fetch_json
            try:
                return await browser_fetch_json(url)
            except RuntimeError as e:
                raise HTTPException(503, f"Browser proxy falhou: {e}")

        async with httpx.AsyncClient(timeout=30, follow_redirects=True, verify=False) as c:
            r = await c.get(url, headers=self._headers())

        # Retry em rate-limit ou erro temporário (máx 3x, backoff 2s/4s/8s)
        if r.status_code in (429, 503) and _retry < 3:
            wait = 2 ** (_retry + 1)
            await asyncio.sleep(wait)
            return await self._get(url, params, raw_url, _retry + 1)

        if r.status_code == 401:
            raise HTTPException(
                401,
                "Cookie li_at inválido ou expirado. "
                "Use POST /auth/update-cookies com os novos valores do browser.",
            )
        if r.status_code == 403:
            raise HTTPException(
                403,
                "Acesso negado pelo LinkedIn (possível rate-limit ou CSRF expirado). "
                "Aguarde 1-2 minutos e tente novamente. "
                "Se persistir, use POST /auth/update-cookies para renovar os cookies.",
            )
        if r.status_code == 429:
            raise HTTPException(429, "Rate limit do LinkedIn esgotado. Aguarde alguns minutos.")
        if r.status_code not in (200, 201):
            raise HTTPException(502, f"LinkedIn retornou status {r.status_code}.")

        try:
            return r.json()
        except Exception:
            raise HTTPException(502, "Resposta não-JSON do LinkedIn.")

    # ------------------------------------------------------------------
    # Etapa 1: buscar IDs das vagas
    # ------------------------------------------------------------------

    def _build_selected_filters(
        self,
        workplace_types: list[str] | None = None,
        time_posted: str | None = None,
        experience_levels: list[str] | None = None,
        commitments: list[str] | None = None,
        job_types: list[str] | None = None,
        easy_apply: bool | None = None,
    ) -> str:
        """
        Monta o bloco selectedFilters:(...) para a query da Voyager API.

        Valores descobertos via interceptação de rede (jun/2026):
          workplaceType   : 1=Presencial, 2=Remoto, 3=Híbrido
          timePostedRange : r86400=24h, r604800=7d, r2592000=30d
          experienceLevel : 1=Estágio, 2=Júnior, 3=Pleno, 4=Sênior, 5=Diretor, 6=Executivo
          commitments     : 1=DEI/PCD, 2=Work-life, 3=Impacto social, 4=Carreira, 5=Sustentabilidade
          jobType         : F=Integral, P=MeioPeriodo, C=Contrato, T=Temporário, V=Voluntário, I=Estágio
          easyApply       : true = Candidatura Simplificada

        Retorna string vazia se nenhum filtro for passado.
        """
        parts = []
        if time_posted and time_posted != "":
            parts.append(f"timePostedRange:List({time_posted})")
        if workplace_types:
            parts.append(f"workplaceType:List({','.join(str(v) for v in workplace_types)})")
        if experience_levels:
            parts.append(f"experienceLevel:List({','.join(str(v) for v in experience_levels)})")
        if commitments:
            parts.append(f"commitments:List({','.join(str(v) for v in commitments)})")
        if job_types:
            parts.append(f"jobType:List({','.join(str(v) for v in job_types)})")
        if easy_apply:
            parts.append("easyApply:List(true)")
        if not parts:
            return ""
        return f",selectedFilters:({','.join(parts)})"

    async def _fetch_job_ids(
        self,
        keywords: str,
        geo_id: int,
        start: int,
        count: int,
        workplace_types: list[str] | None = None,
        time_posted: str | None = None,
        experience_levels: list[str] | None = None,
        commitments: list[str] | None = None,
        job_types: list[str] | None = None,
        easy_apply: bool | None = None,
    ) -> tuple[list[str], int]:
        """
        Usa voyagerJobsDashJobCards para obter os URNs das vagas.
        Retorna (lista_de_job_ids, total).
        IMPORTANTE: a query é passada literal (parênteses não codificados) —
        o LinkedIn rejeita %28%29 com HTTP 400.
        """
        import urllib.parse
        kw_safe = urllib.parse.quote(keywords, safe="")
        selected = self._build_selected_filters(
            workplace_types=workplace_types,
            time_posted=time_posted,
            experience_levels=experience_levels,
            commitments=commitments,
            job_types=job_types,
            easy_apply=easy_apply,
        )
        # origin muda quando há filtros ativos
        origin = "JOB_SEARCH_PAGE_JOB_FILTER" if selected else "JOB_SEARCH_PAGE_SEARCH_BUTTON"
        query = (
            f"(origin:{origin},"
            f"keywords:{kw_safe},"
            f"locationUnion:(geoId:{geo_id})"
            f"{selected},"
            f"spellCorrectionEnabled:true)"
        )
        decoration = "com.linkedin.voyager.dash.deco.jobs.search.JobSearchCardsCollection-220"
        raw = (
            f"{BASE}/voyagerJobsDashJobCards"
            f"?decorationId={decoration}"
            f"&count={count}"
            f"&q=jobSearch"
            f"&query={query}"
            f"&start={start}"
        )
        data = await self._get(raw, raw_url=True)

        inc = _build_included_map(data)
        # IDs vêm de fsd_jobPosting no included
        job_ids = [
            _urn_id(v["entityUrn"])
            for v in inc.values()
            if "fsd_jobPosting:" in v.get("entityUrn", "")
            and _urn_id(v["entityUrn"])
        ]

        total = data.get("paging", {}).get("total", len(job_ids))
        return job_ids, total

    # ------------------------------------------------------------------
    # Etapa 2: enriquecer com dados ricos via graphql prefetch
    # ------------------------------------------------------------------

    async def _fetch_rich_cards(self, job_ids: list[str]) -> list[JobCard]:
        """
        Usa o endpoint graphql prefetch para obter título, empresa, localização,
        workplace type e descrição de até N vagas de uma vez.
        """
        if not job_ids:
            return []

        urns = ",".join(
            f"urn%3Ali%3Afsd_jobPostingCard%3A%28{jid}%2CJOB_DETAILS%29"
            for jid in job_ids
        )
        variables = (
            f"(jobPostingDetailDescription_start:0,"
            f"jobPostingDetailDescription_count:5,"
            f"jobCardPrefetchQuery:("
            f"jobUseCase:JOB_DETAILS,"
            f"prefetchJobPostingCardUrns:List({urns}),"
            f"count:{len(job_ids)}"
            f"),jobDetailsContext:(isJobSearch:true))"
        )

        raw = f"{BASE}/graphql?variables={variables}&queryId={QID_JOB_CARDS_PREFETCH}"
        data = await self._get(raw, raw_url=True)

        inc = _build_included_map(data)

        cards = []
        for v in inc.values():
            if "fsd_jobPosting:" not in v.get("entityUrn", ""):
                continue
            # Só processa postings com dados ricos (companyDetails)
            if not v.get("companyDetails") and not v.get("title"):
                continue
            card = _parse_rich_posting(v, inc)
            if card.job_id:
                cards.append(card)

        return cards

    # ------------------------------------------------------------------
    # API pública: search_jobs
    # ------------------------------------------------------------------

    async def search_jobs(
        self,
        keywords: str,
        geo_id: int = 106057199,
        start: int = 0,
        count: int = 25,
        workplace_types: list[str] | None = None,
        time_posted: str | None = None,
        experience_levels: list[str] | None = None,
        commitments: list[str] | None = None,
        job_types: list[str] | None = None,
        easy_apply: bool | None = None,
    ) -> JobSearchResponse:
        job_ids, total = await self._fetch_job_ids(
            keywords, geo_id, start, count,
            workplace_types=workplace_types,
            time_posted=time_posted,
            experience_levels=experience_levels,
            commitments=commitments,
            job_types=job_types,
            easy_apply=easy_apply,
        )

        # Etapa 2: enriquecer (em lotes de 25, delay entre lotes para evitar rate-limit)
        batch_size = 25
        all_cards: list[JobCard] = []
        for i, batch_start in enumerate(range(0, len(job_ids), batch_size)):
            if i > 0:
                await asyncio.sleep(0.5)  # 500ms entre lotes
            batch = job_ids[batch_start : batch_start + batch_size]
            cards = await self._fetch_rich_cards(batch)
            all_cards.extend(cards)

        # Preservar a ordem original dos IDs
        order = {jid: idx for idx, jid in enumerate(job_ids)}
        all_cards.sort(key=lambda c: order.get(c.job_id, 999))

        filters_applied = {}
        if workplace_types:    filters_applied["workplace_types"] = workplace_types
        if time_posted:        filters_applied["time_posted"] = time_posted
        if experience_levels:  filters_applied["experience_levels"] = experience_levels
        if commitments:        filters_applied["commitments"] = commitments
        if job_types:          filters_applied["job_types"] = job_types
        if easy_apply:         filters_applied["easy_apply"] = easy_apply

        return JobSearchResponse(
            total=total,
            start=start,
            count=count,
            keywords=keywords,
            filters_applied=filters_applied,
            jobs=all_cards,
        )

    # ------------------------------------------------------------------
    # API pública: get_job_detail
    # ------------------------------------------------------------------

    async def get_job_detail(self, job_id: int) -> JobDetailResponse:
        """Retorna detalhes completos de uma vaga (descrição completa, skills, etc)."""
        # Busca dados ricos via prefetch
        cards = await self._fetch_rich_cards([str(job_id)])
        base = cards[0] if cards else JobCard(job_id=str(job_id))

        # Busca sections adicionais (descrição completa, empresa, salário)
        urn_enc = f"urn%3Ali%3Afsd_jobPosting%3A{job_id}"
        sections_vars = (
            f"(cardSectionTypes:List("
            f"TOP_CARD,HOW_YOU_FIT_CARD,JOB_DESCRIPTION_CARD,"
            f"JOB_SEGMENT_ATTRIBUTES_CARD,COMPANY_CARD,SALARY_CARD,BENEFITS_CARD),"
            f"jobPostingUrn:{urn_enc},"
            f"includeSecondaryActionsV2:true,"
            f"jobDetailsContext:(isJobSearch:true))"
        )
        raw_sections = f"{BASE}/graphql?variables={sections_vars}&queryId={QID_JOB_DETAIL_SECTIONS}"
        sections_data = await self._get(raw_sections, raw_url=True)

        inc = _build_included_map(sections_data)

        # Extrair descrição longa
        description = base.description
        for v in inc.values():
            if "JobDescription" in v.get("$type", ""):
                text_obj = v.get("text") or {}
                txt = text_obj.get("text") if isinstance(text_obj, dict) else None
                if txt and len(txt) > (len(description or "") ):
                    description = txt

        # Extrair skills
        skills = [
            v.get("name") or v.get("localizedName")
            for v in inc.values()
            if "skill" in v.get("$type", "").lower()
            and (v.get("name") or v.get("localizedName"))
        ]

        # Extrair benefícios
        benefits = [
            v.get("localizedName") or v.get("name")
            for v in inc.values()
            if "benefit" in v.get("$type", "").lower()
            and (v.get("localizedName") or v.get("name"))
        ]

        base_data = base.model_dump()
        base_data["description"] = description  # sobrescreve com a versão completa
        job = JobDetail(
            **base_data,
            skills=skills[:20],
            benefits=benefits[:20],
        )
        return JobDetailResponse(job=job)

    # ------------------------------------------------------------------
    # API pública: typeahead
    # ------------------------------------------------------------------

    async def typeahead(self, keywords: str) -> dict:
        import urllib.parse
        kw = urllib.parse.quote(keywords, safe="")
        # Query sem encode nos parênteses (mesmo padrão do search)
        raw = (
            f"{BASE}/graphql"
            f"?includeWebMetadata=true"
            f"&variables=(keywords:{kw},query:(typeaheadUseCase:JOBS))"
            f"&queryId={QID_TYPEAHEAD}"
        )
        data = await self._get(raw, raw_url=True)
        suggestions = []
        for item in data.get("included", []):
            text = item.get("text") or item.get("displayText")
            if text and isinstance(text, str):
                suggestions.append(text)
        return {"keywords": keywords, "suggestions": list(dict.fromkeys(suggestions))[:10]}
