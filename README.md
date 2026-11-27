# AI-Powered Website Link Analyzer

An application that analyzes a given website URL, extracts its content, and generates business, competitor, SEO, search query, and target audience insights using an LLM.

## Live Link: https://ai-link-analyzer.vercel.app/
## API Documentation: https://ai-link-analyzer.vercel.app/docs
## Features

- **Website Content Extraction**: Fetches and parses website HTML using `httpx` and `BeautifulSoup`, extracting headings, body text, and metadata while filtering out boilerplate and script tags.
- **SSRF Protection**: Validates input URLs to prevent Server-Side Request Forgery by ensuring schemes are HTTP/HTTPS, ports are standard (80/443), and hostnames resolve exclusively to public, globally routable IP addresses.
- **5-Section Structured Analysis**:
  1. **Competitor vs Brand**: Brand overview, products/services, competitor strengths, weaknesses/gaps, comparison table, and market opportunities.
  2. **Top 5 Target Search Queries**: Relevant search queries across Google, Facebook, Instagram, LinkedIn, and X with search intent and target audience.
  3. **SEO Improvements**: Primary, secondary, and long-tail keywords, recommended title and meta description, and supporting content recommendations.
  4. **Top 5 Services**: Core services extracted directly from website content or labeled as inferred recommendations.
  5. **Target Audience**: Primary and secondary audience segmentation, industry sectors, customer profiles, and marketing segment recommendations.
- **Response Caching**: In-memory caching with TTL to avoid redundant LLM requests for identical websites.

---

## Project Structure

```
ai-link-analysis/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── schemas.py
│   ├── services/
│   │   ├── website_extractor.py
│   │   ├── llm_service.py
│   │   ├── analysis_service.py
│   │   └── competitor_service.py
│   └── utils/
│       ├── errors.py
│       └── validators.py
├── tests/
│   ├── conftest.py
│   └── test_link_analysis.py
├── .env.example
├── requirements.txt
└── README.md
```

---

## Setup & Execution

