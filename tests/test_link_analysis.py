import json
import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.main import app
from app.services import analysis_service
from app.utils.errors import InvalidURLError, URLNotAllowedError
from app.utils import validators
from tests.conftest import SAMPLE_HOME

client = TestClient(app)


FAKE_LLM_RESPONSE = {
    "brand": {"name": "Acme Web Studio", "category": "Web Development", "summary": "Builds websites."},
    "competitor_analysis": {
        "brand_overview": "Pune-based web studio",
        "main_category": "Web development",
        "main_products_services": ["Website development", "E-commerce"],
        "target_market": "Small businesses",
        "key_strength": "Affordable",
        "competitors": [
            {"name": "PixelWorks", "website": "", "main_service": "Web dev", "target_market": "SMBs",
             "key_strength": "Design", "strengths": ["Good design"], "weaknesses_or_gaps": ["Expensive"],
             "opportunity_vs_competitor": "Compete on price"},
            {"name": "WebCraft", "website": "", "main_service": "Web dev", "target_market": "Enterprise",
             "key_strength": "Scale", "strengths": ["Large team"], "weaknesses_or_gaps": ["Slow"],
             "opportunity_vs_competitor": "Faster delivery"},
            {"name": "SiteBuilders", "website": "", "main_service": "Web dev", "target_market": "Startups",
             "key_strength": "Speed", "strengths": ["Fast"], "weaknesses_or_gaps": ["No SEO"],
             "opportunity_vs_competitor": "Offer SEO"},
        ],
        "competitive_advantages": ["Local focus"],
        "positioning_opportunities": ["Improve online visibility"],
    },
    "target_search_queries": [
        {"query": "web development company pune", "platforms": ["Google"], "intent": "Service Search",
         "business_relevance": "core", "target_audience": "SMB owners"},
        {"query": "website for my shop", "platforms": ["Facebook"], "intent": "Business Discovery",
         "business_relevance": "core", "target_audience": "Retailers"},
        {"query": "website design ideas", "platforms": ["Instagram"], "intent": "Inspiration",
         "business_relevance": "brand", "target_audience": "Founders"},
        {"query": "web agency for startups", "platforms": ["LinkedIn"], "intent": "B2B Search",
         "business_relevance": "core", "target_audience": "Startups"},
        {"query": "affordable web developers", "platforms": ["X"], "intent": "Service Discovery",
         "business_relevance": "core", "target_audience": "SMBs"},
    ],
    "seo_improvements": {
        "primary_keyword": "web development pune",
        "secondary_keywords": ["website design"],
        "long_tail_keywords": ["affordable web development pune"],
        "business_keywords": ["ecommerce website"],
        "recommended_title": "Web Development Pune | Acme Web Studio",
        "title_structure": "Keyword | Brand",
        "meta_description": "Acme Web Studio builds fast affordable websites and online stores for small businesses in Pune. Get a free quote for web development today.",
        "issues_found": ["Missing alt text on images"],
        "supporting_content": [{"content_type": "FAQ", "title": "Web Dev FAQ",
                                "target_keyword": "web development cost", "purpose": "answer queries"}],
    },
    "top_services": [
        {"name": "Website Development", "description": "Custom sites", "target_industry": "Retail",
         "target_customer": "Small businesses", "main_benefit": "Online presence", "source": "website_content"},
        {"name": "E-commerce Setup", "description": "Online stores", "target_industry": "Retail",
         "target_customer": "Shop owners", "main_benefit": "Sell online", "source": "website_content"},
        {"name": "SEO Services", "description": "Search optimization", "target_industry": "All",
         "target_customer": "Any business", "main_benefit": "More traffic", "source": "website_content"},
        {"name": "UI/UX Design", "description": "Design", "target_industry": "Tech",
         "target_customer": "Startups", "main_benefit": "Better UX", "source": "inferred"},
        {"name": "Maintenance", "description": "Support", "target_industry": "All",
         "target_customer": "Existing clients", "main_benefit": "Uptime", "source": "inferred"},
    ],
    "target_audience": {
        "primary_audience": ["Small businesses"], "secondary_audience": ["Startups"],
        "industries": ["Retail"], "business_types": ["SMB"],
        "customer_profiles": ["Owner-operator"], "geographic_focus": "Pune, India",
        "customer_needs": ["Online presence"], "customer_challenges": ["Budget"],
        "interests": ["Growth"],
        "recommended_segments": [{"audience": "Local shops", "business_type": "Retail", "requirement": "Website"}],
    },
}


