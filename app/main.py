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
    <title>Website Link Analysis</title>
    <style>
        :root {
            --bg: #f8fafc;
            --surface: #ffffff;
            --border: #e2e8f0;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --primary: #0284c7;
            --primary-hover: #0369a1;
            --tag-bg: #f1f5f9;
            --tag-text: #334155;
        }

        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background: var(--bg); color: var(--text-main); line-height: 1.5; padding: 32px 16px 64px; }
        .wrapper { max-width: 960px; margin: 0 auto; }

        header { margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; }
        header h1 { font-size: 22px; font-weight: 600; color: var(--text-main); }
        header .meta-links a { font-size: 13px; color: var(--primary); text-decoration: none; font-weight: 500; }
        header .meta-links a:hover { text-decoration: underline; }

        .search-panel { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 16px; margin-bottom: 24px; }
        .input-group { display: flex; gap: 8px; }
        .input-group input { flex: 1; padding: 10px 14px; font-size: 14px; border: 1px solid var(--border); border-radius: 4px; outline: none; background: #fff; color: var(--text-main); }
        .input-group input:focus { border-color: var(--primary); }
        .input-group button { padding: 10px 22px; font-size: 14px; font-weight: 500; background: var(--primary); color: #fff; border: none; border-radius: 4px; cursor: pointer; }
        .input-group button:hover { background: var(--primary-hover); }
        .input-group button:disabled { background: #94a3b8; cursor: not-allowed; }

        .quick-links { margin-top: 10px; font-size: 12px; color: var(--text-muted); display: flex; gap: 8px; align-items: center; }
        .quick-btn { background: none; border: none; padding: 0; color: var(--primary); cursor: pointer; font-size: 12px; }
        .quick-btn:hover { text-decoration: underline; }

        .alert { display: none; padding: 12px 16px; border-radius: 4px; font-size: 13px; margin-bottom: 20px; }
        .alert-error { background: #fef2f2; border: 1px solid #fecaca; color: #991b1b; }
        .alert-loading { background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534; }

        .section-box { background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 20px; margin-bottom: 20px; }
        .section-box h2 { font-size: 16px; font-weight: 600; color: var(--text-main); margin-bottom: 12px; text-transform: uppercase; letter-spacing: 0.5px; }
        .section-box h3 { font-size: 14px; font-weight: 600; color: var(--text-muted); margin: 16px 0 8px; }

        .brand-header { margin-bottom: 14px; }
        .brand-title { font-size: 20px; font-weight: 600; color: var(--text-main); }
        .brand-category { font-size: 12px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; font-weight: 600; margin: 2px 0 6px; }
        .brand-desc { font-size: 14px; color: #334155; }

        table { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 8px; }
        th { text-align: left; padding: 8px 10px; background: #f8fafc; color: #475569; font-weight: 600; border: 1px solid var(--border); }
        td { padding: 8px 10px; border: 1px solid var(--border); color: #334155; vertical-align: top; }
        tr:nth-child(even) td { background: #fafbfc; }

        .badge { display: inline-block; padding: 2px 8px; border-radius: 3px; font-size: 11px; font-weight: 500; background: var(--tag-bg); color: var(--tag-text); margin: 2px 2px; }
        .badge-verified { background: #dcfce7; color: #15803d; }
        .badge-platform { background: #e0f2fe; color: #0369a1; }

        .field-group { margin-bottom: 12px; }
        .field-label { font-size: 11px; text-transform: uppercase; color: var(--text-muted); font-weight: 600; margin-bottom: 2px; }
        .field-val { font-size: 13px; color: var(--text-main); }

        .footer-info { font-size: 12px; color: var(--text-muted); text-align: right; margin-top: 20px; padding-top: 10px; border-top: 1px solid var(--border); }
        #outputArea { display: none; }
    </style>
</head>
<body>
<div class="wrapper">
    <header>
        <div>
            <h1>Website Link Analysis</h1>
            <p style="font-size: 13px; color: var(--text-muted); margin-top: 2px;">Extract business, competitor, SEO, and audience insights from any URL</p>
        </div>
        <div class="meta-links">
            <a href="/docs" target="_blank">Swagger Docs</a>
        </div>
    </header>

    <div class="search-panel">
        <div class="input-group">
            <input type="text" id="targetUrl" placeholder="https://example.com" />
            <button id="analyzeBtn" onclick="runAnalysis()">Run Analysis</button>
        </div>
        <div class="quick-links">
            <span>Examples:</span>
            <button class="quick-btn" onclick="fillAndRun('https://stripe.com')">stripe.com</button>
            <span>&middot;</span>
            <button class="quick-btn" onclick="fillAndRun('https://basecamp.com')">basecamp.com</button>
            <span>&middot;</span>
            <button class="quick-btn" onclick="fillAndRun('https://shopify.com')">shopify.com</button>
        </div>
    </div>

    <div id="statusAlert" class="alert"></div>

    <div id="outputArea">
        <div class="section-box" id="brandSection"></div>
        <div class="section-box" id="competitorSection"></div>
        <div class="section-box" id="queriesSection"></div>
        <div class="section-box" id="seoSection"></div>
        <div class="section-box" id="servicesSection"></div>
        <div class="section-box" id="audienceSection"></div>
        <div class="footer-info" id="statsFooter"></div>
    </div>
</div>

<script>
    const input = document.getElementById('targetUrl');
    const btn = document.getElementById('analyzeBtn');
    const alertBox = document.getElementById('statusAlert');
    const output = document.getElementById('outputArea');

    input.addEventListener('keydown', e => { if (e.key === 'Enter') runAnalysis(); });

    function fillAndRun(url) {
        input.value = url;
        runAnalysis();
    }

    async function runAnalysis() {
        const url = input.value.trim();
        if (!url) return;

        btn.disabled = true;
        alertBox.className = 'alert alert-loading';
        alertBox.style.display = 'block';
        alertBox.textContent = 'Extracting and analyzing website content...';
        output.style.display = 'none';

        try {
            const resp = await fetch('/link-analysis', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            const data = await resp.json();

            if (!resp.ok || !data.success) {
                alertBox.className = 'alert alert-error';
                alertBox.textContent = data.error?.message || 'Error occurred during analysis.';
                return;
            }

            alertBox.style.display = 'none';
            renderAnalysis(data);
        } catch (err) {
            alertBox.className = 'alert alert-error';
            alertBox.textContent = 'Connection error: ' + err.message;
        } finally {
            btn.disabled = false;
        }
    }

    function clean(str) {
        if (!str) return '';
        const el = document.createElement('div');
        el.textContent = String(str);
        return el.innerHTML;
    }

    function renderAnalysis(data) {
        const a = data.analysis;

        // Brand
        document.getElementById('brandSection').innerHTML = `
            <div class="brand-header">
                <div class="brand-title">${clean(data.brand.name)}</div>
                <div class="brand-category">${clean(data.brand.category)}</div>
                <div class="brand-desc">${clean(data.brand.summary)}</div>
            </div>
        `;

        // Section 1: Competitors
        const ca = a.competitor_analysis;
        let compRows = (ca.competitors || []).map(c => `
            <tr>
                <td><strong>${clean(c.name)}</strong></td>
                <td>${clean(c.main_service)}</td>
                <td>${clean(c.target_market)}</td>
                <td>${clean(c.key_strength)}</td>
                <td>${clean(c.opportunity_vs_competitor)}</td>
                <td><span class="badge ${c.source==='mentioned_on_website'?'badge-verified':''}">${clean(c.source)}</span></td>
            </tr>
        `).join('');

        let compTable = (ca.comparison_table || []).map(r => `
            <tr>
                <td><strong>${clean(r.attribute)}</strong></td>
                <td>${clean(r.your_brand)}</td>
                <td>${Object.entries(r.competitors || {}).map(([k,v]) => `<strong>${clean(k)}</strong>: ${clean(v)}`).join('<br>')}</td>
            </tr>
        `).join('');

        document.getElementById('competitorSection').innerHTML = `
            <h2>1. Competitor Analysis</h2>
            <p style="font-size:13px;color:var(--text-muted);margin-bottom:10px">${clean(ca.brand_overview)}</p>
            <table>
                <thead>
                    <tr><th>Competitor</th><th>Main Service</th><th>Target Market</th><th>Key Strength</th><th>Opportunity</th><th>Source</th></tr>
                </thead>
                <tbody>${compRows}</tbody>
            </table>
            ${compTable ? `
                <h3>Comparison Table</h3>
                <table>
                    <thead><tr><th>Attribute</th><th>Your Brand</th><th>Competitors</th></tr></thead>
                    <tbody>${compTable}</tbody>
                </table>
            ` : ''}
        `;

        // Section 2: Search Queries
        let queryRows = (a.target_search_queries || []).map(q => {
            const badges = (q.platforms || []).map(p => `<span class="badge badge-platform">${clean(p)}</span>`).join('');
            return `<tr><td><strong>${clean(q.query)}</strong></td><td>${badges}</td><td>${clean(q.intent)}</td><td>${clean(q.target_audience)}</td></tr>`;
        }).join('');

        document.getElementById('queriesSection').innerHTML = `
            <h2>2. Top 5 Target Search Queries</h2>
            <table>
                <thead>
                    <tr><th>Search Query</th><th>Platforms</th><th>Search Intent</th><th>Target Audience</th></tr>
                </thead>
                <tbody>${queryRows}</tbody>
            </table>
        `;

        // Section 3: SEO
        const seo = a.seo_improvements;
        let secKw = (seo.secondary_keywords || []).map(k => `<span class="badge">${clean(k)}</span>`).join('');
        let longKw = (seo.long_tail_keywords || []).map(k => `<span class="badge">${clean(k)}</span>`).join('');
        let suppRows = (seo.supporting_content || []).map(s => `
            <tr><td><span class="badge">${clean(s.content_type)}</span></td><td><strong>${clean(s.title)}</strong></td><td>${clean(s.target_keyword)}</td><td>${clean(s.purpose)}</td></tr>
        `).join('');

        document.getElementById('seoSection').innerHTML = `
            <h2>3. SEO Improvements</h2>
            <div class="field-group">
                <div class="field-label">Recommended Title</div>
                <div class="field-val"><strong>${clean(seo.recommended_title)}</strong></div>
            </div>
            <div class="field-group">
                <div class="field-label">Recommended Meta Description</div>
                <div class="field-val">${clean(seo.meta_description)}</div>
            </div>
            <div class="field-group">
                <div class="field-label">Primary Keyword</div>
                <div class="field-val"><span class="badge badge-verified">${clean(seo.primary_keyword)}</span></div>
            </div>
            <div class="field-group">
                <div class="field-label">Secondary Keywords</div>
                <div class="field-val">${secKw}</div>
            </div>
            <div class="field-group">
                <div class="field-label">Long-Tail Keywords</div>
                <div class="field-val">${longKw}</div>
            </div>
            ${suppRows ? `
                <h3>Suggested Supporting Content</h3>
                <table>
                    <thead><tr><th>Content Type</th><th>Proposed Title</th><th>Target Keyword</th><th>Purpose</th></tr></thead>
                    <tbody>${suppRows}</tbody>
                </table>
            ` : ''}
        `;

        // Section 4: Services
        let svcRows = (a.top_services || []).map(s => `
            <tr>
                <td><strong>${clean(s.name)}</strong></td>
                <td>${clean(s.description)}</td>
                <td>${clean(s.target_industry)}</td>
                <td>${clean(s.target_customer)}</td>
                <td>${clean(s.main_benefit)}</td>
                <td><span class="badge ${s.source==='website_content'?'badge-verified':''}">${clean(s.source)}</span></td>
            </tr>
        `).join('');

        document.getElementById('servicesSection').innerHTML = `
            <h2>4. Top 5 Services</h2>
            <table>
                <thead>
                    <tr><th>Service</th><th>Description</th><th>Target Industry</th><th>Customer</th><th>Main Benefit</th><th>Source</th></tr>
                </thead>
                <tbody>${svcRows}</tbody>
            </table>
        `;

        // Section 5: Target Audience
        const ta = a.target_audience;
        let priChips = (ta.primary_audience || []).map(p => `<span class="badge badge-verified">${clean(p)}</span>`).join('');
        let indChips = (ta.industries || []).map(i => `<span class="badge badge-platform">${clean(i)}</span>`).join('');
        let needChips = (ta.customer_needs || []).map(n => `<span class="badge">${clean(n)}</span>`).join('');
        let segRows = (ta.recommended_segments || []).map(s => `
            <tr><td><strong>${clean(s.audience)}</strong></td><td>${clean(s.business_type)}</td><td>${clean(s.requirement)}</td></tr>
        `).join('');

        document.getElementById('audienceSection').innerHTML = `
            <h2>5. Target Audience Identification</h2>
            <div class="field-group"><div class="field-label">Primary Audience</div><div class="field-val">${priChips}</div></div>
            <div class="field-group"><div class="field-label">Industry Segments</div><div class="field-val">${indChips}</div></div>
            <div class="field-group"><div class="field-label">Customer Needs</div><div class="field-val">${needChips}</div></div>
            <div class="field-group"><div class="field-label">Geographic Focus</div><div class="field-val">${clean(ta.geographic_focus || 'Not specified')}</div></div>
            ${segRows ? `
                <h3>Target Marketing Segments</h3>
                <table>
                    <thead><tr><th>Audience Segment</th><th>Business Type</th><th>Core Requirement</th></tr></thead>
                    <tbody>${segRows}</tbody>
                </table>
            ` : ''}
        `;

        // Footer stats
        const m = data.metadata;
        document.getElementById('statsFooter').innerHTML = `
            Processed by <code>${clean(m.llm_model)}</code> &middot; Tokens: ${m.usage.input_tokens} in / ${m.usage.output_tokens} out &middot; Cost: $${m.usage.estimated_cost_usd} &middot; Duration: ${(m.total_time_ms/1000).toFixed(2)}s &middot; ${m.cached ? 'Status: Cached' : 'Status: Fresh'}
        `;

        output.style.display = 'block';
        output.scrollIntoView({ behavior: 'smooth' });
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
