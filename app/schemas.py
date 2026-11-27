from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field


class LinkAnalysisRequest(BaseModel):
    url: str = Field(..., examples=["https://example.com"])
    force_refresh: bool = False


class Competitor(BaseModel):
    name: str
    website: str
    main_service: str
    target_market: str
    key_strength: str
    strengths: list[str]
    weaknesses_or_gaps: list[str]
    opportunity_vs_competitor: str
    source: str = "ai_suggestion"


class ComparisonRow(BaseModel):
    attribute: str
    your_brand: str
    competitors: dict[str, str]


class CompetitorAnalysis(BaseModel):
    brand_overview: str
    main_category: str
    main_products_services: list[str]
    target_market: str
    key_strength: str
    competitors: list[Competitor]
    comparison_table: list[ComparisonRow]
    strengths: list[str]
    opportunities: list[str]


class SearchQuery(BaseModel):
    query: str
    platforms: list[str]
    intent: str
    business_relevance: str
    target_audience: str
    search_volume: None = None


class SEOImprovements(BaseModel):
    primary_keyword: str
    secondary_keywords: list[str]
    long_tail_keywords: list[str]
    business_keywords: list[str]
    recommended_title: str
    title_structure: str
    meta_description: str
    issues_found: list[str]
    supporting_content: list[dict]


class Service(BaseModel):
    name: str
    description: str
    target_industry: str
    target_customer: str
    main_benefit: str
    source: str


class TargetAudience(BaseModel):
    primary_audience: list[str]
    secondary_audience: list[str]
    industries: list[str]
    business_types: list[str]
    customer_profiles: list[str]
    geographic_focus: str
    customer_needs: list[str]
    customer_challenges: list[str]
    interests: list[str]
    recommended_segments: list[dict]


class Brand(BaseModel):
    name: str
    category: str
    summary: str


class Analysis(BaseModel):
    competitor_analysis: CompetitorAnalysis
    target_search_queries: list[SearchQuery]
    seo_improvements: SEOImprovements
    top_services: list[Service]
    target_audience: TargetAudience


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


class Metadata(BaseModel):
    llm_model: str
    pages_analyzed: list[str]
    content_chars_sent: int
    usage: Usage
    total_time_ms: int
    cached: bool
    analyzed_at: str


class LinkAnalysisResponse(BaseModel):
    success: Literal[True] = True
    website: str
    brand: Brand
    analysis: Analysis
    metadata: Metadata


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    success: Literal[False] = False
    website: str | None = None
    error: ErrorBody
