"""Schemas Pydantic para request/response."""

from pydantic import BaseModel, Field
from typing import Optional, List, Any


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
    work_type: Optional[str] = None  # REMOTE, ON_SITE, HYBRID
    employment_type: Optional[str] = None  # FULL_TIME, PART_TIME, CONTRACT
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
    jobs: List[JobCard]


# ---------------------------------------------------------------------------
# Job detail
# ---------------------------------------------------------------------------


class JobDetail(JobCard):
    # description já herdado de JobCard — apenas adiciona campos extras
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
