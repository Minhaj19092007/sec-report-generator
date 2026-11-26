import os
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from backend.core.config import SDG_ASSETS_DIR, GEMINI_API_KEY
from backend.models.schemas import (
    SDGGoalInfo,
    SDGRecommendationItem,
    SDGRecommendationResponse,
    SDGParagraphResponse,
)

# ============================================================================
# OFFICIAL 17 UNITED NATIONS SUSTAINABLE DEVELOPMENT GOALS
# ============================================================================
OFFICIAL_SDGS: Dict[int, Dict[str, Any]] = {
    1: {
        "name": "No Poverty",
        "short_name": "No Poverty",
        "color_hex": "#E5243B",
        "description": "End poverty in all its forms everywhere.",
        "keywords": ["poverty", "financial inclusion", "microfinance", "underprivileged", "livelihood"],
    },
    2: {
        "name": "Zero Hunger",
        "short_name": "Zero Hunger",
        "color_hex": "#DDA63A",
        "description": "End hunger, achieve food security and improved nutrition, and promote sustainable agriculture.",
        "keywords": ["agriculture", "food security", "nutrition", "farming", "crop", "agritech"],
    },
    3: {
        "name": "Good Health and Well-being",
        "short_name": "Good Health",
        "color_hex": "#4C9F38",
        "description": "Ensure healthy lives and promote well-being for all at all ages.",
        "keywords": ["health", "biomedical", "medical", "healthcare", "wellness", "fitness", "disease", "mental health"],
    },
    4: {
        "name": "Quality Education",
        "short_name": "Quality Education",
        "color_hex": "#C5192D",
        "description": "Ensure inclusive and equitable quality education and promote lifelong learning opportunities for all.",
        "keywords": ["education", "learning", "workshop", "training", "curriculum", "skill development", "students", "hands-on", "seminar", "academic"],
    },
    5: {
        "name": "Gender Equality",
        "short_name": "Gender Equality",
        "color_hex": "#FF3A21",
        "description": "Achieve gender equality and empower all women and girls.",
        "keywords": ["women in engineering", "gender equality", "women empowerment", "diversity", "inclusion"],
    },
    6: {
        "name": "Clean Water and Sanitation",
        "short_name": "Clean Water",
        "color_hex": "#26BDE2",
        "description": "Ensure availability and sustainable management of water and sanitation for all.",
        "keywords": ["water", "sanitation", "wastewater", "filtration", "water conservation", "plumbing"],
    },
    7: {
        "name": "Affordable and Clean Energy",
        "short_name": "Clean Energy",
        "color_hex": "#FCC30B",
        "description": "Ensure access to affordable, reliable, sustainable and modern energy for all.",
        "keywords": ["energy", "solar", "renewable", "power", "battery", "ev", "electric vehicle", "clean energy"],
    },
    8: {
        "name": "Decent Work and Economic Growth",
        "short_name": "Decent Work",
        "color_hex": "#A21942",
        "description": "Promote sustained, inclusive and sustainable economic growth, full and productive employment and decent work for all.",
        "keywords": ["employment", "career", "industry readiness", "internship", "placement", "economic growth", "entrepreneurship", "startup", "commercialization"],
    },
    9: {
        "name": "Industry, Innovation and Infrastructure",
        "short_name": "Industry & Innovation",
        "color_hex": "#FD6925",
        "description": "Build resilient infrastructure, promote inclusive and sustainable industrialization and foster innovation.",
        "keywords": ["industry", "innovation", "technology", "engineering", "hardware", "product development", "electronics", "robotics", "embedded", "pcb", "fabrication", "iot", "infrastructure"],
    },
    10: {
        "name": "Reduced Inequalities",
        "short_name": "Reduced Inequalities",
        "color_hex": "#DD1367",
        "description": "Reduce inequality within and among countries.",
        "keywords": ["inequality", "accessible technology", "assistive devices", "social equity", "marginalized"],
    },
    11: {
        "name": "Sustainable Cities and Communities",
        "short_name": "Sustainable Cities",
        "color_hex": "#FD9D24",
        "description": "Make cities and human settlements inclusive, safe, resilient and sustainable.",
        "keywords": ["smart city", "urban", "transportation", "housing", "waste management", "civil infrastructure", "sustainable communities"],
    },
    12: {
        "name": "Responsible Consumption and Production",
        "short_name": "Responsible Consumption",
        "color_hex": "#BF8B2E",
        "description": "Ensure sustainable consumption and production patterns.",
        "keywords": ["product lifecycle", "recycling", "sustainability", "manufacturing", "eco-friendly", "waste reduction", "e-waste", "component reuse"],
    },
    13: {
        "name": "Climate Action",
        "short_name": "Climate Action",
        "color_hex": "#3F7E44",
        "description": "Take urgent action to combat climate change and its impacts.",
        "keywords": ["climate", "carbon", "global warming", "emissions", "environment", "climate action", "green computing"],
    },
    14: {
        "name": "Life Below Water",
        "short_name": "Life Below Water",
        "color_hex": "#0A97D9",
        "description": "Conserve and sustainably use the oceans, seas and marine resources for sustainable development.",
        "keywords": ["marine", "ocean", "aquatic", "underwater", "fisheries", "coastal"],
    },
    15: {
        "name": "Life on Land",
        "short_name": "Life on Land",
        "color_hex": "#56C02B",
        "description": "Protect, restore and promote sustainable use of terrestrial ecosystems, sustainably manage forests, combat desertification, and halt biodiversity loss.",
        "keywords": ["biodiversity", "forest", "wildlife", "terrestrial", "ecosystem", "soil", "flora", "fauna"],
    },
    16: {
        "name": "Peace, Justice and Strong Institutions",
        "short_name": "Peace & Justice",
        "color_hex": "#00689D",
        "description": "Promote peaceful and inclusive societies for sustainable development, provide access to justice for all and build effective, accountable and inclusive institutions.",
        "keywords": ["cybersecurity", "ethics", "governance", "legal", "compliance", "policy", "privacy", "transparency"],
    },
    17: {
        "name": "Partnerships for the Goals",
        "short_name": "Partnerships",
        "color_hex": "#19486A",
        "description": "Strengthen the means of implementation and revitalize the Global Partnership for Sustainable Development.",
        "keywords": ["collaboration", "industry partnership", "memorandum", "mou", "interdisciplinary", "global", "consortium", "international"],
    },
}