def _mock_llm(monkeypatch):
    async def fake_call(url, digest):
        return {
            "data": FAKE_LLM_RESPONSE,
            "model": "openai/gpt-oss-120b",
            "input_tokens": 5000,
            "output_tokens": 3000,
            "duration_ms": 1234,
        }
    monkeypatch.setattr(analysis_service, "call_llm", fake_call)


@pytest.mark.parametrize("raw,expected", [
    ("example.com", "https://example.com/"),
    ("HTTPS://Example.COM/path?q=1#frag", "https://example.com/path?q=1"),
])
def test_normalize_url(raw, expected):
    assert validators.normalize_url(raw) == expected


@pytest.mark.parametrize("raw", ["", "ftp://example.com", "javascript:alert(1)"])
def test_invalid_urls(raw):
    with pytest.raises(InvalidURLError):
        validators.normalize_url(raw)


@pytest.mark.parametrize("raw", ["http://user:pass@example.com", "http://example.com:22"])
def test_blocked_urls(raw):
    with pytest.raises(URLNotAllowedError):
        validators.normalize_url(raw)


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "10.0.0.5", "169.254.169.254", "192.168.1.1"])
def test_internal_hosts_blocked(host):
    with pytest.raises(URLNotAllowedError):
        validators.check_hostname(host)


def test_public_ip():
    assert validators.is_public_ip("8.8.8.8")
    assert not validators.is_public_ip("172.16.0.1")


@respx.mock
def test_full_analysis(monkeypatch):
    respx.get("https://acme.test/").mock(return_value=httpx.Response(200, html=SAMPLE_HOME))
    respx.get(url__regex=r"https://acme.test/.+").mock(return_value=httpx.Response(404))
    _mock_llm(monkeypatch)

    r = client.post("/link-analysis", json={"url": "acme.test"})
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["brand"]["name"] == "Acme Web Studio"
    a = body["analysis"]
    assert len(a["target_search_queries"]) == 5
    assert len(a["top_services"]) == 5
    assert len(a["competitor_analysis"]["competitors"]) == 3


def test_invalid_url_error():
    r = client.post("/link-analysis", json={"url": "ftp://example.com"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_URL"


@pytest.mark.parametrize("url", ["http://127.0.0.1/admin", "http://169.254.169.254/meta", "http://localhost:8000"])
def test_ssrf_blocked(url):
    r = client.post("/link-analysis", json={"url": url})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "URL_NOT_ALLOWED"


def test_missing_url():
    r = client.post("/link-analysis", json={})
    assert r.status_code == 422


@respx.mock
def test_website_timeout():
    respx.get("https://acme.test/").mock(side_effect=httpx.ConnectTimeout("t"))
    r = client.post("/link-analysis", json={"url": "https://acme.test"})
    assert r.status_code == 504


@respx.mock
def test_website_404():
    respx.get("https://acme.test/").mock(return_value=httpx.Response(404))
    r = client.post("/link-analysis", json={"url": "https://acme.test"})
    assert r.json()["error"]["code"] == "WEBSITE_NOT_FOUND"


def test_health():
    assert client.get("/health").json()["status"] == "ok"


@respx.mock
def test_cache_hit(monkeypatch):
    respx.get("https://acme.test/").mock(return_value=httpx.Response(200, html=SAMPLE_HOME))
    respx.get(url__regex=r"https://acme.test/.+").mock(return_value=httpx.Response(404))
    _mock_llm(monkeypatch)

    r1 = client.post("/link-analysis", json={"url": "acme.test"})
    assert r1.json()["metadata"]["cached"] is False

    r2 = client.post("/link-analysis", json={"url": "https://acme.test"})
    assert r2.json()["metadata"]["cached"] is True
