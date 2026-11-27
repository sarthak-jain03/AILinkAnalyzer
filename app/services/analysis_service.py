from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from app.schemas import (
    Analysis, Brand, LinkAnalysisResponse, Metadata, SearchQuery,
    SEOImprovements, Service, TargetAudience, Usage,
)
from app.services.competitor_service import build_competitor_analysis
from app.services.llm_service import call_llm
from app.services.website_extractor import SiteContent, extract_website
from app.utils.validators import validate_url

logger = logging.getLogger(__name__)

_cache: dict[str, tuple[float, LinkAnalysisResponse]] = {}
CACHE_TTL = 3600 * 6

PLATFORM_MAP = {
    "google": "Google", "facebook": "Facebook", "instagram": "Instagram",
    "linkedin": "LinkedIn", "x": "X", "twitter": "X",
}


def _fix_platforms(platforms: list) -> list[str]:
    result = []
    for p in platforms:
        mapped = PLATFORM_MAP.get(str(p).strip().lower())
        if mapped and mapped not in result:
            result.append(mapped)
    return result or ["Google"]


def _assemble(url: str, content: SiteContent, llm_data: dict, llm_meta: dict) -> LinkAnalysisResponse:
    brand_data = llm_data.get("brand", {})
    brand = Brand(
        name=brand_data.get("name", "Unknown"),
        category=brand_data.get("category", ""),
        summary=brand_data.get("summary", ""),
    )

    all_text = " ".join(" ".join(p.text_lines) for p in content.pages)
    ca = llm_data.get("competitor_analysis", {})
    comp_analysis = build_competitor_analysis(ca, brand.name, all_text)

    raw_queries = llm_data.get("target_search_queries", [])[:5]
    queries = [
        SearchQuery(
            query=q.get("query", ""),
            platforms=_fix_platforms(q.get("platforms", [])),
            intent=q.get("intent", ""),
            business_relevance=q.get("business_relevance", ""),
            target_audience=q.get("target_audience", ""),
        )
        for q in raw_queries
    ]

    seo = llm_data.get("seo_improvements", {})
    seo_out = SEOImprovements(
        primary_keyword=seo.get("primary_keyword", ""),
        secondary_keywords=seo.get("secondary_keywords", []),
        long_tail_keywords=seo.get("long_tail_keywords", []),
        business_keywords=seo.get("business_keywords", []),
        recommended_title=seo.get("recommended_title", ""),
        title_structure=seo.get("title_structure", ""),
        meta_description=seo.get("meta_description", ""),
        issues_found=seo.get("issues_found", []),
        supporting_content=seo.get("supporting_content", []),
    )

    raw_services = llm_data.get("top_services", [])[:5]
    services = [
        Service(
            name=s.get("name", ""),
            description=s.get("description", ""),
            target_industry=s.get("target_industry", ""),
            target_customer=s.get("target_customer", ""),
            main_benefit=s.get("main_benefit", ""),
            source=s.get("source", "inferred"),
        )
        for s in raw_services
    ]

    ta = llm_data.get("target_audience", {})
    audience = TargetAudience(
        primary_audience=ta.get("primary_audience", []),
        secondary_audience=ta.get("secondary_audience", []),
        industries=ta.get("industries", []),
        business_types=ta.get("business_types", []),
        customer_profiles=ta.get("customer_profiles", []),
        geographic_focus=ta.get("geographic_focus", "Not specified"),
        customer_needs=ta.get("customer_needs", []),
        customer_challenges=ta.get("customer_challenges", []),
        interests=ta.get("interests", []),
        recommended_segments=ta.get("recommended_segments", []),
    )

    return LinkAnalysisResponse(
        website=url,
        brand=brand,
        analysis=Analysis(
            competitor_analysis=comp_analysis,
            target_search_queries=queries,
            seo_improvements=seo_out,
            top_services=services,
            target_audience=audience,
        ),
        metadata=Metadata(
            llm_model=llm_meta["model"],
            pages_analyzed=[p.url for p in content.pages],
            content_chars_sent=len(content.digest),
            usage=Usage(
                input_tokens=llm_meta["input_tokens"],
                output_tokens=llm_meta["output_tokens"],
                estimated_cost_usd=round(
                    (llm_meta["input_tokens"] * 0.15 + llm_meta["output_tokens"] * 0.60) / 1_000_000, 6
                ),
            ),
            total_time_ms=llm_meta["total_ms"],
            cached=False,
            analyzed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        ),
    )


async def run_link_analysis(raw_url: str, force_refresh: bool = False) -> LinkAnalysisResponse:
    t0 = time.perf_counter()
    url = await validate_url(raw_url)

    if not force_refresh and url in _cache:
        expires, cached = _cache[url]
        if time.monotonic() < expires:
            result = cached.model_copy(deep=True)
            result.metadata.cached = True
            return result
        else:
            del _cache[url]

    content = await extract_website(url)
    logger.info("Extracted %d pages, %d chars", len(content.pages), len(content.digest))

    llm_result = await call_llm(content.final_url, content.digest)
    total_ms = int((time.perf_counter() - t0) * 1000)

    llm_meta = {
        "model": llm_result["model"],
        "input_tokens": llm_result["input_tokens"],
        "output_tokens": llm_result["output_tokens"],
        "total_ms": total_ms,
    }

    response = _assemble(url, content, llm_result["data"], llm_meta)
    _cache[url] = (time.monotonic() + CACHE_TTL, response)
    return response
