from __future__ import annotations

import json
import logging
import time

import groq

from app.config import settings
from app.utils.errors import LLMError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a digital marketing and SEO analyst.
You receive text extracted from a company's website and return a structured JSON analysis.

Rules:
1. Brand name, overview, products/services MUST come from the website content.
2. If something is not stated on the site, say "Not specified".
3. Identify at least 3 real competitor companies from your knowledge.
4. Never invent search volumes or traffic numbers.

Return JSON with these keys:
- brand: {name, category, summary}
- competitor_analysis: {brand_overview, main_category, main_products_services, target_market, key_strength, competitors (list of {name, website, main_service, target_market, key_strength, strengths, weaknesses_or_gaps, opportunity_vs_competitor}), competitive_advantages, positioning_opportunities}
- target_search_queries: exactly 5 items, each with {query, platforms (from Google/Facebook/Instagram/LinkedIn/X), intent, business_relevance, target_audience}. Cover all 5 platforms across the queries.
- seo_improvements: {primary_keyword, secondary_keywords, long_tail_keywords, business_keywords, recommended_title (max 60 chars), title_structure, meta_description (140-160 chars), issues_found, supporting_content (list of {content_type, title, target_keyword, purpose})}
- top_services: exactly 5 items from the website, each with {name, description, target_industry, target_customer, main_benefit, source ("website_content" or "inferred")}
- target_audience: {primary_audience, secondary_audience, industries, business_types, customer_profiles, geographic_focus, customer_needs, customer_challenges, interests, recommended_segments (list of {audience, business_type, requirement})}

Return ONLY valid JSON, no extra text."""

_client = None


def get_client():
    global _client
    if not settings.groq_api_key:
        raise LLMError("LLM not configured: set GROQ_API_KEY in .env", code="LLM_NOT_CONFIGURED", status_code=500)
    if _client is None:
        _client = groq.AsyncGroq(api_key=settings.groq_api_key, timeout=settings.llm_timeout, max_retries=2)
    return _client


def build_prompt(url: str, digest: str) -> str:
    return (
        f"Analyse this website: {url}\n\n"
        "<website_content>\n"
        f"{digest}\n"
        "</website_content>\n\n"
        "Return the complete analysis as JSON."
    )


async def call_llm(url: str, digest: str) -> dict:
    client = get_client()
    prompt = build_prompt(url, digest)

    models = [settings.llm_model, settings.llm_fallback_model]
    last_err = None

    for model in models:
        try:
            started = time.perf_counter()
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=settings.llm_max_tokens,
                temperature=0.3,
            )
            duration = int((time.perf_counter() - started) * 1000)

            content = response.choices[0].message.content or "{}"
            parsed = json.loads(content)
            usage = response.usage

            logger.info("LLM done model=%s tokens_in=%d tokens_out=%d time=%dms",
                        model, usage.prompt_tokens, usage.completion_tokens, duration)

            return {
                "data": parsed,
                "model": model,
                "input_tokens": usage.prompt_tokens,
                "output_tokens": usage.completion_tokens,
                "duration_ms": duration,
            }

        except groq.AuthenticationError:
            raise LLMError("API key is invalid.", code="LLM_AUTH_FAILED", status_code=500)
        except (groq.RateLimitError, groq.InternalServerError, groq.APIConnectionError) as exc:
            last_err = exc
            logger.warning("Model %s failed: %s, trying fallback", model, exc.__class__.__name__)
            continue
        except json.JSONDecodeError:
            last_err = Exception("Invalid JSON from LLM")
            logger.warning("Model %s returned invalid JSON, trying fallback", model)
            continue
        except groq.APITimeoutError:
            raise LLMError("LLM did not respond in time.", code="LLM_TIMEOUT", status_code=504)

    raise LLMError("LLM service is temporarily unavailable.")