### 1. Prerequisites
- Python 3.10+
- Groq API Key (from [Groq Console](https://console.groq.com/keys))

### 2. Installation

```bash
git clone <your-repository-url>
cd ai-link-analysis

# Create and activate virtual environment
python -m venv .venv

# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

Copy `.env.example` to `.env` and set your Groq API key:

```bash
cp .env.example .env
```

`.env`:
```env
GROQ_API_KEY=your_groq_api_key_here
LLM_MODEL=openai/gpt-oss-120b
LLM_FALLBACK_MODEL=openai/gpt-oss-20b
LOG_LEVEL=INFO
```

### 4. Running the Application

```bash
uvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
```

- **Interactive API Documentation (Swagger)**: [http://localhost:4000/docs](http://localhost:4000/docs)
- **Health Check**: [http://localhost:4000/health](http://localhost:4000/health)
- **Analysis Endpoint**: `POST http://localhost:4000/link-analysis`

### 5. Running Tests

```bash
pytest tests/ -v
```

---

## Sample Request & Response

### Request
`POST http://localhost:4000/link-analysis`
```json
{
  "url": "https://example.com"
}
```

### Response
```json
{
  "success": true,
  "website": "https://example.com",
  "brand": {
    "name": "Example Brand",
    "category": "Technology Services",
    "summary": "Example Brand provides scalable web and cloud solutions for modern businesses."
  },
  "analysis": {
    "competitor_analysis": {
      "brand_overview": "Provider of web and cloud solutions.",
      "main_category": "Technology Services",
      "main_products_services": ["Web Development", "Cloud Architecture"],
      "target_market": "Mid-market & Enterprises",
      "key_strength": "Fast turnaround and modern tech stack",
      "competitors": [
        {
          "name": "Competitor A",
          "website": "https://competitora.com",
          "main_service": "Custom Software",
          "target_market": "Enterprise",
          "key_strength": "Established brand presence",
          "strengths": ["Global team", "Enterprise portfolio"],
          "weaknesses_or_gaps": ["High cost", "Slow project start"],
          "opportunity_vs_competitor": "Offer faster onboarding and agile delivery",
          "source": "ai_suggestion"
        }
      ],
      "comparison_table": [
        {
          "attribute": "Brand Name",
          "your_brand": "Example Brand",
          "competitors": { "Competitor A": "Competitor A" }
        }
      ],
      "strengths": ["Modern technology stack", "Competitive pricing"],
      "opportunities": ["Expand into localized enterprise services"]
    },
    "target_search_queries": [
      {
        "query": "best web development company for startups",
        "platforms": ["Google", "LinkedIn"],
        "intent": "Service Search",
        "business_relevance": "Direct match for core web development offering",
        "target_audience": "Startup founders and CTOs",
        "search_volume": null
      }
    ],
    "seo_improvements": {
      "primary_keyword": "web development services",
      "secondary_keywords": ["cloud architecture", "custom software agency"],
      "long_tail_keywords": ["custom web development services for startups"],
      "business_keywords": ["software solutions", "enterprise web apps"],
      "recommended_title": "Web Development Services | Example Brand",
      "title_structure": "Primary Keyword | Brand Name",
      "meta_description": "Example Brand builds fast, scalable web applications and cloud solutions for businesses. Contact us today for a free project consultation.",
      "issues_found": ["Missing alt text on several images", "Meta description under 140 characters"],
      "supporting_content": [
        {
          "content_type": "Blog topic",
          "title": "Choosing Between Monolith and Microservices for Startups",
          "target_keyword": "microservices for startups",
          "purpose": "Attract early-stage technical founders"
        }
      ]
    },
    "top_services": [
      {
        "name": "Custom Web Development",
        "description": "Full-stack web application development.",
        "target_industry": "Technology & SaaS",
        "target_customer": "Product Managers & Founders",
        "main_benefit": "High-performance, scalable web apps",
        "source": "website_content"
      }
    ],
    "target_audience": {
      "primary_audience": ["Startups", "Growing SMBs"],
      "secondary_audience": ["Enterprise Innovation Teams"],
      "industries": ["Technology", "Fintech", "E-commerce"],
      "business_types": ["B2B", "Direct-to-Consumer"],
      "customer_profiles": ["CTO", "Head of Engineering", "Small Business Owner"],
      "geographic_focus": "Global",
      "customer_needs": ["Modern web applications", "Scalable cloud infrastructure"],
      "customer_challenges": ["High legacy maintenance", "In-house talent shortage"],
      "interests": ["Cloud-native technology", "Agile development"],
      "recommended_segments": [
        {
          "audience": "Seed and Series A Startups",
          "business_type": "B2B SaaS",
          "requirement": "MVP Development & Cloud Architecture"
        }
      ]
    }
  },
  "metadata": {
    "llm_model": "openai/gpt-oss-120b",
    "pages_analyzed": ["https://example.com"],
    "content_chars_sent": 4200,
    "usage": {
      "input_tokens": 1200,
      "output_tokens": 1500,
      "estimated_cost_usd": 0.00108
    },
    "total_time_ms": 3200,
    "cached": false,
    "analyzed_at": "2026-11-27T17:00:00+00:00"
  }
}
```

---

## LLM Platform & Model Research

### A. Provider and Model Comparison

| Provider / Host | Model | Pricing (Input / Output per 1M tokens) | Measured / Typical Latency | Accuracy / Reasoning Quality | Context Window | Structured JSON Reliability |
|---|---|---|---|---|---|---|
| **Groq (OpenAI GPT-OSS)** | `openai/gpt-oss-120b` *(Recommended)* | $0.15 / $0.60 | ~2.5s – 4.5s | High (strong multi-section reasoning, grounded facts) | 128k | Excellent (`json_object` mode) |
| **Groq (OpenAI GPT-OSS)** | `openai/gpt-oss-20b` *(Fallback)* | $0.075 / $0.30 | ~1.0s – 2.0s | Moderate (adequate for summary, slightly simpler SEO) | 128k | Good |
| **OpenAI** | `gpt-4o-mini` | $0.15 / $0.60 | ~3.0s – 5.0s | High | 128k | Excellent |
| **Anthropic** | `claude-3-5-haiku` | $0.80 / $4.00 | ~2.0s – 3.5s | High | 200k | Excellent |

### B. Final Model Selection

- **Recommended Provider**: Groq
- **Recommended Model**: `openai/gpt-oss-120b`
- **Fallback Model**: `openai/gpt-oss-20b`
- **Reasoning**:
  1. **Speed & Latency**: Groq's LPU inference engine delivers tokens significantly faster than standard cloud API providers (~2.5s average response time for multi-section generation).
  2. **Cost-Efficiency**: At $0.15 / 1M input tokens and $0.60 / 1M output tokens, an average analysis costs approximately **$0.001 – $0.002 per request**.
  3. **Reliable JSON Schema Output**: Native JSON object mode guarantees clean parsing without regex extraction.

### C. Cost Optimization Techniques

1. **HTML Pre-cleaning**: Script tags, inline CSS, SVG, iframes, navigation headers, and boilerplate are stripped before tokenization, reducing token consumption by up to 70%.
2. **Single-Pass Prompt**: All 5 sections are generated in a single consolidated prompt instead of 5 separate API calls, avoiding repeated transmission of the extracted website text.
3. **Response Caching**: Valid analysis results are cached with a 6-hour TTL in memory, eliminating redundant calls for repeat URLs.
4. **Content Length Bounds**: Website content is trimmed to a reasonable character ceiling (~14,000 characters) to keep prompt tokens bounded.
