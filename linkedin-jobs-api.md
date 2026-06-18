# LinkedIn Jobs API — Reverse Engineering

Data: 2026-06-18
Capturado via: Claude in Chrome (interceptação de rede real)

---

## Base URL

```
https://www.linkedin.com/voyager/api/
```

Toda a API usa o padrão **Voyager API** interno do LinkedIn (não documentada publicamente).

---

## 1. LISTA DE VAGAS (Job Cards)

### Endpoint principal

```
GET https://www.linkedin.com/voyager/api/voyagerJobsDashJobCards
  ?decorationId=com.linkedin.voyager.dash.deco.jobs.search.JobSearchCardsCollection-220
  &count=25
  &q=jobSearch
  &query=(
      origin:JOB_SEARCH_PAGE_SEARCH_BUTTON,
      keywords:desenvolvedor,
      locationUnion:(geoId:106057199),
      spellCorrectionEnabled:true
    )
  &start=0
```

**Parâmetros importantes:**
| Parâmetro | Descrição | Exemplo |
|-----------|-----------|---------|
| `keywords` | Termo de busca | `desenvolvedor` |
| `geoId` | ID da localização | `106057199` (Brasil) |
| `count` | Vagas por página | `25` |
| `start` | Offset para paginação | `0`, `25`, `50`... |
| `origin` | Origem da busca | `JOB_SEARCH_PAGE_SEARCH_BUTTON` |

**Paginação:** incrementar `start` de 25 em 25.

---

## 2. FILTROS DE BUSCA

```
GET https://www.linkedin.com/voyager/api/voyagerJobsDashSearchFilterClustersResource
  ?decorationId=com.linkedin.voyager.dash.deco.search.SearchFilterCluster-44
  &q=filters
  &query=(
      origin:JOB_SEARCH_PAGE_SEARCH_BUTTON,
      keywords:desenvolvedor,
      locationUnion:(geoId:106057199),
      spellCorrectionEnabled:true
    )
```

Retorna clusters de filtros disponíveis (Data do anúncio, Nível de experiência, etc.)

---

## 3. DETALHES DE UMA VAGA (GraphQL)

O LinkedIn usa GraphQL para a maioria dos detalhes. O padrão é:

```
GET https://www.linkedin.com/voyager/api/graphql
  ?variables=(
      cardSectionTypes:List(<SECTION>),
      jobPostingUrn:urn%3Ali%3Afsd_jobPosting%3A<JOB_ID>,
      includeSecondaryActionsV2:true,
      jobDetailsContext:(isJobSearch:true)
    )
  &queryId=voyagerJobsDashJobPostingDetailSections.77cb64956921ef397a36de4f7f8bce47
```

**Sections disponíveis** (cada uma é uma request separada):
| Section | Conteúdo |
|---------|----------|
| `TOP_CARD,HOW_YOU_FIT_CARD` | Título, empresa, localização |
| `JOB_DESCRIPTION_CARD` | Descrição completa da vaga |
| `JOB_SEGMENT_ATTRIBUTES_CARD` | Tipo (presencial/remoto), jornada |
| `COMPANY_CARD` | Dados da empresa |
| `COMPANY_INSIGHTS_CARD` | Insights sobre a empresa |
| `HIRING_TEAM_CARD,CONNECTIONS_CARD` | Recrutador e conexões |
| `SALARY_CARD` | Faixa salarial |
| `BENEFITS_CARD` | Benefícios |
| `HOW_YOU_MATCH_CARD` | Match de competências |
| `JOB_APPLICANT_INSIGHTS` | Insights dos candidatos |
| `INTERVIEW_PREP_CARD` | Prep para entrevista |
| `RECOMMENDED_ACTIONS_CARD` | Ações recomendadas |
| `UPSELL_SECTION_CARD` | Upsell Premium |
| `BANNER_CARD` | Banner |
| `MARKETPLACE_PROMO_CARD` | Promo |

**Prefetch de job cards em lote:**
```
GET https://www.linkedin.com/voyager/api/graphql
  ?variables=(
      jobCardPrefetchQuery:(
        jobUseCase:JOB_DETAILS,
        prefetchJobPostingCardUrns:List(
          urn%3Ali%3Afsd_jobPostingCard%3A%28<JOB_ID>%2CJOB_DETAILS%29,
          ...
        ),
        count:5
      ),
      jobDetailsContext:(isJobSearch:true)
    )
  &queryId=voyagerJobsDashJobCards.9c135b2568ee44623733b4a578d25279
```

---

## 4. INFO BÁSICA DE UMA VAGA

```
GET https://www.linkedin.com/voyager/api/graphql
  ?variables=(jobPostingUrn:urn%3Ali%3Afsd_jobPosting%3A<JOB_ID>)
  &queryId=voyagerJobsDashJobPostings.891aed7916d7453a37e4bbf5f1f60de4
```

---

## 5. TYPEAHEAD / AUTOCOMPLETE DE PESQUISA

```
GET https://www.linkedin.com/voyager/api/graphql
  ?includeWebMetadata=true
  &variables=(keywords:desenvolvedor,query:(typeaheadUseCase:JOBS))
  &queryId=voyagerSearchDashReusableTypeahead.8e8044084ca0d35bea91f181d7b0688c
```

---

## 6. HISTÓRICO DE BUSCAS

```
POST https://www.linkedin.com/voyager/api/voyagerJobsDashJobSearchHistories
  ?action=addFromQuery
```

Registra a busca no histórico do usuário.

---

## 7. PREFERÊNCIAS DO JOB SEEKER

```
GET https://www.linkedin.com/voyager/api/voyagerJobsDashJobSeekerPreferences
  ?decorationId=com.linkedin.voyager.dash.deco.jobs.FullJobSeekerPreference-8
```

---

## 8. EQUIPE DE CONTRATAÇÃO (Social Hirers)

```
GET https://www.linkedin.com/voyager/api/voyagerHiringDashJobHiringSocialHirersCards
  ?decorationId=com.linkedin.voyager.dash.deco.hiring.FullJobHiringSocialHirersCard-9
  &jobPosting=urn%3Ali%3Afsd_jobPosting%3A<JOB_ID>
  &q=jobPosting
  &start=0
```

---

## Estrutura de URNs

- **Job posting:** `urn:li:fsd_jobPosting:<JOB_ID>`
- **Job posting card:** `urn:li:fsd_jobPostingCard:(<JOB_ID>,JOB_DETAILS)`
- **Company:** `urn:li:fsd_company:<COMPANY_ID>`
- **Profile:** `urn:li:fsd_profile:<PROFILE_ID>`

---

## URL da página de busca (frontend)

```
https://www.linkedin.com/jobs/search/
  ?keywords=<termo>
  &geoId=<geo_id>
  &currentJobId=<job_id>
  &origin=JOB_SEARCH_PAGE_SEARCH_BUTTON
  &refresh=true
```

---

## Headers necessários

Para replicar as requests via script, é necessário:
- Cookie de sessão (`li_at`, `JSESSIONID`, etc.)
- `csrf-token` (do cookie `JSESSIONID`)
- `User-Agent` do browser
- `X-Li-Lang: pt_BR`
- `X-RestLi-Protocol-Version: 2.0.0`
