"""Schemas Pydantic para request/response."""

from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


# ---------------------------------------------------------------------------
# Filter enums (valores reais da Voyager API — capturados via browser)
# ---------------------------------------------------------------------------

class WorkplaceType(str, Enum):
    """
    Modalidade de trabalho.
    Mapeado de selectedFilters:(workplaceType:List(<valor>))
    """
    ON_SITE = "1"   # Presencial
    REMOTE  = "2"   # Remoto
    HYBRID  = "3"   # Híbrido


class TimePostedRange(str, Enum):
    """
    Data do anúncio.
    Use o nome amigável: DAY, WEEK, MONTH.
    Internamente mapeado para selectedFilters:(timePostedRange:List(<valor_api>))
    """
    DAY   = "DAY"    # Últimas 24 horas
    WEEK  = "WEEK"   # Última semana (7 dias)
    MONTH = "MONTH"  # Último mês (30 dias)

    def to_api_value(self) -> str:
        return {"DAY": "r86400", "WEEK": "r604800", "MONTH": "r2592000"}[self.value]


class ExperienceLevel(str, Enum):
    """
    Nível de experiência.
    Mapeado de selectedFilters:(experienceLevel:List(<valor>))
    """
    INTERNSHIP   = "1"  # Estágio
    ENTRY        = "2"  # Júnior / Entry Level
    ASSOCIATE    = "3"  # Pleno / Associate
    MID_SENIOR   = "4"  # Sênior
    DIRECTOR     = "5"  # Diretor
    EXECUTIVE    = "6"  # Executivo / C-Level


class JobCommitment(str, Enum):
    """
    Compromissos da empresa.
    Mapeado de selectedFilters:(commitments:List(<valor>))
    URL param: f_CM=<valor>

    Descoberto via interceptação de rede (jun/2026):
      f_CM=1 → Diversidade, equidade e inclusão (DEI) — mais próximo de PCD no LinkedIn
    """
    DIVERSITY_INCLUSION = "1"  # Diversidade, equidade e inclusão (DEI) — inclui vagas PCD
    WORK_LIFE_BALANCE   = "2"  # Equilíbrio entre vida pessoal e profissional
    SOCIAL_IMPACT       = "3"  # Impacto social
    CAREER_GROWTH       = "4"  # Plano de carreira e aprendizagem
    SUSTAINABILITY      = "5"  # Sustentabilidade ambiental


class JobType(str, Enum):
    """
    Tipo de contratação.
    Mapeado de selectedFilters:(jobType:List(<valor>))
    """
    FULL_TIME   = "F"  # Tempo integral
    PART_TIME   = "P"  # Meio período
    CONTRACT    = "C"  # Contrato
    TEMPORARY   = "T"  # Temporário
    VOLUNTEER   = "V"  # Voluntário
    INTERNSHIP  = "I"  # Estágio
    OTHER       = "O"  # Outro


# ---------------------------------------------------------------------------
# Job models
# ---------------------------------------------------------------------------

class JobCompany(BaseModel):
    name: Optional[str] = None
    logo_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    company_id: Optional[str] = None


class JobLocation(BaseModel):
    city: Optional[str] = None
    country: Optional[str] = None
    geo_id: Optional[str] = None
    display: Optional[str] = None


class JobCard(BaseModel):
    job_id: str
    title: Optional[str] = None
    company: Optional[JobCompany] = None
    location: Optional[JobLocation] = None
    posted_at: Optional[str] = None
    apply_url: Optional[str] = None
    work_type: Optional[str] = None
    employment_type: Optional[str] = None
    is_promoted: Optional[bool] = None
    easy_apply: Optional[bool] = None
    applicant_count: Optional[str] = None
    salary: Optional[str] = None
    description: Optional[str] = None


class JobSearchResponse(BaseModel):
    total: int
    start: int
    count: int
    keywords: str
    filters_applied: dict = {}
    jobs: List[JobCard]


# ---------------------------------------------------------------------------
# Job detail
# ---------------------------------------------------------------------------

class JobDetail(JobCard):
    skills: List[str] = []
    benefits: List[str] = []
    hiring_team: List[dict] = []
    company_insights: Optional[dict] = None


class JobDetailResponse(BaseModel):
    job: JobDetail


# ---------------------------------------------------------------------------
# Multi-search
# ---------------------------------------------------------------------------

class SearchItem(BaseModel):
    keywords: str = Field(..., description="Termo de busca")
    geo_id: int = Field(106057199, description="ID geográfico")
    start: int = Field(0, ge=0, description="Offset")
    workplace_types: Optional[List[WorkplaceType]] = Field(
        None, description="Modalidades: 1=Presencial, 2=Remoto, 3=Híbrido"
    )
    time_posted: Optional[TimePostedRange] = Field(
        None, description="Data do anúncio: DAY=24h, WEEK=7d, MONTH=30d"
    )
    experience_levels: Optional[List[ExperienceLevel]] = Field(
        None, description="Nível: 1=Estágio, 2=Júnior, 3=Pleno, 4=Sênior, 5=Diretor, 6=Executivo"
    )
    commitments: Optional[List[JobCommitment]] = Field(
        None, description="Compromissos: 1=DEI/PCD, 2=Work-life balance, 3=Impacto social, 4=Carreira, 5=Sustentabilidade"
    )
    job_types: Optional[List[JobType]] = Field(
        None, description="Tipo: F=Integral, P=Meio período, C=Contrato, T=Temporário, I=Estágio"
    )
    easy_apply: Optional[bool] = Field(
        None, description="Apenas vagas com Candidatura Simplificada (Easy Apply)"
    )


class MultiSearchRequest(BaseModel):
    searches: List[SearchItem] = Field(
        ..., min_length=1, max_length=10, description="Lista de buscas (máx 10)"
    )
    count: int = Field(25, ge=1, le=100, description="Vagas por busca")
    deduplicate: bool = Field(True, description="Remove vagas duplicadas entre buscas")


class MultiSearchResponse(BaseModel):
    total: int
    jobs: List[JobCard]
    errors: List[dict] = []
