import io
import pytest
from pathlib import Path
import docx

from backend.services.analyzer import analyze_docx
from backend.services.modifier import modify_docx
from backend.services.sdg_service import (
    get_official_sdgs_list,
    recommend_sdgs_for_event,
    generate_sdg_paragraph,
)
from backend.models.schemas import ElementModification
from backend.core.config import PROCESSED_DIR

SAMPLE_PATH = Path("sample/Idea to Complete Electronics Product Development Lifecycle report.docx")

def test_official_sdgs_metadata():
    """Verify that all 17 official UN SDGs are returned with valid properties and bundled logo paths."""
    goals = get_official_sdgs_list()
    assert len(goals) == 17
    for i, g in enumerate(goals, start=1):
        assert g.number == i
        assert len(g.name) > 3
        assert g.color_hex.startswith("#")
        backend_logo = Path("backend/assets/sdg_logos") / f"sdg_{i:02d}.png"
        frontend_logo = Path("frontend/public") / g.icon_path.lstrip("/")
        assert backend_logo.exists(), f"Backend logo missing: {backend_logo}"
        assert frontend_logo.exists(), f"Frontend logo missing: {frontend_logo}"

def test_sdg_recommendation_fallback_engine():
    """Verify deterministic recommendation for electronics / technical event title."""
    title = "Idea to Complete Electronics Product Development Lifecycle"
    rec_resp = recommend_sdgs_for_event(title)

    assert rec_resp.event_title == title
    assert len(rec_resp.recommendations) >= 2

    # Expect SDG 9 (Industry, Innovation and Infrastructure) and SDG 4 (Quality Education)
    sdg_numbers = [item.number for item in rec_resp.recommendations]
    assert 9 in sdg_numbers or 4 in sdg_numbers
    for item in rec_resp.recommendations:
        assert item.confidence in ("Strong", "Moderate", "high", "medium")
        assert len(item.reason) > 5

def test_sdg_contextual_paragraph_generation():
    """Verify generation of formal academic explanation paragraph."""
    title = "Idea to Complete Electronics Product Development Lifecycle"
    para_resp = generate_sdg_paragraph(
        event_title=title,
        selected_sdgs=[4, 9, 12],
    )
    assert len(para_resp.paragraph) > 50
    assert "Quality Education" in para_resp.paragraph or "Goal 4" in para_resp.paragraph or "Education" in para_resp.paragraph or "Goal" in para_resp.paragraph

def test_annexure_vii_sdg_docx_replacement():
    """Verify safe DOCX replacement of Annexure VII while strictly preserving committee members."""
    mod = ElementModification(
        element_id="annexure_vii_description",
        replacement_type="textarea",
        selected_sdgs=[4, 8, 9, 12],
        event_title="Smart IoT Embedded System Development Workshop",
        sdg_paragraph="This workshop directly supports SDG 4 (Quality Education), SDG 8 (Decent Work and Economic Growth), SDG 9 (Industry, Innovation and Infrastructure), and SDG 12 (Responsible Consumption and Production) by providing hands-on hardware prototyping experience to engineering students."
    )

    res = modify_docx(SAMPLE_PATH, [mod], "modified_sdg.docx")
    assert res.changes_count == 1
    assert res.validation.is_valid is True

    mod_doc_path = PROCESSED_DIR / res.modified_filename
    assert mod_doc_path.exists()

    doc = docx.Document(str(mod_doc_path))

    # Verify Annexure VII heading exists
    vii_headings = [p.text.strip() for p in doc.paragraphs if "Annexure- VII" in p.text]
    assert len(vii_headings) >= 1

    # Verify event title is inserted in Annexure VII
    title_paras = [p.text.strip() for p in doc.paragraphs if "Smart IoT Embedded System Development Workshop" in p.text]
    assert len(title_paras) >= 1

    # Verify contextual paragraph text exists
    body_paras = [p.text.strip() for p in doc.paragraphs if "hands-on hardware prototyping experience" in p.text]
    assert len(body_paras) >= 1

    # STRICT CHECK: Verify Chief Patron, Advisory Committee, and Programme Coordinators are preserved!
    cp_paras = [p.text.strip() for p in doc.paragraphs if "Chief Patron" in p.text]
    assert len(cp_paras) == 1

    veeraiyan_paras = [p.text.strip() for p in doc.paragraphs if "Veeraiyan" in p.text]
    assert len(veeraiyan_paras) >= 1

    adv_paras = [p.text.strip() for p in doc.paragraphs if "Advisory Committee" in p.text]
    assert len(adv_paras) == 1

    coord_paras = [p.text.strip() for p in doc.paragraphs if "Programme Coordinators" in p.text]
    assert len(coord_paras) == 1