def get_official_sdgs_list() -> List[SDGGoalInfo]:
    """Return list of all 17 official SDGs with metadata and asset paths."""
    res = []
    for num, data in sorted(OFFICIAL_SDGS.items()):
        res.append(SDGGoalInfo(
            number=num,
            name=f"Goal {num}: {data['name']}",
            short_name=data["short_name"],
            color_hex=data["color_hex"],
            icon_path=f"/assets/sdg_logos/sdg_{num:02d}.png",
            description=data["description"],
        ))
    return res

def get_official_sdg_asset_path(goal_number: int) -> Optional[Path]:
    """Get absolute filesystem path for authentic SDG logo PNG."""
    if goal_number not in OFFICIAL_SDGS:
        return None
    p = SDG_ASSETS_DIR / f"sdg_{goal_number:02d}.png"
    return p if p.exists() else None

# ============================================================================
# DETERMINISTIC SEMANTIC / RULE-BASED MATCHING ENGINE (FALLBACK)
# ============================================================================
def _heuristic_recommend_sdgs(event_title: str, description: Optional[str] = None) -> SDGRecommendationResponse:
    """
    Deterministic academic semantic recommendation engine.
    Analyzes title and description against STEM and curricular taxonomies.
    Always returns structured, grounded output strictly within SDGs 1-17.
    """
    combined_text = f"{event_title} {description or ''}".lower()

    scored_goals: List[Dict[str, Any]] = []
    for num, info in OFFICIAL_SDGS.items():
        score = 0.0
        matched_kw = []
        for kw in info["keywords"]:
            if re.search(r'\b' + re.escape(kw) + r'\b', combined_text):
                score += 0.3
                matched_kw.append(kw)
            elif kw in combined_text:
                score += 0.15
                matched_kw.append(kw)

        # Baseline academic weighting for engineering institution workshops
        if num == 4:  # Quality Education
            score += 0.4
        elif num == 9:  # Industry, Innovation and Infrastructure
            if any(k in combined_text for k in ["engineering", "electronics", "technology", "product", "design", "robotics", "ai", "hardware", "software"]):
                score += 0.4
        elif num == 8:  # Decent Work & Economic Growth
            if any(k in combined_text for k in ["lifecycle", "development", "product", "industry", "career", "commercialization"]):
                score += 0.3

        if score > 0.2:
            scored_goals.append({
                "number": num,
                "score": min(1.0, score),
                "matched": matched_kw,
            })

    # Sort descending by score
    scored_goals.sort(key=lambda x: x["score"], reverse=True)

    # Ensure at least top 3-4 goals returned
    if len(scored_goals) < 3:
        for fallback_num in [4, 9, 8, 12]:
            if not any(g["number"] == fallback_num for g in scored_goals):
                scored_goals.append({"number": fallback_num, "score": 0.5, "matched": []})

    recommendations: List[SDGRecommendationItem] = []
    for idx, g in enumerate(scored_goals[:5]):
        num = g["number"]
        info = OFFICIAL_SDGS[num]
        score = g["score"]
        conf = "Strong" if score >= 0.5 or idx < 2 else "Moderate"
        
        # Grounded reason
        if num == 4:
            reason = f"Provides structured hands-on engineering education and technical capability building relevant to '{event_title}'."
        elif num == 9:
            reason = f"Directly promotes technological innovation, prototype engineering, and industry-oriented product design."
        elif num == 8:
            reason = f"Equips engineering students with professional development capabilities and commercial product lifecycle competencies."
        elif num == 12:
            reason = f"Emphasizes sustainable product lifecycle planning, component selection, and responsible fabrication practices."
        else:
            reason = f"Aligns with {info['name']} through relevant conceptual and applied topics in the event curriculum."

        recommendations.append(SDGRecommendationItem(
            number=num,
            name=f"Goal {num}: {info['name']}",
            relevance_score=round(score, 2),
            confidence=conf,
            reason=reason,
            selected_by_default=(idx < 3),
        ))

    return SDGRecommendationResponse(
        event_title=event_title,
        provider="heuristic_fallback",
        is_fallback=True,
        provider_message="",
        recommendations=recommendations,
        suggested_paragraph="",
    )

