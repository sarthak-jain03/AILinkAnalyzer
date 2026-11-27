import pytest
from app.services import analysis_service
from app.utils import validators


SAMPLE_HOME = """<!doctype html><html lang="en"><head>
<title>Acme Web Studio - Web Development for Small Businesses</title>
<meta name="description" content="Acme Web Studio builds fast websites for small businesses in Pune.">
</head><body>
<nav><a href="/">Home</a><a href="/about-us">About Us</a><a href="/services">Services</a></nav>
<main>
<h1>Websites that grow your business</h1>
<h2>Our Services</h2>
<p>Custom website development for small businesses and startups.</p>
<p>E-commerce store setup on Shopify and WooCommerce.</p>
<p>Search engine optimisation and local SEO packages.</p>
</main>
</body></html>"""


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    analysis_service._cache.clear()

    async def fake_resolve(host: str):
        if host.startswith("internal."):
            from app.utils.errors import URLNotAllowedError
            raise URLNotAllowedError("resolves to private address")
        return ["93.184.216.34"]

    monkeypatch.setattr("app.services.website_extractor.resolve_public_ips", fake_resolve)
    monkeypatch.setattr("app.utils.validators.resolve_public_ips", fake_resolve)
    yield
