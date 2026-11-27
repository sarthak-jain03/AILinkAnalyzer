from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.config import settings
from app.schemas import ErrorResponse, LinkAnalysisRequest, LinkAnalysisResponse
from app.services.analysis_service import run_link_analysis
from app.utils.errors import AppError

logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("app")

app = FastAPI(
    title="AI-Powered Website Link Analysis API",
    version="1.0.0",
    description="Analyses a website URL using an LLM and returns competitor, SEO, services, and audience insights.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _error_response(status: int, code: str, message: str, website: str | None = None):
    body = ErrorResponse(website=website, error={"code": code, "message": message})
    return JSONResponse(status_code=status, content=body.model_dump())


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    logger.warning("%s: %s", exc.code, exc.message)
    return _error_response(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    return _error_response(422, "INVALID_REQUEST", "Request body must be JSON with a 'url' field.")


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.exception("Unhandled error")
    return _error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Website Link Analysis</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0b0f19; color: #e2e8f0; line-height: 1.5; padding-bottom: 60px; }
        .container { max-width: 960px; margin: 0 auto; padding: 32px 20px; }
        
        .header { text-align: center; margin-bottom: 32px; }
        .header h1 { font-size: 28px; color: #f8fafc; font-weight: 700; margin-bottom: 8px; }
        .header p { color: #94a3b8; font-size: 14px; }
        .header a { color: #38bdf8; text-decoration: none; font-size: 13px; margin-left: 8px; }
        .header a:hover { text-decoration: underline; }

        .search-card { background: #131b2e; border: 1px solid #1e293b; border-radius: 12px; padding: 20px; margin-bottom: 24px; box-shadow: 0 4px 20px rgba(0,0,0,0.3); }
        .input-row { display: flex; gap: 10px; }
        .input-row input { flex: 1; padding: 13px 16px; border-radius: 8px; border: 1px solid #334155; background: #0b0f19; color: #f8fafc; font-size: 15px; outline: none; }
        .input-row input:focus { border-color: #38bdf8; }
        .input-row button { padding: 13px 28px; border-radius: 8px; border: none; background: #2563eb; color: #fff; font-size: 15px; font-weight: 600; cursor: pointer; transition: background 0.2s; }
        .input-row button:hover { background: #1d4ed8; }
        .input-row button:disabled { background: #475569; cursor: not-allowed; }

        .examples { display: flex; gap: 8px; align-items: center; margin-top: 12px; font-size: 12px; color: #64748b; flex-wrap: wrap; }
        .example-chip { background: #1e293b; color: #94a3b8; padding: 3px 10px; border-radius: 20px; cursor: pointer; }
        .example-chip:hover { color: #38bdf8; }

        .status-box { display: none; padding: 14px 18px; border-radius: 8px; margin-bottom: 20px; text-align: center; font-size: 14px; }
        .status-error { background: #450a0a; border: 1px solid #991b1b; color: #fca5a5; }
        .status-loading { background: #131b2e; border: 1px solid #1e293b; color: #94a3b8; }
        .spinner { display: inline-block; width: 18px; height: 18px; border: 2px solid #334155; border-top-color: #38bdf8; border-radius: 50%; animation: spin 0.7s linear infinite; vertical-align: middle; margin-right: 8px; }
        @keyframes spin { to { transform: rotate(360deg); } }

        .card { background: #131b2e; border: 1px solid #1e293b; border-radius: 12px; padding: 22px; margin-bottom: 20px; }
        .card h2 { font-size: 18px; color: #38bdf8; margin-bottom: 14px; display: flex; align-items: center; gap: 8px; }
        .brand-name { font-size: 24px; color: #f8fafc; font-weight: 700; }
        .brand-meta { color: #38bdf8; font-size: 13px; font-weight: 600; text-transform: uppercase; margin: 4px 0 10px; }
        .brand-summary { color: #cbd5e1; font-size: 14px; }

        table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }
        th { text-align: left; padding: 10px; color: #94a3b8; border-bottom: 1px solid #1e293b; font-weight: 600; }
        td { padding: 10px; color: #cbd5e1; border-bottom: 1px solid #182235; }
        tr:hover td { background: #162036; }

        .tag { display: inline-block; padding: 3px 9px; border-radius: 14px; font-size: 11px; font-weight: 500; margin: 2px 4px 2px 0; background: #1e293b; color: #cbd5e1; }
        .tag-blue { background: #0c4a6e; color: #7dd3fc; }
        .tag-green { background: #064e3b; color: #6ee7b7; }
        .tag-purple { background: #4a044e; color: #f0abfc; }
        
        .kv-block { background: #0b0f19; border: 1px solid #1e293b; border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; }
        .kv-label { font-size: 11px; text-transform: uppercase; color: #94a3b8; margin-bottom: 4px; font-weight: 600; }
        .kv-value { color: #f8fafc; font-size: 14px; }

        .meta-footer { text-align: center; font-size: 12px; color: #64748b; margin-top: 24px; }
        #results { display: none; }
    </style>
</head>
<body>
<div class="container">
    <div class="header">
        <h1>AI Website Link Analysis</h1>
        <p>Extract and analyze competitor, SEO, search query, and audience insights <a href="/docs" target="_blank">API Docs &rarr;</a></p>
    </div>

    <div class="search-card">
        <div class="input-row">
            <input type="text" id="urlInput" placeholder="https://example.com" />
            <button id="runBtn" onclick="analyze()">Analyze</button>
        </div>
        <div class="examples">
            <span>Try:</span>
            <span class="example-chip" onclick="setExample('https://shopify.com')">shopify.com</span>
            <span class="example-chip" onclick="setExample('https://stripe.com')">stripe.com</span>
            <span class="example-chip" onclick="setExample('https://basecamp.com')">basecamp.com</span>
        </div>
    </div>

    <div id="statusBox" class="status-box"></div>

    <div id="results">
        <div class="card" id="brandCard"></div>
        <div class="card" id="competitorCard"></div>
        <div class="card" id="queriesCard"></div>
        <div class="card" id="seoCard"></div>
        <div class="card" id="servicesCard"></div>
        <div class="card" id="audienceCard"></div>
        <div class="meta-footer" id="metaFooter"></div>
    </div>
</div>

<script>
    const input = document.getElementById('urlInput');
    const runBtn = document.getElementById('runBtn');
    const statusBox = document.getElementById('statusBox');
    const results = document.getElementById('results');

    input.addEventListener('keydown', e => { if (e.key === 'Enter') analyze(); });

    function setExample(url) {
        input.value = url;
        analyze();
    }

    async function analyze() {
        const url = input.value.trim();
        if (!url) return;

        runBtn.disabled = true;
        statusBox.className = 'status-box status-loading';
        statusBox.style.display = 'block';
        statusBox.innerHTML = '<span class="spinner"></span> Fetching and analyzing website content...';
        results.style.display = 'none';

        try {
            const res = await fetch('/link-analysis', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            const data = await res.json();

            if (!res.ok || !data.success) {
                const msg = data.error?.message || 'Analysis failed. Please check the URL and try again.';
                statusBox.className = 'status-box status-error';
                statusBox.textContent = msg;
                return;
            }

            statusBox.style.display = 'none';
            renderResults(data);
        } catch (err) {
            statusBox.className = 'status-box status-error';
            statusBox.textContent = 'Network error: ' + err.message;
        } finally {
            runBtn.disabled = false;
        }
    }

    function esc(s) {
        if (!s) return '';
        const d = document.createElement('div');
        d.textContent = String(s);
        return d.innerHTML;
    }

    function renderResults(data) {
        const a = data.analysis;

        // Brand
        document.getElementById('brandCard').innerHTML = `
            <div class="brand-name">${esc(data.brand.name)}</div>
            <div class="brand-meta">${esc(data.brand.category)}</div>
            <div class="brand-summary">${esc(data.brand.summary)}</div>
        `;

        // Competitors
        const ca = a.competitor_analysis;
        let compRows = (ca.competitors || []).map(c => `
            <tr>
                <td><strong>${esc(c.name)}</strong><br><span class="tag ${c.source==='mentioned_on_website'?'tag-green':'tag-blue'}">${esc(c.source)}</span></td>
                <td>${esc(c.main_service)}</td>
                <td>${esc(c.target_market)}</td>
                <td>${esc(c.key_strength)}</td>
                <td>${esc(c.opportunity_vs_competitor)}</td>
            </tr>
        `).join('');

        let compTableRows = (ca.comparison_table || []).map(r => `
            <tr>
                <td><strong>${esc(r.attribute)}</strong></td>
                <td>${esc(r.your_brand)}</td>
                <td>${Object.entries(r.competitors || {}).map(([k,v]) => `<strong>${esc(k)}</strong>: ${esc(v)}`).join('<br>')}</td>
            </tr>
        `).join('');

        document.getElementById('competitorCard').innerHTML = `
            <h2>🏢 Section 1: Competitor vs Brand Analysis</h2>
            <p style="color:#94a3b8;font-size:13px;margin-bottom:12px">${esc(ca.brand_overview)}</p>
            <table>
                <tr><th>Competitor</th><th>Main Service</th><th>Target Market</th><th>Key Strength</th><th>Opportunity</th></tr>
                ${compRows}
            </table>
            ${compTableRows ? `
            <h3 style="font-size:14px;color:#94a3b8;margin-top:20px;margin-bottom:8px">Comparison Table</h3>
            <table>
                <tr><th>Attribute</th><th>Your Brand</th><th>Competitors</th></tr>
                ${compTableRows}
            </table>` : ''}
        `;

        // Search Queries
        let queryRows = (a.target_search_queries || []).map(q => {
            const badges = (q.platforms || []).map(p => `<span class="tag tag-blue">${esc(p)}</span>`).join('');
            return `<tr><td><strong>${esc(q.query)}</strong></td><td>${badges}</td><td>${esc(q.intent)}</td><td>${esc(q.target_audience)}</td></tr>`;
        }).join('');

        document.getElementById('queriesCard').innerHTML = `
            <h2>🔎 Section 2: Top 5 Target Search Queries</h2>
            <table>
                <tr><th>Search Query</th><th>Platforms</th><th>Search Intent</th><th>Target Audience</th></tr>
                ${queryRows}
            </table>
        `;

        // SEO
        const seo = a.seo_improvements;
        let secKw = (seo.secondary_keywords || []).map(k => `<span class="tag">${esc(k)}</span>`).join('');
        let longKw = (seo.long_tail_keywords || []).map(k => `<span class="tag tag-purple">${esc(k)}</span>`).join('');
        let suppRows = (seo.supporting_content || []).map(s => `
            <tr><td><span class="tag tag-blue">${esc(s.content_type)}</span></td><td><strong>${esc(s.title)}</strong></td><td>${esc(s.target_keyword)}</td><td>${esc(s.purpose)}</td></tr>
        `).join('');

        document.getElementById('seoCard').innerHTML = `
            <h2>📈 Section 3: SEO Improvements</h2>
            <div class="kv-block"><div class="kv-label">Recommended SEO Title</div><div class="kv-value">${esc(seo.recommended_title)}</div></div>
            <div class="kv-block"><div class="kv-label">Recommended Meta Description</div><div class="kv-value">${esc(seo.meta_description)}</div></div>
            <div style="margin-bottom:12px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Primary Keyword</span><span class="tag tag-green">${esc(seo.primary_keyword)}</span></div>
            <div style="margin-bottom:12px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Secondary Keywords</span>${secKw}</div>
            <div style="margin-bottom:12px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Long-Tail Keywords</span>${longKw}</div>
            ${suppRows ? `
            <h3 style="font-size:14px;color:#94a3b8;margin-top:16px;margin-bottom:8px">Supporting Content Plan</h3>
            <table>
                <tr><th>Type</th><th>Title</th><th>Target Keyword</th><th>Purpose</th></tr>
                ${suppRows}
            </table>` : ''}
        `;

        // Services
        let svcRows = (a.top_services || []).map(s => `
            <tr>
                <td><strong>${esc(s.name)}</strong><br><span class="tag ${s.source==='website_content'?'tag-green':'tag-blue'}">${esc(s.source)}</span></td>
                <td>${esc(s.description)}</td>
                <td>${esc(s.target_industry)}</td>
                <td>${esc(s.target_customer)}</td>
                <td>${esc(s.main_benefit)}</td>
            </tr>
        `).join('');

        document.getElementById('servicesCard').innerHTML = `
            <h2>⚙️ Section 4: Top 5 Services</h2>
            <table>
                <tr><th>Service Name</th><th>Description</th><th>Target Industry</th><th>Target Customer</th><th>Main Benefit</th></tr>
                ${svcRows}
            </table>
        `;

        // Audience
        const ta = a.target_audience;
        let priChips = (ta.primary_audience || []).map(p => `<span class="tag tag-green">${esc(p)}</span>`).join('');
        let indChips = (ta.industries || []).map(i => `<span class="tag tag-blue">${esc(i)}</span>`).join('');
        let needChips = (ta.customer_needs || []).map(n => `<span class="tag tag-purple">${esc(n)}</span>`).join('');
        let segRows = (ta.recommended_segments || []).map(s => `
            <tr><td><strong>${esc(s.audience)}</strong></td><td>${esc(s.business_type)}</td><td>${esc(s.requirement)}</td></tr>
        `).join('');

        document.getElementById('audienceCard').innerHTML = `
            <h2>🎯 Section 5: Target Audience Identification</h2>
            <div style="margin-bottom:10px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Primary Audience</span>${priChips}</div>
            <div style="margin-bottom:10px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Target Industries</span>${indChips}</div>
            <div style="margin-bottom:10px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Customer Needs</span>${needChips}</div>
            <div style="margin-bottom:10px"><span style="font-size:12px;color:#94a3b8;display:block;margin-bottom:4px">Geographic Focus</span><span class="tag">${esc(ta.geographic_focus || 'Not specified')}</span></div>
            ${segRows ? `
            <h3 style="font-size:14px;color:#94a3b8;margin-top:16px;margin-bottom:8px">Recommended Marketing Segments</h3>
            <table>
                <tr><th>Segment</th><th>Business Type</th><th>Requirement</th></tr>
                ${segRows}
            </table>` : ''}
        `;

        // Metadata
        const m = data.metadata;
        document.getElementById('metaFooter').innerHTML = `
            Model: <strong>${esc(m.llm_model)}</strong> · Tokens: ${m.usage.input_tokens} in / ${m.usage.output_tokens} out · Cost: $${m.usage.estimated_cost_usd} · Latency: ${(m.total_time_ms/1000).toFixed(1)}s · ${m.cached ? '⚡ Cached' : 'Fresh'}
        `;

        results.style.display = 'block';
        results.scrollIntoView({ behavior: 'smooth' });
    }
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def root():
    return HTMLResponse(content=HTML_PAGE)


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.llm_model}


@app.post("/link-analysis", response_model=LinkAnalysisResponse)
async def link_analysis(payload: LinkAnalysisRequest):
    return await run_link_analysis(payload.url, force_refresh=payload.force_refresh)