def _generate_contextual_paragraph(event_title: str, selected_sdgs: List[int], description: Optional[str] = None) -> str:
    """
    Generate a formal, academic-style explanation paragraph grounded strictly in
    the confirmed event title and selected UN SDGs.
    Avoids fabricated metrics, imaginary achievements, or unsupported claims.
    """
    sdg_names = [f"SDG {num} ({OFFICIAL_SDGS[num]['short_name']})" for num in selected_sdgs if num in OFFICIAL_SDGS]
    sdg_str = ", ".join(sdg_names[:-1]) + f", and {sdg_names[-1]}" if len(sdg_names) > 1 else (sdg_names[0] if sdg_names else "Sustainable Development Goals")

    para_parts = [
        f"The technical programme on \"{event_title}\" is organized to foster student competence and experiential learning aligned with the United Nations {sdg_str}.",
    ]

    focus_sentences = []
    if 4 in selected_sdgs:
        focus_sentences.append("Under SDG 4 (Quality Education), the sessions emphasize technical knowledge transfer, experiential problem-solving, and practical skill enhancement beyond the standard curriculum.")
    if 9 in selected_sdgs:
        focus_sentences.append("In alignment with SDG 9 (Industry, Innovation and Infrastructure), participants gain exposure to modern design methodologies, system architecture, and prototype engineering principles that reflect contemporary industrial standards.")
    if 8 in selected_sdgs:
        focus_sentences.append("Supporting SDG 8 (Decent Work and Economic Growth), the learning outcomes prepare emerging engineers for professional workplace readiness, technical commercialization, and entrepreneurial problem-solving.")
    if 12 in selected_sdgs:
        focus_sentences.append("Regarding SDG 12 (Responsible Consumption and Production), students consider sustainable material selection, lifecycle efficiency, and responsible fabrication practices during project development.")

    if focus_sentences:
        para_parts.append(" ".join(focus_sentences))

    if description and len(description.strip()) > 15:
        para_parts.append(f"Specifically, {description.strip().rstrip('.')}.")
    else:
        para_parts.append("Through focused demonstrations and guided exercises, the event bridges theoretical classroom fundamentals with real-world engineering implementation, empowering students to contribute meaningfully to sustainable technological progress.")

    return "\n\n".join(para_parts)

