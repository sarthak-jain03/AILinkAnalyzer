from __future__ import annotations

from app.schemas import ComparisonRow, Competitor, CompetitorAnalysis


def label_competitors(raw_competitors: list[dict], brand_name: str, site_text: str) -> list[Competitor]:
    comps = []
    seen = set()
    lower_text = site_text.lower()
    for c in raw_competitors:
        name = c.get("name", "")
        if not name or name.lower() in seen or name.lower() == brand_name.lower():
            continue
        seen.add(name.lower())
        source = "mentioned_on_website" if name.lower() in lower_text else "ai_suggestion"
        comps.append(Competitor(
            name=name,
            website=c.get("website", ""),
            main_service=c.get("main_service", ""),
            target_market=c.get("target_market", ""),
            key_strength=c.get("key_strength", ""),
            strengths=c.get("strengths", []),
            weaknesses_or_gaps=c.get("weaknesses_or_gaps", []),
            opportunity_vs_competitor=c.get("opportunity_vs_competitor", ""),
            source=source,
        ))
    return comps


def build_comparison_table(brand_name: str, ca: dict, competitors: list[Competitor]) -> list[ComparisonRow]:
    products = ca.get("main_products_services", [])
    main_service = products[0] if products else "Not specified"
    rows = [
        ("Brand Name", brand_name, lambda c: c.name),
        ("Main Service", main_service, lambda c: c.main_service),
        ("Target Market", ca.get("target_market", ""), lambda c: c.target_market),
        ("Key Strength", ca.get("key_strength", ""), lambda c: c.key_strength),
        ("Opportunity", (ca.get("positioning_opportunities") or [""])[0] if ca.get("positioning_opportunities") else "",
         lambda c: c.opportunity_vs_competitor),
    ]
    return [
        ComparisonRow(attribute=attr, your_brand=val, competitors={c.name: fn(c) for c in competitors})
        for attr, val, fn in rows
    ]


def build_competitor_analysis(ca: dict, brand_name: str, site_text: str) -> CompetitorAnalysis:
    competitors = label_competitors(ca.get("competitors", []), brand_name, site_text)
    comparison = build_comparison_table(brand_name, ca, competitors)
    return CompetitorAnalysis(
        brand_overview=ca.get("brand_overview", ""),
        main_category=ca.get("main_category", ""),
        main_products_services=ca.get("main_products_services", []),
        target_market=ca.get("target_market", ""),
        key_strength=ca.get("key_strength", ""),
        competitors=competitors,
        comparison_table=comparison,
        strengths=ca.get("competitive_advantages", []),
        opportunities=ca.get("positioning_opportunities", []),
    )