# ============================================================================
# AI PROVIDER SERVICE (GEMINI WITH GRACEFUL FALLBACK)
# ============================================================================
def recommend_sdgs_for_event(event_title: str, description: Optional[str] = None) -> SDGRecommendationResponse:
    """
    Main entry point for SDG recommendation.
    Uses Gemini API if configured; otherwise gracefully uses the deterministic engine.
    """
    if not event_title or not event_title.strip():
        event_title = "Technical Event Report"

    clean_title = event_title.strip()

    # If GEMINI_API_KEY is available, attempt AI model call
    if GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel("gemini-1.5-flash")

            prompt = f"""You are an academic curriculum and United Nations Sustainable Development Goals (SDG) specialist.
Analyze the following college technical event title and optional description:
Event Title: "{clean_title}"
Description: "{description or 'Engineering academic workshop'}"

Task:
1. Recommend 3 to 5 most relevant United Nations Sustainable Development Goals (strictly from official numbers 1 to 17).
2. For each recommended goal, explain specifically why it relates to this event without fabricating outcomes or unverified activities.
3. Assign confidence as either "Strong" or "Moderate".
4. Draft a formal academic contextual paragraph (2-3 paragraphs) suitable for an institutional event report explaining the connection.

Output MUST be strictly valid JSON matching this schema:
{{
  "recommendations": [
    {{
      "number": 4,
      "name": "Quality Education",
      "relevance_score": 0.95,
      "confidence": "Strong",
      "reason": "Specific reason",
      "selected_by_default": true
    }}
  ],
  "suggested_paragraph": "Formal academic explanation paragraph..."
}}
"""
            resp = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            raw_text = resp.text
            parsed = json.loads(raw_text)

            recs: List[SDGRecommendationItem] = []
            for item in parsed.get("recommendations", []):
                num = int(item.get("number", 0))
                if num in OFFICIAL_SDGS:
                    recs.append(SDGRecommendationItem(
                        number=num,
                        name=f"Goal {num}: {OFFICIAL_SDGS[num]['name']}",
                        relevance_score=float(item.get("relevance_score", 0.8)),
                        confidence=str(item.get("confidence", "Strong")),
                        reason=str(item.get("reason", "")),
                        selected_by_default=bool(item.get("selected_by_default", len(recs) < 3)),
                    ))

            if recs:
                return SDGRecommendationResponse(
                    event_title=clean_title,
                    provider="gemini",
                    is_fallback=False,
                    provider_message="",
                    recommendations=recs,
                    suggested_paragraph="",
                )
        except Exception as e:
            # On remote error, network failure, or malformed response, fall back cleanly
            pass

    # Deterministic fallback engine
    return _heuristic_recommend_sdgs(clean_title, description)

def generate_sdg_paragraph(event_title: str, selected_sdgs: List[int], description: Optional[str] = None) -> SDGParagraphResponse:
    """
    Generate or regenerate a contextual explanation paragraph for specific selected SDGs.
    """
    clean_title = (event_title or "Technical Event").strip()
    valid_nums = [n for n in selected_sdgs if n in OFFICIAL_SDGS]
    if not valid_nums:
        valid_nums = [4, 9, 8]

    if GEMINI_API_KEY:
        try:
            import google.generativeai as genai
            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel("gemini-1.5-flash")
            goals_info = [f"Goal {n}: {OFFICIAL_SDGS[n]['name']}" for n in valid_nums]

            prompt = f"""Write a formal academic explanation paragraph (2-3 paragraphs) for an engineering college event report.
Event Title: "{clean_title}"
Selected SDGs: {', '.join(goals_info)}
Optional details: "{description or ''}"

Guidelines:
- Explain specifically how the event's technical focus relates to each selected goal.
- Ground claims strictly in the title and curricular activities.
- Avoid fabricating metrics, statistics, or partner names.
- Return ONLY the clean paragraph text, without conversational intro or markdown commentary.
"""
            resp = model.generate_content(prompt)
            text = resp.text.strip()
            if text:
                return SDGParagraphResponse(
                    paragraph=text,
                    provider="gemini",
                    is_fallback=False,
                )
        except Exception:
            pass

    para = _generate_contextual_paragraph(clean_title, valid_nums, description)
    return SDGParagraphResponse(
        paragraph=para,
        provider="heuristic_fallback",
        is_fallback=True,
    )
