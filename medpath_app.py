"""
MedPath - Healthcare Coordination Platform

Streamlit frontend.

Run:
    streamlit run medpath_app.py

Authentication:
    Streamlit -> api_client.py -> FastAPI -> SQLite

The medical-record prototype data is currently stored locally in:
    data/-s.json

Authentication/user data is NOT read from users.json.
"""

import streamlit as st

import json
import os
import re
import io
import uuid
from datetime import datetime, date
try:
    import qrcode
except ImportError:
    qrcode = None
from PIL import Image
import requests as http_requests
from api_client import (
    register_user,
    login_user,
    get_current_user,
    get_patient_evidence,
    get_patient_evidence_graph,
    get_evidence_details,
    ingest_patient_evidence,
    send_patient_chat,
    get_patient_ai_summary,
    start_case,
    submit_case_answer,
    get_latest_case,
    submit_case_for_review,
    confirm_case,
    get_case_queue,
    get_patient_fhir,
    get_patient_abha,
    get_care_plans,
    create_care_plan,
    get_clinical_notes,
    create_clinical_note,
    get_patient_consent,
    update_patient_consent,
    get_patient_preferences,
    update_patient_preferences,
    get_patient_longitudinal_patterns,
    update_user_profile,
)
from backend.case_engine import (
    QUESTION_CATALOG,
    QUESTION_SEQUENCE,
    evaluate_red_flags,
    extract_clinical_dimensions,
    determine_next_question,
    parse_ayush_profile,
    generate_physician_summary,
)
from backend.fhir_service import generate_mock_abha, export_fhir_r4_bundle
from sih_ui_components import (
    start_health_case_page,
    consultation_page,
    consultation_preparation_page,
    doctor_clinical_review_page,
    doctor_clinical_cockpit_page,
    chw_case_registration_page,
    chw_assisted_case_taking_page,
)
from i18n_system import (
    t,
    get_current_language,
    set_current_language,
    render_language_selector,
    render_settings_language_form,
)
from data_normalization import (
    map_transcript_to_symptoms,
    safe_get,
    display_value,
    normalize_response,
    normalize_list,
    normalize_patient_record,
    normalize_symptom,
    normalize_symptoms,
    normalize_medication,
    normalize_medications,
    normalize_lab,
    normalize_labs,
    normalize_condition,
    normalize_conditions,
    normalize_timeline_event,
    normalize_timeline,
    normalize_care_plan,
    normalize_care_plans,
    normalize_document,
    normalize_documents,
    extract_symptoms,
    extract_medications,
    extract_timeline,
    extract_care_plans,
    extract_documents,
)
import importlib
import clinical_ui_system
if not hasattr(clinical_ui_system, "render_medication_history_separated"):
    importlib.reload(clinical_ui_system)

from clinical_ui_system import (
    md_html,
    get_icon,
    inject_clinical_design_system,
    inject_accessibility_styles,
    render_brand_header,
    render_clinical_patient_header,
    render_connected_timeline,
    render_structured_clinical_intake,
    render_structured_ai_summary,
    render_document_card,
    render_empty_state,
    render_friendly_error,
    render_care_journey_report,
    render_care_journey_strip,
    render_consultation_ready_badge,
    render_health_card,
    render_ayush_assessment_report,
    render_ayush_assessment_card,
    render_patient_card,
    render_voice_input_widget,
    render_audio_narrator_button,
    render_elevenlabs_listen_button,
    render_loading_state,
    render_longitudinal_what_changed,
    render_medication_history_separated,
    render_patient_journey_insights,
    render_clinical_alerts_by_priority,
    render_doctor_selection_component,
    render_voice_case_intake,
    calculate_consultation_slot,
    generate_consultation_token,
)

import graphviz
from streamlit_agraph import Node, Edge, Config
try:
    from streamlit_agraph import _agraph
    def safe_agraph(nodes, edges, config, key=None):
        import json
        node_ids = [node.id for node in nodes]
        if len(node_ids) > len(set(node_ids)):
            st.warning("Duplicated node IDs exist.")
        nodes_data = [node.to_dict() for node in nodes]
        edges_data = [edge.to_dict() for edge in edges]
        config_json = json.dumps(config.__dict__)
        data = {"nodes": nodes_data, "edges": edges_data}
        data_json = json.dumps(data)
        return _agraph(data=data_json, config=config_json, key=key)
    agraph = safe_agraph
except Exception:
    from streamlit_agraph import agraph
import streamlit.components.v1 as components

# ==============================================================
# CONFIG
# ==============================================================

APP_NAME = "MedPath"
APP_ICON = "+"
TAGLINE = "Connecting every step of the healthcare journey."

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

PATIENTS_FILE = os.path.join(DATA_DIR, "patients.json")
#medical document storage 

UPLOADS_DIR = os.path.join(DATA_DIR, "uploads") 
ROLES = ["Patient", "Doctor", "CHW"]

TIMELINE_EVENT_TYPES = [
    "Patient Input",
    "Voice Intake",
    "Consultation",
    "Symptom",
    "Diagnosis",
    "Laboratory Test",
    "Prescription",
    "Hospital Visit",
    "Follow-up",
    "Medical Document",
]


st.set_page_config(
    page_title=f"{APP_NAME} - Healthcare Coordination",
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject clinical-grade styling across entire application
inject_clinical_design_system()
inject_accessibility_styles(
    large_text=st.session_state.get("large_text_mode", False),
    high_contrast=st.session_state.get("high_contrast_mode", False)
)


# ==============================================================
# LOCAL PATIENT DATA HELPERS
# ==============================================================

def ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(UPLOADS_DIR, exist_ok=True)

def load_db(path):
    ensure_data_dir()

    if not os.path.exists(path):
        return {}

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict):
            if "patients.json" in str(path).lower():
                return {pid: normalize_patient_record(prec) if isinstance(prec, dict) else prec for pid, prec in data.items()}
            return data

        return {}

    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return {}


def save_db(path, data):
    ensure_data_dir()

    with open(path, "w", encoding="utf-8") as file:
        json.dump(
            data,
            file,
            indent=2,
            ensure_ascii=False,
            default=str,
        )


def new_id(prefix):
    return f"{prefix}{uuid.uuid4().hex[:8].upper()}"


def create_empty_patient_record(
    patient_id,
    name,
    linked_user_id=None,
    date_of_birth=None,
    gender=None,
    phone=None,
):
    return {
        "patient_id": patient_id,
        "linked_user_id": linked_user_id,
        "name": name,
        "date_of_birth": date_of_birth,
        "age": None,
        "gender": gender,
        "bloodGroup": None,
        "phone": phone,
        "symptoms": [],
        "labs": [],
        "medications": [],
        "documents": [],
        "timeline": [],
        "appointments": [],
        "additional": {},
        "createdAt": datetime.now().isoformat(),
    }


def ensure_patient_record(user):
    """
    Make sure the local prototype patient record exists and is properly normalized.

    Authentication comes from FastAPI/SQLite.
    The medical-record prototype currently uses patients.json.
    """

    if not user:
        return None

    patient_id = user.get("patient_id")

    if not patient_id:
        return None

    patients = load_db(PATIENTS_FILE)

    if patient_id not in patients:
        patients[patient_id] = create_empty_patient_record(
            patient_id=patient_id,
            name=user.get("full_name", "Patient"),
            linked_user_id=user.get("user_id"),
            date_of_birth=user.get("date_of_birth"),
            gender=user.get("gender"),
            phone=user.get("mobile"),
        )

        save_db(PATIENTS_FILE, patients)

    rec = patients[patient_id]
    return normalize_patient_record(rec) if rec else None


def get_patient_record(patient_id):
    if not patient_id:
        return None, {}

    patients = load_db(PATIENTS_FILE)

    patient = patients.get(patient_id)
    if patient:
        patient = normalize_patient_record(patient)

    return patient, patients


def save_patient_record(patient_id, record, patients=None):
    if not patient_id:
        return

    if patients is None:
        patients = load_db(PATIENTS_FILE)

    norm_record = normalize_patient_record(record) if isinstance(record, dict) else record
    patients[patient_id] = norm_record

    save_db(PATIENTS_FILE, patients)


def clean_atomic_name(text: str, max_words: int = 4) -> str:
    """
    Cleans a clinical finding or entity text to ensure it is atomic, title-cased,
    and strictly concise (<= 3-4 words max). Strips all stray, unmatched brackets/parens.
    """
    if not text:
        return "Clinical Finding"
    cleaned = str(text).strip()
    # Strip full enclosing outer parens/brackets first
    cleaned = re.sub(r'^[\(\[\{](.*)[\)\]\}]$', r'\1', cleaned).strip()
    # Remove interior parentheticals
    cleaned = re.sub(r'[\(\[\{].*?[\)\]\}]', '', cleaned).strip()
    # Split on em dash, en dash, colon, semicolon
    cleaned = re.split(r'[—–:;]', cleaned)[0].strip()
    # Strip any stray unmatched brackets or parentheses anywhere
    cleaned = re.sub(r'[\(\)\[\]\{\}]', '', cleaned).strip()
    cleaned = re.sub(r'[:;,.]+$', '', cleaned).strip()
    cleaned = re.sub(r'(?i)^(only|presence of|documented|the)\s+', '', cleaned).strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    words = cleaned.split()
    if not words:
        return "Clinical Finding"
    if len(words) > max_words:
        cleaned = " ".join(words[:max_words])
    return cleaned.title()


def normalize_confidence(conf_val, likelihood=None, is_not_tested=False, is_direct_lab=False, is_negative=False):
    """
    Calculates a realistic, varied confidence rating:
    - NOT_YET_TESTED nodes (missing / recommended) -> 'Medium' or 'Low'
    - Confirmed direct lab measurements with explicit values -> 'High'
    - Qualitative / differential findings -> follows LLM assessment ('High', 'Medium', 'Low')
    """
    if is_not_tested:
        return "Medium"

    if conf_val is not None:
        try:
            val = float(conf_val)
            if val > 1.0:
                if val >= 85:
                    return "High"
                elif val >= 60:
                    return "Medium"
                else:
                    return "Low"
            else:
                if val >= 0.85:
                    return "High"
                elif val >= 0.60:
                    return "Medium"
                else:
                    return "Low"
        except (ValueError, TypeError):
            c_str = str(conf_val).strip()
            if c_str.capitalize() in ["High", "Medium", "Low"]:
                return c_str.capitalize()

    if likelihood:
        l_str = str(likelihood).strip().capitalize()
        if l_str in ["High", "Medium", "Low"]:
            return l_str

    if is_direct_lab:
        return "High"

    return "Medium"


def parse_atomic_findings(raw_ev, pattern=None, source_doc_id=None, source_doc_name=None):
    """
    Extracts atomic, discrete clinical findings from raw prose or n8n evidence strings.
    Converts complex sentences with missing tests or compound findings into individual EvidenceNode dicts.
    """
    findings = []
    text = str(raw_ev).strip()
    if not text:
        return findings

    pat_conf = pattern.get("confidence") if isinstance(pattern, dict) else None
    pat_like = pattern.get("likelihood") if isinstance(pattern, dict) else None

    # Step 0: Semicolon split
    clauses = [c.strip() for c in re.split(r';', text) if c.strip()]
    if len(clauses) > 1:
        for cl in clauses:
            findings.extend(parse_atomic_findings(cl, pattern, source_doc_id, source_doc_name))
        return findings

    # Step 1: Document Reference Check
    if any(w in text.lower() for w in [".pdf", ".docx", "report dated", "laboratory report"]):
        doc_name = "CBC Report" if "cbc" in text.lower() else "Laboratory Report"
        date_match = re.search(r'\d{1,2}\s+[A-Za-z]{3}\s+\d{4}', text)
        val = date_match.group(0) if date_match else "Documented"
        findings.append({
            "name": doc_name,
            "value": val,
            "unit": None,
            "evidence_type": "DOCUMENT",
            "evidence_state": "PRESENT",
            "confidence": normalize_confidence(pat_conf, pat_like)
        })
        return findings

    # Step 2: Clinical Impression
    if text.lower().startswith("impression:") or "clinical impression:" in text.lower():
        clean = re.sub(r'(?i)^(impression|clinical impression):\s*', '', text)
        clean = re.sub(r'\s*\([^)]*\)', '', clean)
        sub_parts = [p.strip() for p in re.split(r'\bwith\b|\band\b|(?<!\d),(?!\d)', clean) if p.strip()]
        for sp in sub_parts:
            atomic_name = clean_atomic_name(sp, max_words=4)
            findings.append({
                "name": atomic_name,
                "value": "Clinical Impression",
                "unit": None,
                "evidence_type": "DIAGNOSIS",
                "evidence_state": "PRESENT",
                "confidence": normalize_confidence(pat_conf, pat_like)
            })
        if findings:
            return findings

    # Step 3: Missing / Not Tested Tests in prose
    if any(k in text.lower() for k in [
        "not documented", "not tested", "not recorded", "not evaluated",
        "no documented", "insufficient data", "not available"
    ]):
        clean_text = re.sub(r'\s*\([^)]*\)', '', text)
        clean = re.sub(r'(?i)^(no documented|there is no documented|not documented|no|history of)\s+', '', clean_text)
        clean = re.sub(r'(?i)\s+(are|is|were)\s+not\s+(documented|tested|recorded|evaluated).*$', '', clean)
        clean = re.sub(r'(?i)\s+(in the record|in record|in medical record).*$', '', clean)
        clean = re.sub(r'(?i)^only\s+', '', clean)

        parts = [p.strip() for p in re.split(r'(?<!\d),(?!\d)|\band\b|\bor\b', clean) if p.strip()]
        for p in parts:
            if not p or len(p) < 2 or p.lower() in ["the", "a", "and", "or", "in", "value is present", "present"]:
                continue
            if "is present" in p.lower() or "present" in p.lower():
                h_name = clean_atomic_name(p.replace("value is present", "").replace("is present", ""), max_words=3)
                findings.append({
                    "name": h_name,
                    "value": "Present",
                    "unit": None,
                    "evidence_type": "LAB_RESULT",
                    "evidence_state": "PRESENT",
                    "confidence": normalize_confidence(pat_conf, pat_like)
                })
                continue

            atomic_name = clean_atomic_name(p, max_words=4)
            p_lower = p.lower()
            if any(w in p_lower for w in ["indices", "count", "studies", "test", "hemoglobin", "lab", "panel", "serum", "trend", "rbc"]):
                etype = "LAB_RESULT"
            elif any(w in p_lower for w in ["symptom", "pain", "fever", "bleeding", "headache", "vital"]):
                etype = "SYMPTOM"
            elif any(w in p_lower for w in ["medication", "drug", "therapy"]):
                etype = "MEDICATION"
            else:
                etype = "CLINICAL_NOTE"

            findings.append({
                "name": atomic_name,
                "value": "Not Documented",
                "unit": None,
                "evidence_type": etype,
                "evidence_state": "NOT_YET_TESTED",
                "confidence": normalize_confidence(pat_conf, pat_like, is_not_tested=True)
            })
        if findings:
            return findings

    # Step 4: Qualitative Lab/Test (e.g. Dengue NS1 Antigen: POSITIVE)
    qual_match = re.search(
        r'([A-Za-z][A-Za-z0-9\s\-/]*?)\s*[:=]\s*(POSITIVE|NEGATIVE|REACTIVE|NON-REACTIVE|DETECTED|NOT DETECTED|NORMAL|LOW|HIGH)',
        text,
        re.IGNORECASE
    )
    if qual_match:
        raw_name = qual_match.group(1).strip()
        val = qual_match.group(2).strip().capitalize()
        atomic_name = clean_atomic_name(raw_name, max_words=4)
        state = "TESTED_NEGATIVE" if val.upper() in ["NEGATIVE", "NOT DETECTED", "NON-REACTIVE"] else "PRESENT"
        findings.append({
            "name": atomic_name,
            "value": val,
            "unit": None,
            "evidence_type": "LAB_RESULT",
            "evidence_state": state,
            "confidence": normalize_confidence(pat_conf, pat_like, is_direct_lab=True)
        })
        return findings

    # Step 5: Negative Symptoms / Findings
    if any(k in text.lower() for k in [
        "no chest pain", "no shortness of breath", "no parasites", "tested_negative",
        "negative for", "absent", "denies", "denied"
    ]):
        neg_parts = [p.strip() for p in re.split(r'\band\b|(?<!\d),(?!\d)', text) if p.strip()]
        for np in neg_parts:
            np_lower = np.lower()
            if "malaria" in np_lower:
                findings.append({
                    "name": "Malaria Smear",
                    "value": "Negative",
                    "unit": None,
                    "evidence_type": "LAB_RESULT",
                    "evidence_state": "TESTED_NEGATIVE",
                    "confidence": normalize_confidence(pat_conf, pat_like, is_direct_lab=True)
                })
            elif "chest pain" in np_lower:
                findings.append({
                    "name": "Chest Pain",
                    "value": "Absent",
                    "unit": None,
                    "evidence_type": "SYMPTOM",
                    "evidence_state": "TESTED_NEGATIVE",
                    "confidence": normalize_confidence(pat_conf, pat_like, is_negative=True)
                })
            elif "shortness of breath" in np_lower or "breath" in np_lower:
                findings.append({
                    "name": "Shortness Of Breath",
                    "value": "Absent",
                    "unit": None,
                    "evidence_type": "SYMPTOM",
                    "evidence_state": "TESTED_NEGATIVE",
                    "confidence": normalize_confidence(pat_conf, pat_like, is_negative=True)
                })
            else:
                np_clean = re.sub(r'(?i)^(no|denies|denied|negative for)\s+', '', np)
                np_clean = re.sub(r'(?i)\s+(reported|seen|documented|present).*$', '', np_clean)
                if np_clean:
                    atomic_name = clean_atomic_name(np_clean, max_words=4)
                    etype = "LAB_RESULT" if any(w in np_lower for w in ["smear", "antigen", "test", "parasite"]) else "SYMPTOM"
                    findings.append({
                        "name": atomic_name,
                        "value": "Absent",
                        "unit": None,
                        "evidence_type": etype,
                        "evidence_state": "TESTED_NEGATIVE",
                        "confidence": normalize_confidence(pat_conf, pat_like, is_negative=True)
                    })
        if findings:
            return findings

    # Step 6: Quantitative Lab Results / Vitals
    non_duration_text = re.sub(r'(?i)\s+for\s+\d+\s+days?', '', text)
    multi_items = [item.strip() for item in re.split(r'\band\b|(?<!\d),(?!\d)', non_duration_text) if re.search(r'\d', item)]
    if not multi_items:
        multi_items = [text]

    matched_quantitative = False
    for item in multi_items:
        lab_match = re.search(
            r'([A-Za-z][A-Za-z0-9\s\-/]*?)\s*(?:is|was|measured|of)?\s*[:=]?\s+([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]+)?(?:/[0-9]{1,3}(?:,[0-9]{3})*)?)\s*([a-zA-Z/%μuµLgdmgkgh\^]+(?:\s*\(.*?\))?)?',
            item
        )
        if lab_match:
            raw_name = lab_match.group(1).strip()
            val = lab_match.group(2).strip()
            unit = lab_match.group(3).strip() if lab_match.group(3) else None
            if unit:
                unit = re.sub(r'\s*\([^)]*\)', '', unit).strip()

            if unit and unit.lower() in ["days", "day", "weeks", "week", "months", "years"]:
                continue

            raw_name = re.sub(r'(?i)^(high|low|mild|severe)\s+', '', raw_name)
            raw_name = re.sub(r'(?i)\s+(with|for|setting|below|above).*$', '', raw_name)
            raw_name = re.sub(r'(?i)^only\s+', '', raw_name)

            atomic_name = clean_atomic_name(raw_name, max_words=4)
            name_lower = atomic_name.lower()

            if "fever" in name_lower or "temp" in name_lower:
                etype = "SYMPTOM"
            else:
                etype = "LAB_RESULT"

            findings.append({
                "name": atomic_name,
                "value": val,
                "unit": unit,
                "evidence_type": etype,
                "evidence_state": "PRESENT",
                "confidence": normalize_confidence(pat_conf, pat_like, is_direct_lab=True)
            })
            matched_quantitative = True

    if matched_quantitative:
        return findings

    # Step 7: Symptoms
    if any(s in text.lower() for s in ["fever", "headache", "pain", "fatigue", "aches", "cough", "nausea", "vomiting", "rash"]):
        s_clean = re.sub(r'(?i)^chief complaint:\s*', '', text)
        s_parts = re.split(r'(?i)\s+with\s+|(?<!\d),(?!\d)|\band\b', s_clean)
        for sp in s_parts:
            sp = sp.strip()
            if not sp or sp.lower() in ["the", "a", "in", "for", "approximately"]:
                continue
            temp_match = re.search(r'(?i)fever.*?([0-9]+\.?[0-9]*)\s*([cCfF])', sp)
            if temp_match:
                findings.append({
                    "name": "Fever",
                    "value": temp_match.group(1),
                    "unit": temp_match.group(2).upper(),
                    "evidence_type": "SYMPTOM",
                    "evidence_state": "PRESENT",
                    "confidence": normalize_confidence(pat_conf, pat_like, is_direct_lab=True)
                })
            else:
                dur_match = re.search(r'(?i)(\d+)\s+days?', sp)
                val_str = f"Present ({dur_match.group(0)})" if dur_match else "Present"
                sp_clean = re.sub(r'(?i)\s+(for\s+approximately\s+\d+\s+days?|for\s+\d+\s+days?).*$', '', sp)
                sp_clean = re.sub(r'(?i)\s+(in the setting of|setting).*$', '', sp_clean)
                atomic_name = clean_atomic_name(sp_clean, max_words=4)
                findings.append({
                    "name": atomic_name,
                    "value": val_str,
                    "unit": None,
                    "evidence_type": "SYMPTOM",
                    "evidence_state": "PRESENT",
                    "confidence": normalize_confidence(pat_conf, pat_like)
                })
        if findings:
            return findings

    # Step 8: Fallback
    atomic_name = clean_atomic_name(text, max_words=4)
    findings.append({
        "name": atomic_name,
        "value": "Documented",
        "unit": None,
        "evidence_type": "CLINICAL_NOTE",
        "evidence_state": "PRESENT",
        "confidence": normalize_confidence(pat_conf, pat_like)
    })
    return findings


def determine_relationship_type(finding, raw_pattern_name, atomic_pattern_name):
    """
    Determines whether a finding SUPPORTS, CONTRADICTS, or INDICATES a diagnosis/pattern node.
    - NOT_YET_TESTED finding -> INDICATES (identifies care gap / recommended test)
    - Distinguishes stability vs rule-out vs active condition (with or without qualifying clauses)
    - Evaluates consistency between finding state (PRESENT vs TESTED_NEGATIVE) and diagnosis intent.
    """
    state = finding.get("evidence_state", "PRESENT")
    if state == "NOT_YET_TESTED":
        return "INDICATES"

    p_lower = (raw_pattern_name + " " + atomic_pattern_name).lower()
    f_name_lower = finding.get("name", "").lower()
    f_val_lower = str(finding.get("value", "")).lower()

    # Rule out diagnosis vs stability vs active condition
    is_rule_out = any(w in p_lower for w in ["ruled out", "less likely", "unlikely", "unconfirmed", "negative for"])
    is_stability = any(w in p_lower for w in [
        "hemodynamically stable", "hemodynamic stability", "clinically stable",
        "respiratory stability", "vital signs normal", "unremarkable", "no acute compromise"
    ]) or (("stable" in p_lower or "stability" in p_lower) and not any(w in p_lower for w in ["febrile", "fever", "infection", "anemia", "dengue", "thrombocytopenia"]))

    is_active_illness = any(w in p_lower for w in [
        "febrile", "fever", "infection", "syndrome", "anemia", "thrombocytopenia", "dengue", "malaria", "disease", "illness"
    ])

    is_negative_finding = (state == "TESTED_NEGATIVE") or any(w in f_val_lower for w in ["absent", "denied", "negative", "clear", "normal"])
    is_symptom_or_sign = any(w in f_name_lower for w in [
        "fever", "fatigue", "pain", "headache", "aches", "cough", "nausea", "vomiting", "rash", "weakness", "malaise"
    ]) and not is_negative_finding

    # 1. Pure stability patterns (e.g. Currently Hemodynamically Stable)
    if is_stability and not is_active_illness:
        if is_negative_finding or "normal" in f_val_lower:
            return "SUPPORTS"
        elif is_symptom_or_sign:
            return "CONTRADICTS"
        else:
            return "SUPPORTS"

    # 2. Rule-out patterns (e.g. Malaria Less Likely)
    if is_rule_out:
        if is_negative_finding:
            return "SUPPORTS"
        elif is_symptom_or_sign:
            return "SUPPORTS" if "febrile" in p_lower else "CONTRADICTS"
        else:
            return "SUPPORTS"

    # 3. Active illness / clinical pattern (e.g. Acute Febrile Illness Without Dengue, Anemia, Acute Dengue)
    if is_active_illness:
        if is_symptom_or_sign:
            # Symptoms (Fever, Fatigue, Headache) SUPPORT an active illness/syndrome
            return "SUPPORTS"
        elif is_negative_finding:
            # If pattern states 'without X' and the negative test is for X (e.g. without dengue / malaria), it SUPPORTS
            if any(w in p_lower for w in ["without", "negative"]) and any(t in p_lower for t in f_name_lower.split() if len(t) > 3):
                return "SUPPORTS"
            # Direct refutation of core disease
            p_terms = [t for t in p_lower.split() if len(t) > 3]
            f_terms = [t for t in f_name_lower.split() if len(t) > 3]
            if any(t in f_terms for t in p_terms) and any(w in f_name_lower for w in ["smear", "antigen", "test", "culture", "pcr"]):
                return "CONTRADICTS"
            return "SUPPORTS"
        else:
            return "SUPPORTS"

    # General fallback
    if is_negative_finding:
        return "SUPPORTS" if (is_stability or is_rule_out) else "CONTRADICTS"
    return "SUPPORTS"


def sync_patient_evidence_to_backend(patient_id, record, n8n_result=None, source_doc_id=None, source_doc_name=None):
    """
    Syncs structured clinical findings, symptoms, laboratory test results, medications,
    documents, timeline events, and n8n AI analysis into the Clinical Evidence Graph.
    Atomizes all evidence into concise nodes with discrete values, units, states, and
    calibrated confidence levels.
    """
    if not patient_id or not record:
        return

    nodes = []
    edges = []
    seen_nodes = set()

    def add_node(node_dict):
        key = (node_dict["evidence_type"], node_dict["name"], str(node_dict.get("value")), node_dict.get("evidence_state"))
        if key not in seen_nodes:
            seen_nodes.add(key)
            nodes.append(node_dict)
            return node_dict["id"]
        for n in nodes:
            if (n["evidence_type"], n["name"], str(n.get("value")), n.get("evidence_state")) == key:
                return n["id"]
        return node_dict["id"]

    # 1. Symptoms
    for sym in record.get("symptoms", []):
        if isinstance(sym, dict):
            sname = clean_atomic_name(sym.get("name") or sym.get("symptom") or "Symptom", max_words=4)
            sval = sym.get("severity") or sym.get("status") or "Present"
            sdate = sym.get("onsetDate") or sym.get("date")
        else:
            sname = clean_atomic_name(str(sym), max_words=4)
            sval = "Present"
            sdate = None

        add_node({
            "id": f"sym_{sname}_{sval}",
            "evidence_type": "SYMPTOM",
            "name": sname,
            "value": sval,
            "unit": None,
            "date": sdate,
            "source_type": "MANUAL_ENTRY",
            "confidence": "High",
            "verification_status": "Confirmed",
            "evidence_state": "PRESENT"
        })

    # 2. Labs
    for lab in record.get("labs", []):
        if isinstance(lab, dict):
            lname = clean_atomic_name(lab.get("name") or lab.get("test") or "Lab Test", max_words=4)
            lval = str(lab.get("value") or lab.get("result") or "")
            lunit = lab.get("unit")
            ldate = lab.get("date")
        else:
            lname = clean_atomic_name(str(lab), max_words=4)
            lval = None
            lunit = None
            ldate = None

        add_node({
            "id": f"lab_{lname}_{lval}",
            "evidence_type": "LAB_RESULT",
            "name": lname,
            "value": lval,
            "unit": lunit,
            "date": ldate,
            "source_document_id": source_doc_id,
            "source_document_name": source_doc_name,
            "source_type": "DOCUMENT_EXTRACT" if source_doc_name else "MANUAL_ENTRY",
            "confidence": "High",
            "verification_status": "Confirmed",
            "evidence_state": "PRESENT"
        })

    # 3. Medications
    for med in record.get("medications", []):
        if isinstance(med, dict):
            mname = clean_atomic_name(med.get("name") or med.get("medication") or "Medication", max_words=4)
            mval = med.get("dosage") or med.get("frequency")
            mdate = med.get("startDate") or med.get("date")
        else:
            mname = clean_atomic_name(str(med), max_words=4)
            mval = None
            mdate = None

        add_node({
            "id": f"med_{mname}_{mval}",
            "evidence_type": "MEDICATION",
            "name": mname,
            "value": mval,
            "unit": None,
            "date": mdate,
            "source_type": "MANUAL_ENTRY",
            "confidence": "High",
            "verification_status": "Confirmed",
            "evidence_state": "PRESENT"
        })

    # 4. Documents
    for doc in record.get("documents", []):
        if isinstance(doc, dict):
            dname = clean_atomic_name(doc.get("name") or "Medical Document", max_words=4)
            did = doc.get("id")
            ddate = doc.get("uploadedAt")

            add_node({
                "id": f"doc_{did or dname}",
                "evidence_type": "DOCUMENT",
                "name": dname,
                "value": doc.get("type", "PDF"),
                "unit": None,
                "date": ddate,
                "source_document_id": did,
                "source_document_name": dname,
                "source_type": "DOCUMENT_EXTRACT",
                "confidence": "High",
                "verification_status": "Confirmed",
                "evidence_state": "PRESENT"
            })

    # 5. Timeline Events
    for evt in record.get("timeline", []):
        if isinstance(evt, dict):
            raw_title = evt.get("title") or ""
            raw_desc = evt.get("description") or ""
            edate = evt.get("date")
            raw_combined = raw_title or raw_desc or "Timeline Event"

            if "Evidence:" in raw_combined:
                parts = raw_combined.split("Evidence:", 1)
                event_name_raw = parts[0].strip()
                embedded_ev = parts[1].strip()
            elif "evidence:" in raw_combined:
                parts = raw_combined.split("evidence:", 1)
                event_name_raw = parts[0].strip()
                embedded_ev = parts[1].strip()
            else:
                event_name_raw = raw_combined
                embedded_ev = evt.get("evidence")

            if "uploaded medical document:" in event_name_raw.lower():
                doc_filename = event_name_raw.lower().split("uploaded medical document:")[-1].strip()
                ename = "Document Uploaded"
                eval_val = doc_filename or "Document Upload"
            else:
                ename = clean_atomic_name(event_name_raw, max_words=4)
                eval_val = str(evt.get("type") or "Timeline Event")

            evt_node_id = f"evt_{ename}_{edate or ''}"
            actual_evt_id = add_node({
                "id": evt_node_id,
                "evidence_type": "TIMELINE_EVENT",
                "name": ename,
                "value": eval_val,
                "unit": None,
                "date": edate,
                "source_type": "MANUAL_ENTRY" if evt.get("source") != "ai" else "N8N_AI_ANALYSIS",
                "confidence": "High",
                "verification_status": "Confirmed",
                "evidence_state": "PRESENT"
            })

            # If timeline event contains embedded evidence, parse it into atomic finding nodes
            if embedded_ev and isinstance(embedded_ev, str) and len(embedded_ev.strip()) > 2:
                embedded_findings = parse_atomic_findings(embedded_ev, source_doc_id=source_doc_id, source_doc_name=source_doc_name)
                for f in embedded_findings:
                    ev_node_id = f"ev_{f['name']}_{f.get('value')}_{f.get('evidence_state')}"
                    actual_ev_id = add_node({
                        "id": ev_node_id,
                        "evidence_type": f["evidence_type"],
                        "name": f["name"],
                        "value": f["value"],
                        "unit": f.get("unit"),
                        "date": edate,
                        "source_document_id": source_doc_id,
                        "source_document_name": source_doc_name,
                        "source_type": "DOCUMENT_EXTRACT" if source_doc_name else "N8N_AI_ANALYSIS",
                        "confidence": f["confidence"],
                        "verification_status": "Confirmed",
                        "evidence_state": f["evidence_state"]
                    })
                    edges.append({
                        "source_node_id": actual_ev_id,
                        "target_node_id": actual_evt_id,
                        "relationship_type": "DERIVED_FROM" if f["evidence_state"] == "PRESENT" else "ASSOCIATED_WITH",
                        "confidence": f["confidence"]
                    })

    # 6. Structured n8n AI Analysis
    n8n_dict_list = []
    if isinstance(n8n_result, dict):
        n8n_dict_list.append((n8n_result, source_doc_id, source_doc_name))
    else:
        for doc in record.get("documents", []):
            if isinstance(doc, dict) and isinstance(doc.get("analysis_data"), dict):
                n8n_dict_list.append((doc["analysis_data"], doc.get("id"), doc.get("name")))

    for n8n_item, s_id, s_name in n8n_dict_list:
        n8n_dict = n8n_item
        if isinstance(n8n_item.get("text"), str) and n8n_item.get("text").strip().startswith("{"):
            try:
                parsed_text = json.loads(n8n_item["text"])
                if isinstance(parsed_text, dict):
                    n8n_dict = parsed_text
            except Exception:
                pass

        patterns = n8n_dict.get("patterns", []) or n8n_dict.get("clinical_patterns", [])
        if isinstance(patterns, list):
            for pat in patterns:
                if isinstance(pat, dict):
                    raw_pname = pat.get("name") or "Clinical Pattern"
                    atomic_pname = clean_atomic_name(raw_pname, max_words=4)
                    pat_conf = normalize_confidence(pat.get("confidence"), pat.get("likelihood"))
                    pnode_id = f"diag_{atomic_pname}"

                    actual_pnode_id = add_node({
                        "id": pnode_id,
                        "evidence_type": "DIAGNOSIS",
                        "name": atomic_pname,
                        "value": str(pat.get("description") or pat.get("likelihood") or "Pattern Detected"),
                        "unit": None,
                        "source_document_id": s_id,
                        "source_document_name": s_name,
                        "source_type": "N8N_AI_ANALYSIS",
                        "confidence": pat_conf,
                        "verification_status": "Pending",
                        "evidence_state": "PRESENT"
                    })

                    ev_list = pat.get("evidence", [])
                    if isinstance(ev_list, list):
                        for ev in ev_list:
                            findings = parse_atomic_findings(ev, pattern=pat, source_doc_id=s_id, source_doc_name=s_name)
                            for f in findings:
                                ev_node_id = f"ev_{f['name']}_{f.get('value')}_{f.get('evidence_state')}"
                                actual_ev_id = add_node({
                                    "id": ev_node_id,
                                    "evidence_type": f["evidence_type"],
                                    "name": f["name"],
                                    "value": f["value"],
                                    "unit": f.get("unit"),
                                    "source_document_id": s_id,
                                    "source_document_name": s_name,
                                    "source_type": "N8N_AI_ANALYSIS",
                                    "confidence": f["confidence"],
                                    "verification_status": "Confirmed",
                                    "evidence_state": f["evidence_state"]
                                })

                                rel_type = determine_relationship_type(f, raw_pname, atomic_pname)

                                edges.append({
                                    "source_node_id": actual_ev_id,
                                    "target_node_id": actual_pnode_id,
                                    "relationship_type": rel_type,
                                    "confidence": f["confidence"]
                                })

        # Next best test
        next_test = n8n_dict.get("next_best_test")
        if next_test:
            tname = next_test if isinstance(next_test, str) else next_test.get("name", "Recommended Test") if isinstance(next_test, dict) else "Recommended Test"
            atomic_tname = clean_atomic_name(tname, max_words=4)
            add_node({
                "id": f"test_{atomic_tname}",
                "evidence_type": "LAB_RESULT",
                "name": atomic_tname,
                "value": "Recommended Test",
                "unit": None,
                "source_document_id": s_id,
                "source_document_name": s_name,
                "source_type": "N8N_AI_ANALYSIS",
                "confidence": "Medium",
                "verification_status": "Pending",
                "evidence_state": "NOT_YET_TESTED"
            })

    payload = {
        "nodes": nodes,
        "edges": edges
    }

    try:
        ingest_patient_evidence(patient_id, payload)
    except Exception:
        pass



# ==============================================================
# CSS / DESIGN
# ==============================================================

def inject_css():
    """Legacy alias: forwards directly to the unified green clinical design system."""
    inject_clinical_design_system()


def render_logo(subtitle=None):
    st.markdown(
        f'''
        <div class="mp-logo" style="display: flex; align-items: center; gap: 10px;">
            {get_icon("medpath_brand_mark", size=30)}
            <span style="font-family: 'Outfit', 'Noto Sans Tamil', sans-serif; font-weight: 800; color: #14532D; font-size: 1.5rem; letter-spacing: -0.02em;">MedPath</span>
        </div>
        ''',
        unsafe_allow_html=True,
    )

    if subtitle:
        st.markdown(
            f'<div class="mp-tagline" style="color: #64748B; font-size: 0.86rem; margin-top: 2px;">{subtitle}</div>',
            unsafe_allow_html=True,
        )


def empty_state(text):
    st.markdown(
        f'<div class="mp-empty">{text}</div>',
        unsafe_allow_html=True,
    )


# ==============================================================
# SESSION STATE
# ==============================================================

def init_session_state():

    defaults = {
        "auth": False,
        "user_id": None,
        "user": None,
        "role": None,
        "page": "dashboard",
        "portal_view": "landing",
        "selected_patient_id": None,
        "analyzed": {},
        "chatbot_history": {},
        "symptom_name":"",
        "medication_name":"",
        "medication_dosage":"",
        "medication_frequency":"",
        "appointment_reason":"",
        "timeline_description":"",
        "medpath_language": "en"
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value


# ==============================================================
# QR DECODER HELPER
# ==============================================================

def decode_qr_image(image_bytes_or_file):
    """Decodes QR code from uploaded image or camera stream using OpenCV or pyzbar."""
    if not image_bytes_or_file:
        return None
    try:
        import numpy as np
        import cv2
        from PIL import Image
        import io

        if isinstance(image_bytes_or_file, bytes):
            img = Image.open(io.BytesIO(image_bytes_or_file)).convert("RGB")
        else:
            img = Image.open(image_bytes_or_file).convert("RGB")

        cv_img = np.array(img)
        detector = cv2.QRCodeDetector()
        data, bbox, _ = detector.detectAndDecode(cv_img)
        if data and str(data).strip():
            return str(data).strip()

        try:
            from pyzbar.pyzbar import decode
            decoded_objs = decode(img)
            if decoded_objs:
                return decoded_objs[0].data.decode("utf-8").strip()
        except Exception:
            pass
    except Exception:
        pass
    return None


# ==============================================================
# CURRENT USER
# ==============================================================

def current_user():

    user_id = st.session_state.get("user_id")

    if not user_id:
        return None

    try:

        response = get_current_user(user_id)

        if response.status_code == 200:

            user = response.json()
        

            if not isinstance(user, dict):
                return None

            # Keep session user synchronized.
            st.session_state.user = user

            # Safely update role.
            role = user.get("role")

            if role:
                st.session_state.role = str(role).capitalize()

            return user

        return None

    except Exception as error:

        st.error(
            f"Unable to connect to the MedPath backend: {error}"
        )

        return None


# ==============================================================
# LOGOUT
# ==============================================================

def logout():

    st.session_state.auth = False
    st.session_state.user_id = None
    st.session_state.user = None
    st.session_state.role = None
    st.session_state.page = "dashboard"
    st.session_state.portal_view = "landing"
    st.session_state.selected_patient_id = None

    # Clear AI chat session and per-user chat context on logout (§10 & §11)
    st.session_state["chatbot_history"] = {}
    st.session_state["doctor_patient_chat_history"] = {}

    keys_to_clear = [
        k for k in list(st.session_state.keys())
        if any(k.startswith(prefix) for prefix in (
            "chat_", "draft_", "retry_", "input_field_", "patient_chat_",
            "pat_quick_chip_", "voice_", "transcription_", "voice_scope_",
            "allo_ws_voice", "ayush_ws_voice"
        ))
    ]
    for k in keys_to_clear:
        st.session_state.pop(k, None)


# ==============================================================
# LANDING PAGE (PAGE 1 — §2)
# ==============================================================

def landing_page():
    """
    Extremely minimal, centered landing layout:
    1. MedPath icon/logo (centered, prominent)
    2. "MedPath" wordmark below it, large and prominent
    3. Short tagline: "Connecting every step of the healthcare journey."
    4. One primary button: Get Started
    No stat cards, feature lists, descriptions, or login shortcuts.
    """
    st.markdown("<div style='height: 40px;'></div>", unsafe_allow_html=True)
    c_pad1, c_center, c_pad2 = st.columns([1, 1.4, 1])

    with c_center:
        md_html(f"""
            <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 20px; padding: 48px 36px; text-align: center; box-shadow: 0 4px 16px rgba(32, 87, 91, 0.08);">
                <div style="display: flex; justify-content: center; margin-bottom: 18px;">
                    {get_icon('medpath_brand_mark', size=64)}
                </div>
                <h1 style="font-family: 'Outfit', 'Noto Sans Tamil', sans-serif; font-size: 2.5rem; font-weight: 800; color: #14532D; margin: 0 0 8px 0; letter-spacing: -0.03em;">
                    MedPath
                </h1>
                <p style="font-size: 1.05rem; color: #5A7375; font-weight: 500; margin: 0 0 32px 0; line-height: 1.5;">
                    Connecting every step of the healthcare journey.
                </p>
            </div>
            """)

        st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)
        if st.button("Get Started", type="primary", use_container_width=True, key="landing_get_started_btn"):
            st.session_state.portal_view = "access"
            st.rerun()


# ==============================================================
# ACCESS PORTAL (PAGE 2 — §3)
# ==============================================================

def access_portal_page():
    """
    Shows exactly two access methods:
    1. Scan QR (Real camera scanning interface with permissions & decoding)
    2. Manual Access (Sign In / Register with stripped-down left panel, no quick-fill buttons)
    """
    c_top1, c_top2 = st.columns([1, 5])
    with c_top1:
        if st.button("← Back", key="back_to_landing_btn"):
            st.session_state.portal_view = "landing"
            st.rerun()

    access_method = st.radio(
        "Select Access Method",
        ["Manual Access", "Scan QR"],
        horizontal=True,
        label_visibility="collapsed",
        key="access_method_radio"
    )

    if access_method == "Scan QR":
        # QR Camera Access (§3.1)
        rec_patient = st.session_state.get("qr_recognized_patient")
        if rec_patient:
            p_name = rec_patient.get("name", "Patient")
            p_id = rec_patient.get("id", "N/A")
            p_dob = rec_patient.get("date_of_birth", "N/A")
            p_gender = rec_patient.get("gender", "N/A")
            p_phone = rec_patient.get("phone", "N/A")

            md_html(f"""
                <div style="background: #FFFFFF; border: 2px solid #14532D; border-radius: 16px; padding: 28px; max-width: 650px; margin: 20px auto 16px auto; box-shadow: 0 4px 12px rgba(32, 87, 91, 0.08);">
                    <div style="display: flex; align-items: center; gap: 16px; margin-bottom: 20px;">
                        <div style="width: 56px; height: 56px; border-radius: 50%; background: #DADFDC; color: #14532D; display: flex; align-items: center; justify-content: center; font-size: 1.5rem; font-weight: 800;">
                            {p_name[0].upper() if p_name else 'P'}
                        </div>
                        <div>
                            <div style="font-size: 0.75rem; font-weight: 800; color: #14532D; text-transform: uppercase; letter-spacing: 0.05em;">Verified Patient Recognition</div>
                            <h2 style="font-family: 'Outfit', 'Noto Sans Tamil', sans-serif; font-size: 1.5rem; font-weight: 800; color: #000000; margin: 2px 0;">{p_name}</h2>
                            <div style="font-size: 0.88rem; color: #14532D; font-weight: 600;">ID: <code>{p_id}</code> &bull; Gender: {p_gender} &bull; DOB: {p_dob} &bull; Mobile: {p_phone}</div>
                        </div>
                    </div>
                    <div style="font-size: 0.92rem; color: #000000; margin-bottom: 12px; font-weight: 600;">
                        Choose your next step for this clinical record:
                    </div>
                </div>
                """)

            c_act1, c_act2 = st.columns(2)
            with c_act1:
                if st.button("Case Intake", type="primary", use_container_width=True, key="qr_action_case_intake"):
                    st.session_state.auth = True
                    st.session_state.user_id = rec_patient.get("linked_user_id") or 9999
                    st.session_state.user = {
                        "user_id": rec_patient.get("linked_user_id") or 9999,
                        "patient_id": p_id,
                        "role": "patient",
                        "full_name": p_name,
                        "date_of_birth": p_dob,
                        "gender": p_gender,
                        "mobile": p_phone
                    }
                    st.session_state.role = "Patient"
                    st.session_state.selected_patient_id = p_id
                    st.session_state.page = "Start Case"
                    st.session_state.pop("qr_recognized_patient", None)
                    st.rerun()

            with c_act2:
                if st.button("Dashboard", type="secondary", use_container_width=True, key="qr_action_dashboard"):
                    st.session_state.auth = True
                    st.session_state.user_id = rec_patient.get("linked_user_id") or 9999
                    st.session_state.user = {
                        "user_id": rec_patient.get("linked_user_id") or 9999,
                        "patient_id": p_id,
                        "role": "patient",
                        "full_name": p_name,
                        "date_of_birth": p_dob,
                        "gender": p_gender,
                        "mobile": p_phone
                    }
                    st.session_state.role = "Patient"
                    st.session_state.selected_patient_id = p_id
                    st.session_state.page = "Dashboard"
                    st.session_state.pop("qr_recognized_patient", None)
                    st.rerun()

            c_reset1, c_reset2, c_reset3 = st.columns([1, 2, 1])
            with c_reset2:
                if st.button("Scan Another QR Code", key="qr_scan_another_btn", use_container_width=True):
                    st.session_state.pop("qr_recognized_patient", None)
                    st.rerun()

        else:
            md_html(f"""
                <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 16px; padding: 24px; text-align: center; max-width: 600px; margin: 0 auto 16px auto;">
                    <div style="display: flex; justify-content: center; margin-bottom: 8px;">
                        {get_icon('qr_code', size=36, color='#14532D')}
                    </div>
                    <h3 style="color: #14532D; font-weight: 800; margin: 0 0 4px 0;">QR Access Portal</h3>
                    <p style="color: #000000; font-size: 0.88rem; margin: 0;">Point your device camera at your MedPath clinical QR card or patient QR badge.</p>
                </div>
                """)

            c_cam_pad1, c_cam_center, c_cam_pad2 = st.columns([1, 2, 1])
            with c_cam_center:
                cam_frame = st.camera_input("Point camera at MedPath QR code", key="qr_live_camera")
                if cam_frame:
                    with st.spinner("Decoding clinical QR code..."):
                        qr_result = decode_qr_image(cam_frame)
                        if qr_result:
                            patients = load_db(PATIENTS_FILE)
                            target_pid = qr_result.strip()
                            found_patient = None
                            if target_pid in patients:
                                found_patient = patients[target_pid]
                            else:
                                for pid, p in patients.items():
                                    if target_pid.lower() in pid.lower() or target_pid.lower() in p.get("name", "").lower():
                                        found_patient = p
                                        break

                            if found_patient:
                                st.session_state["qr_recognized_patient"] = found_patient
                                st.rerun()
                            else:
                                st.warning(f"QR Code decoded ('{target_pid}'), but no matching patient record was found in the database.")
                        else:
                            st.warning("No QR code detected in the frame. Please hold steady and ensure sufficient lighting.")

    else:
        # Manual Access (§3.2, §4)
        col_brand, col_auth = st.columns([1, 1.3], gap="large")

        with col_brand:
            md_html(f"""
                <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 16px; padding: 32px 28px; box-shadow: 0 4px 6px -1px rgba(32, 87, 91, 0.05); margin-top: 10px;">
                    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                        {get_icon('medpath_brand_mark', size=42)}
                        <div>
                            <h1 style="font-family: 'Outfit', 'Noto Sans Tamil', sans-serif; font-size: 1.85rem; font-weight: 800; color: #14532D; margin: 0; letter-spacing: -0.03em;">MedPath</h1>
                            <div style="font-size: 0.8rem; font-weight: 700; color: #14532D; text-transform: uppercase; letter-spacing: 0.06em;">Clinical Care Platform</div>
                        </div>
                    </div>
                    <div style="font-size: 0.95rem; color: #5A7375; font-weight: 500; line-height: 1.5; margin-top: 8px;">
                        Connecting every step of the healthcare journey.
                    </div>
                </div>
                """)

        with col_auth:
            md_html(f"""
                <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 16px; padding: 20px 24px; margin-top: 10px; margin-bottom: 14px;">
                    <h3 style="font-family: 'Outfit', 'Noto Sans Tamil', sans-serif; font-size: 1.3rem; font-weight: 800; color: #14532D; margin: 0 0 2px 0;">
                        Access Portal
                    </h3>
                    <div style="font-size: 0.84rem; color: #5A7375;">
                        Sign in to your clinical workspace or create a verified account
                    </div>
                </div>
                """)

            auth_tabs = st.tabs(["Sign In", "Register"])

            with auth_tabs[0]:
                st.markdown("##### Clinical Role")
                role = st.radio(
                    "Role",
                    ROLES,
                    horizontal=True,
                    label_visibility="collapsed",
                    key="login_role"
                )

                email = st.text_input(
                    "Registered Email",
                    key="login_email",
                    placeholder="name@medpath.ai"
                )
                password = st.text_input(
                    "Password",
                    type="password",
                    key="login_password",
                    placeholder="Enter password"
                )

                if st.button("Sign In to MedPath", type="primary", use_container_width=True, key="login_submit_btn"):
                    email = email.strip()
                    if not email or not password:
                        st.warning("Please enter both email and password.")
                        return

                    login_data = {
                        "email": email,
                        "password": password,
                        "role": role.lower()
                    }

                    try:
                        response = login_user(login_data)
                    except Exception as error:
                        render_friendly_error("Connection Error", "Unable to connect to the MedPath backend service.", str(error))
                        return

                    if response.status_code == 200:
                        try:
                            user = response.json()
                        except Exception:
                            render_friendly_error("Authentication Failure", "The clinical server returned an unexpected response.")
                            return

                        if not isinstance(user, dict) or not user.get("user_id"):
                            render_friendly_error("Authentication Failure", "User account session could not be verified.")
                            return

                        user_id = user.get("user_id")
                        returned_role = user.get("role", role.lower())

                        st.session_state.auth = True
                        st.session_state.user_id = user_id
                        st.session_state.user = user
                        st.session_state.role = user["role"].strip().capitalize()
                        if str(returned_role).lower() == "patient":
                            st.session_state.page = "Post Auth Choice"
                        else:
                            st.session_state.page = "Dashboard"

                        if str(returned_role).lower() == "patient":
                            ensure_patient_record(user)

                        st.success("Authentication successful. Redirecting to workspace...")
                        st.rerun()
                    else:
                        render_friendly_error("Invalid Credentials", "The email or password does not match any registered clinical account.")

            with auth_tabs[1]:
                register_form()


def login_page():
    """Main routing entry point when user is not authenticated."""
    view = st.session_state.get("portal_view", "landing")
    if view == "landing":
        landing_page()
    else:
        access_portal_page()


def register_form():

    st.markdown("##### Create an account as")

    role = st.radio(
        "Register role",
        ROLES,
        horizontal=True,
        label_visibility="collapsed",
        key="reg_role",
    )

    with st.form(
        "register_form",
        clear_on_submit=False,
    ):

        full_name = st.text_input(
            "Full Name",
            placeholder="Enter your full name",
        )

        email = st.text_input(
            "Email",
            placeholder="Enter your email",
        )

        mobile = st.text_input(
            "Mobile Number",
            placeholder="Enter your mobile number",
        )

        dob = st.date_input(
            "Date of Birth",
            min_value=date(1900, 1, 1),
            max_value=date.today(),
        )

        extra = {}

        # ----------------------------------------------------------
        # PATIENT
        # ----------------------------------------------------------

        if role == "Patient":

            extra["gender"] = st.selectbox(
                "Gender",
                [
                    "Female",
                    "Male",
                    "Other",
                    "Prefer not to say",
                ],
            )

            lang_opts = ["English (en)", "தமிழ் (ta)", "हिंदी (hi)"]
            chosen_l = st.selectbox("Preferred Language / மொழி / भाषा", lang_opts, index=0)
            extra["preferred_language"] = "ta" if "தமிழ்" in chosen_l else ("hi" if "हिंदी" in chosen_l else "en")

            extra["profilePhoto"] = st.file_uploader(
                "Profile Photo (optional)",
                type=[
                    "png",
                    "jpg",
                    "jpeg",
                ],
            )

        # ----------------------------------------------------------
        # DOCTOR
        # ----------------------------------------------------------

        elif role == "Doctor":

            extra["specialization"] = st.text_input(
                "Medical Specialization"
            )

            extra["licenseNumber"] = st.text_input(
                "Medical Registration / License Number"
            )

            extra["hospital"] = st.text_input(
                "Hospital / Clinic"
            )

        # ----------------------------------------------------------
        # CHW
        # ----------------------------------------------------------

        elif role == "CHW":

            extra["employeeId"] = st.text_input(
                "CHW / Employee ID"
            )

            extra["organization"] = st.text_input(
                "Organization / Health Center"
            )

            extra["region"] = st.text_input(
                "Area / Region"
            )

        password = st.text_input(
            "Password",
            type="password",
        )

        confirm = st.text_input(
            "Confirm Password",
            type="password",
        )

        submitted = st.form_submit_button(
            f"Create {role} Account",
            use_container_width=True,
            type="primary",
        )

    if not submitted:
        return

    # ==========================================================
    # VALIDATION
    # ==========================================================

    full_name = full_name.strip()
    email = email.strip()
    mobile = mobile.strip()

    if not full_name:

        st.warning("Please enter your full name.")
        return

    if not email:

        st.warning("Please enter your email.")
        return

    if not mobile:

        st.warning("Please enter your mobile number.")
        return

    if not password:

        st.warning("Please enter a password.")
        return

    if password != confirm:

        st.error("Passwords do not match.")
        return

    # ==========================================================
    # API DATA
    # ==========================================================

    user_data = {
        "role": role.lower(),
        "full_name": full_name,
        "email": email,
        "mobile": mobile,
        "date_of_birth": str(dob),
        "password": password,
        "gender": extra.get("gender"),
        "specialization": extra.get("specialization"),
        "license_number": extra.get("licenseNumber"),
        "hospital": extra.get("hospital"),
        "employee_id": extra.get("employeeId"),
        "organization": extra.get("organization"),
        "region": extra.get("region"),
    }

    # ==========================================================
    # REGISTER THROUGH FASTAPI
    # ==========================================================

    try:

        response = register_user(user_data)

    except Exception as error:

        st.error(
            f"Unable to connect to the MedPath backend: {error}"
        )

        return

    # FastAPI may return 200 or 201.
    if response.status_code in (200, 201):

        try:

            user = response.json()

        except Exception:

            st.error(
                "Registration succeeded, but the server returned invalid user data."
            )

            return

        if not isinstance(user, dict):

            st.error(
                "Registration succeeded, but the server returned invalid user information."
            )

            return

        user_id = user.get("user_id")
        returned_role = user.get("role")

        if not user_id:
            st.error(
                "Registration succeeded, but user account identifier could not be verified. Please log in manually."
            )
            return

        if not returned_role:
            st.error(
                "Registration succeeded, but role authorization could not be confirmed. Please log in manually."
            )
            return

        # ======================================================
        # STORE SESSION
        # ======================================================

        st.session_state.auth = True
        st.session_state.user_id = user_id
        st.session_state.user = user
        st.session_state.role = user["role"].strip().lower()

        if st.session_state.role == "patient":
            st.session_state.role = "Patient"
        elif st.session_state.role == "doctor":
            st.session_state.role = "Doctor"
        elif st.session_state.role == "chw":
            st.session_state.role = "CHW"

        if str(returned_role).lower() == "patient":
            st.session_state.page = "Post Auth Choice"
        else:
            st.session_state.page = "Dashboard"

        # ======================================================
        # PATIENT RECORD
        # ======================================================

        if str(returned_role).lower() == "patient":

            patient_id = user.get("patient_id")

            if patient_id:
                p_rec = ensure_patient_record(user)
                if p_rec and extra.get("preferred_language"):
                    p_rec["preferred_language"] = extra.get("preferred_language")
                    set_current_language(extra.get("preferred_language"), user)
                if p_rec and extra.get("profilePhoto"):
                    try:
                        os.makedirs(UPLOADS_DIR, exist_ok=True)
                        p_photo_file = os.path.join(UPLOADS_DIR, f"profile_{patient_id}.png")
                        with open(p_photo_file, "wb") as pf:
                            pf.write(extra["profilePhoto"].getvalue())
                        p_rec["profile_image"] = p_photo_file
                    except Exception:
                        pass
                patients = load_db(PATIENTS_FILE)
                if p_rec:
                    save_patient_record(patient_id, p_rec, patients)

            else:

                st.warning(
                    "Account created successfully, but the backend "
                    "did not return a patient_id. Please check backend/main.py."
                )

        st.success(
            f"{role} account created successfully!"
        )

        st.rerun()

    else:

        try:

            data = response.json()

            detail = data.get(
                "detail",
                "Registration failed.",
            )

        except Exception:

            detail = (
                f"Registration failed "
                f"(HTTP {response.status_code})."
            )

        st.error(detail)


# ==============================================================
# PATIENT HEADER
# ==============================================================

def patient_header(user):

    st.markdown(
        f'<div class="mp-logo" style="display: flex; align-items: center; gap: 8px;">{get_icon("medpath_brand_mark", size=28)} <span style="font-family: Outfit, sans-serif; font-weight: 800; font-size: 1.3rem; color: #14532D;">MedPath</span></div>',
        unsafe_allow_html=True,
    )

    full_name = user.get(
        "full_name",
        "Patient",
    )

    st.markdown(
        f"### Welcome, {full_name}"
    )


# ==============================================================
# PATIENT DASHBOARD
# ==============================================================


def render_post_auth_choice(user):
    lang = get_current_language(user)
    full_name = user.get("full_name", "Patient")

    md_html(f"""<div style="text-align:center; max-width:560px; margin:40px auto 24px auto;">
<h2 style="color:#14532D; font-weight:800;">{t('welcome_patient', lang, 'Welcome, {name}').format(name=full_name)}</h2>
<div style="color:#111111; font-size:0.95rem;">{t('post_auth_choice_subtitle', lang, 'Choose one option to continue.')}</div>
</div>""",
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns(2)
    with c1:
        if st.button(t("post_auth_case_registration", lang, "Case Registration"), type="primary", use_container_width=True, key="post_auth_case_registration_btn"):
            st.session_state.page = "Start Case"
            st.rerun()
    with c2:
        if st.button(t("post_auth_dashboard", lang, "Go to My Dashboard"), type="secondary", use_container_width=True, key="post_auth_dashboard_btn"):
            st.session_state.page = "Dashboard"
            st.rerun()


def record_voice_report_page(user):
    """
    Clinical Assistant & Voice Intake Page:
    - Multilingual voice dictation with real-time transcript
    - Confirm (✓), Edit (✏️), Record Again (🔄)
    - Scoped routing into Allopathy or AYUSH case record
    - Real-time Listen (🔊) playback via ElevenLabs TTS
    """
    patient_header(user)
    patient_id = user.get("patient_id")
    if not patient_id:
        st.error("Patient ID is missing.")
        return

    patient, patients = get_patient_record(patient_id)
    if patient is None:
        patient = ensure_patient_record(user)
        patients[patient_id] = patient

    lang = get_current_language(user)

    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.5rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('mic', size=26, color='#14532D')}
                    <span>Clinical Assistant & Voice Intake</span>
                </h2>
                <div style="color: #000000; font-size: 0.88rem; margin-top: 2px;">Dictate symptoms and clinical concerns with automated transcription and verification</div>
            </div>
            <div>
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 4px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                    Patient: {patient.get('name', patient_id)}
                </span>
            </div>
        </div>
    """)

    col_narrate, _ = st.columns([1, 1])
    with col_narrate:
        render_audio_narrator_button(
            "Please speak clearly and describe your primary symptoms, duration, and any discomfort you are feeling.",
            label="Listen Instructions",
            lang=lang,
            key="voice_page_instructions"
        )

    st.markdown("---")

    # Scope selection
    st.markdown("#### 1. Select Clinical Scope")
    scope_choice = st.radio(
        "Choose consultation scope for this voice intake:",
        ["Allopathic Clinical Concern", "AYUSH / Ayurvedic Holistic Concern", "General Symptom Dictation"],
        horizontal=True,
        key=f"voice_scope_select_{patient_id}"
    )

    st.markdown("---")

    # Voice Input Widget
    st.markdown("#### 2. Record or Dictate")
    transcript = render_voice_input_widget(
        label="Voice Dictation / Speak Your Symptoms",
        key=f"pat_voice_report_{patient_id}",
        language=lang,
        placeholder="e.g. I have had a severe headache and dizziness for the last three days...",
        symptom_matching=True
    )

    if transcript and transcript.strip():
        st.markdown("---")
        st.markdown("#### 3. Review & Save to Patient Record")
        
        detected_syms = map_transcript_to_symptoms(transcript, lang=lang)
        if detected_syms:
            st.success(f"Auto-recognized Clinical Indicators: {', '.join(detected_syms)}")

        c_save1, c_save2 = st.columns([1, 2])
        with c_save1:
            if st.button("Save Confirmed Intake to My Record", type="primary", use_container_width=True, key="save_confirmed_voice_intake_btn"):
                scope_key = "allopathy" if "Allopathic" in scope_choice else ("ayush" if "AYUSH" in scope_choice else patient.get("case_type", "allopathy"))
                
                # Add to symptoms
                sym_to_add = detected_syms if detected_syms else [transcript.strip()[:100]]
                current_syms = patient.get("symptoms", [])
                for s_item in sym_to_add:
                    s_name_to_check = s_item.get("name") if isinstance(s_item, dict) else str(s_item)
                    if not any((s.get("name") if isinstance(s, dict) else str(s)) == s_name_to_check for s in current_syms):
                        patient.setdefault("symptoms", []).append({
                            "id": new_id("SYM"),
                            "name": s_name_to_check,
                            "severity": "Moderate",
                            "onset": date.today().strftime("%Y-%m-%d"),
                            "system": scope_key
                        })

                # Add to timeline
                patient.setdefault("timeline", []).insert(0, {
                    "id": new_id("EVT"),
                    "title": f"Voice Intake: {transcript[:50]}...",
                    "type": "Voice Intake",
                    "date": date.today().strftime("%Y-%m-%d"),
                    "description": f"Recorded voice intake ({scope_choice}): {transcript.strip()}",
                    "source": "Clinical Voice Assistant"
                })

                if not patient.get("chief_complaint"):
                    patient["chief_complaint"] = transcript.strip()
                patient["case_type"] = scope_key

                save_patient_record(patient_id, patient, patients)
                sync_patient_evidence_to_backend(patient_id, patient)
                st.success("Your voice intake has been confirmed and saved directly to your permanent MedPath record!")
                st.rerun()

        with c_save2:
            render_audio_narrator_button(
                f"Your recorded intake states: {transcript.strip()}",
                label="Read Back My Intake",
                lang=lang,
                key="voice_readback_btn"
            )


# ==============================================================
# CLINICAL DASHBOARD & CARE PLAN RENDERERS (§1, §2, §3, §4, §5)
# ==============================================================

def render_simple_healthcare_timeline(timeline_events: list):
    """
    Renders a simple, visual, connected vertical timeline with connecting dots and lines:
    ● ───── ● ───── ●
    Concise date, event type, short title, and brief summary.
    """
    if not timeline_events:
        empty_state("No healthcare timeline events recorded yet.")
        return

    # Sort newest first
    sorted_events = sorted(
        [e for e in timeline_events if isinstance(e, dict)],
        key=lambda x: str(safe_get(x, "date", "")),
        reverse=True
    )

    items_to_show = sorted_events[:6]
    total_count = len(items_to_show)

    timeline_html = ['<div style="padding: 6px 0; margin-top: 4px;">']

    for idx, event in enumerate(items_to_show):
        e_type = safe_get(event, "type", safe_get(event, "event_type", "Clinical Event"))
        e_date = safe_get(event, "date", "Recent")
        e_title = safe_get(event, "title", safe_get(event, "name", ""))
        e_desc = safe_get(event, "description", safe_get(event, "summary", ""))

        if not e_title:
            e_title = e_desc[:55] if e_desc else str(e_type)
        if len(e_desc) > 85:
            e_desc = e_desc[:82] + "..."

        is_ayush = "ayush" in str(e_type).lower() or "ayush" in str(event.get("source", "")).lower() or "ayurved" in str(e_desc).lower()
        badge_bg = "#DCFCE7" if is_ayush else "#E0F2FE"
        badge_fg = "#15803D" if is_ayush else "#0369A1"
        dot_color = "#15803D" if is_ayush else "#14532D"

        is_last = (idx == total_count - 1)
        line_html = '<div style="width: 2px; flex-grow: 1; min-height: 28px; background: #CBD5E1; margin: 4px 0;"></div>' if not is_last else ''

        timeline_html.append(f"""
            <div style="display: flex; gap: 14px; position: relative;">
                <div style="display: flex; flex-direction: column; align-items: center; min-width: 18px;">
                    <div style="width: 14px; height: 14px; border-radius: 50%; background: {dot_color}; border: 3px solid #DADFDC; box-shadow: 0 0 0 1px {dot_color}; margin-top: 2px; flex-shrink: 0;"></div>
                    {line_html}
                </div>
                <div style="flex: 1; padding-bottom: {16 if not is_last else 4}px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;">
                        <span style="font-size: 0.82rem; font-weight: 800; color: #14532D;">{e_date}</span>
                        <span style="font-size: 0.72rem; font-weight: 700; background: {badge_bg}; color: {badge_fg}; padding: 2px 8px; border-radius: 4px; border: 1px solid {badge_fg}20;">
                            {e_type}
                        </span>
                    </div>
                    <div style="font-size: 0.9rem; font-weight: 700; color: #111111; margin-top: 2px;">
                        {e_title}
                    </div>
                    {f'<div style="font-size: 0.8rem; color: #555555; margin-top: 2px; line-height: 1.35;">{e_desc}</div>' if e_desc and e_desc != e_title else ''}
                </div>
            </div>
        """)

    timeline_html.append('</div>')
    md_html("".join(timeline_html))


def normalize_patient_medications(patient: dict):
    """
    Extracts, deduplicates, and classifies patient medications into ALLOPATHIC and AYUSH,
    identifying Medication Name, Purpose/Allocated for, and Dosage/Frequency without fabricating.
    """
    meds_raw = patient.get("medications", [])
    care_plans = patient.get("care_plans", [])
    
    items = []
    if isinstance(meds_raw, str):
        for part in meds_raw.split(";"):
            part = part.strip()
            if part:
                items.append(part)
    elif isinstance(meds_raw, list):
        items.extend(meds_raw)
        
    for cp in care_plans:
        if isinstance(cp, dict):
            for m in cp.get("medications_prescribed", []):
                if m not in items:
                    items.append(m)

    allopathic = []
    ayush = []
    
    for item in items:
        if isinstance(item, dict):
            name = item.get("name", "Medication")
            system = str(item.get("system", "")).lower()
            purpose = item.get("purpose") or item.get("indication")
            dosage = item.get("dosage", "-")
            frequency = item.get("frequency") or item.get("schedule", "-")
            
            is_ayush = (system == "ayush") or any(k in name.lower() for k in ["vati", "taila", "churna", "kwatha", "ghrita", "guggulu", "shankha", "ksheerabala", "triphala", "ashwagandha"])
        else:
            raw_str = str(item)
            is_ayush = ("[AYUSH]" in raw_str.upper()) or ("[HERBAL]" in raw_str.upper()) or any(k in raw_str.lower() for k in ["vati", "taila", "churna", "kwatha", "ghrita", "guggulu", "shankha", "ksheerabala", "triphala", "ashwagandha"])
            clean = re.sub(r"\[(ALLOPATHY|AYUSH|HERBAL)\]", "", raw_str, flags=re.I).strip()
            
            parts = [p.strip() for p in clean.split(" - ") if p.strip()]
            name = parts[0] if parts else clean
            dosage = "-"
            frequency = "-"
            purpose = None
            
            if len(parts) > 1:
                df = parts[1]
                if any(w in df.lower() for w in ["after", "before", "morning", "daily", "od", "bd", "tds", "hs", "night", "food", "meals", "once"]):
                    frequency = df
                else:
                    dosage = parts[1]
                    if len(parts) > 2:
                        frequency = parts[2]
            if len(parts) > 2 and frequency == "-":
                frequency = parts[2]
            if len(parts) > 3:
                purpose = parts[3]
                
        # Clinical purpose derivation from medication identity
        name_l = name.lower()
        if not purpose or purpose == "-":
            if "metformin" in name_l: purpose = "Blood Glucose Management (Type 2 Diabetes)"
            elif "telmisartan" in name_l or "amlodipine" in name_l: purpose = "Blood Pressure Control (Hypertension)"
            elif "atorvastatin" in name_l or "rosuvastatin" in name_l: purpose = "Lipid Regulation (Cholesterol)"
            elif "pantoprazole" in name_l or "omeprazole" in name_l: purpose = "Acid-Peptic Disorder / GERD"
            elif "ksheerabala" in name_l: purpose = "Joint & Neuro-Muscular Relief (Vata)"
            elif "shankha" in name_l: purpose = "Digestive Agni Support & Pitta Balance"
            elif "triphala" in name_l: purpose = "Bowel Regularity & Detoxification"
            elif "ashwagandha" in name_l: purpose = "Adaptogenic Vitality & Stress Relief"
            elif "vitamin d" in name_l: purpose = "Bone Mineral Metabolism Support"
            else: purpose = "Prescribed Clinical Regimen"
            
        med_obj = {
            "name": name,
            "purpose": purpose,
            "dosage": dosage,
            "frequency": frequency
        }
        
        if is_ayush:
            if not any(a["name"].lower() == name.lower() for a in ayush):
                ayush.append(med_obj)
        else:
            if not any(a["name"].lower() == name.lower() for a in allopathic):
                allopathic.append(med_obj)
                
    return allopathic, ayush


def render_active_medications_dashboard(patient: dict):
    """
    Renders cleanly separated Allopathic and AYUSH active medications and formulations
    with clear allocated-for/purpose, dosage, and frequency in clean rows/cards.
    """
    allo_meds, ayush_meds = normalize_patient_medications(patient)

    if not allo_meds and not ayush_meds:
        empty_state("No active medications or formulations recorded.")
        return

    # ALLOPATHIC SECTION
    if allo_meds:
        md_html("""
            <div style="font-size: 0.8rem; font-weight: 800; color: #0369A1; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                <span>🔬 Allopathic Prescriptions</span>
            </div>
        """)
        for m in allo_meds[:4]:
            dose_info = f"Dose: <b>{m['dosage']}</b>" if m['dosage'] != "-" else ""
            freq_info = f"Schedule: <b>{m['frequency']}</b>" if m['frequency'] != "-" else ""
            timing = " &bull; ".join([x for x in [dose_info, freq_info] if x])
            if not timing:
                timing = "Prescribed ongoing clinical regimen"

            md_html(f"""
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-left: 4px solid #0369A1; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;">
                        <div style="font-weight: 800; color: #0F172A; font-size: 0.92rem;">{m['name']}</div>
                        <span style="background: #E0F2FE; color: #0369A1; font-size: 0.72rem; font-weight: 700; padding: 2px 6px; border-radius: 4px; white-space: nowrap;">Modern Rx</span>
                    </div>
                    <div style="font-size: 0.82rem; color: #14532D; font-weight: 600; margin-top: 2px;">
                        Purpose: <span style="color: #334155; font-weight: 500;">{m['purpose']}</span>
                    </div>
                    <div style="font-size: 0.78rem; color: #64748B; margin-top: 2px;">
                        {timing}
                    </div>
                </div>
            """)

    # AYUSH SECTION
    if ayush_meds:
        md_html("""
            <div style="font-size: 0.8rem; font-weight: 800; color: #15803D; text-transform: uppercase; letter-spacing: 0.05em; margin-top: 14px; margin-bottom: 8px; display: flex; align-items: center; gap: 6px;">
                <span>🌿 AYUSH Formulations</span>
            </div>
        """)
        for m in ayush_meds[:4]:
            dose_info = f"Dose: <b>{m['dosage']}</b>" if m['dosage'] != "-" else ""
            freq_info = f"Schedule: <b>{m['frequency']}</b>" if m['frequency'] != "-" else ""
            timing = " &bull; ".join([x for x in [dose_info, freq_info] if x])
            if not timing:
                timing = "Traditional classical regimen"

            md_html(f"""
                <div style="background: #F0FDF4; border: 1px solid #DCFCE7; border-left: 4px solid #15803D; border-radius: 8px; padding: 10px 12px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;">
                        <div style="font-weight: 800; color: #14532D; font-size: 0.92rem;">{m['name']}</div>
                        <span style="background: #DCFCE7; color: #15803D; font-size: 0.72rem; font-weight: 700; padding: 2px 6px; border-radius: 4px; white-space: nowrap;">AYUSH Core</span>
                    </div>
                    <div style="font-size: 0.82rem; color: #14532D; font-weight: 600; margin-top: 2px;">
                        Purpose: <span style="color: #334155; font-weight: 500;">{m['purpose']}</span>
                    </div>
                    <div style="font-size: 0.78rem; color: #64748B; margin-top: 2px;">
                        {timing}
                    </div>
                </div>
            """)


def parse_care_plan_medications(meds_list):
    """
    Parses care plan medication lines or dictionaries into structured rows:
    Medication | System | Purpose / Allocated For | Dosage | Frequency | Duration
    Guarantees strings are never treated as character iterables.
    """
    if not meds_list:
        return []
    meds_list = normalize_list(meds_list)
    parsed = []
    for m in meds_list:
        if isinstance(m, dict):
            name = str(m.get("name") or m.get("medication") or m.get("medicine") or "Medication").strip()
            raw_sys = str(m.get("system") or "").strip()
            if not raw_sys:
                raw_sys = "AYUSH" if any(k in name.lower() for k in ["vati", "taila", "churna", "kwatha", "ghrita", "guggulu", "shankha", "ksheerabala", "triphala", "ashwagandha"]) else "Allopathy"
            parsed.append({
                "name": name,
                "system": raw_sys.capitalize(),
                "purpose": str(m.get("purpose") or m.get("indication") or "Prescribed Clinical Regimen").strip(),
                "dosage": str(m.get("dosage") or m.get("dose") or "-").strip(),
                "frequency": str(m.get("frequency") or m.get("schedule") or "-").strip(),
                "duration": str(m.get("duration") or "30 days").strip()
            })
        else:
            raw_str = str(m).strip()
            if not raw_str:
                continue
            system = "AYUSH" if any(k in raw_str.upper() for k in ["[AYUSH]", "[HERBAL]", "TAILA", "VATI", "CHURNA", "KWATHA", "GHRITA", "GUGGULU", "SHANKHA", "KSHEERABALA", "TRIPHALA", "ASHWAGANDHA"]) else "Allopathy"
            clean = re.sub(r"\[(ALLOPATHY|AYUSH|HERBAL)\]", "", raw_str, flags=re.I).strip()
            
            # Split by em-dash, en-dash, or regular hyphen
            clean = clean.replace("—", " - ").replace("–", " - ")
            parts = [p.strip() for p in clean.split(" - ") if p.strip()]
            name = parts[0] if parts else clean
            dosage = "-"
            frequency = "-"
            duration = "30 days"
            purpose = "-"

            if len(parts) > 1:
                df = parts[1]
                if any(w in df.lower() for w in ["after", "before", "morning", "daily", "od", "bd", "tds", "hs", "night", "food", "meals", "once", "twice"]):
                    frequency = df
                    if "tablet" in df.lower() or "tabs" in df.lower():
                        match = re.search(r"(\d+\s*(?:tabs?|tablets?|mg|ml|gm))", df, re.I)
                        dosage = match.group(1) if match else "1 unit"
                    elif "external" in df.lower():
                        dosage = "Topical Application"
                else:
                    dosage = parts[1]
                    if len(parts) > 2:
                        frequency = parts[2]
            elif len(parts) == 1:
                # If single string like 'Paracetamol 500mg Twice daily' without ' - '
                dose_match = re.search(r"\b(\d+\s*(?:mg|ml|gm|mcg|tablets?|tabs?))\b", name, re.I)
                if dose_match:
                    dosage = dose_match.group(1)
                    name = name.replace(dose_match.group(0), "").strip()
                freq_match = re.search(r"\b(once daily|twice daily|thrice daily|once a day|twice a day|od|bd|tds|hs|at bedtime|morning|night|after meals|before meals|daily)\b", name, re.I)
                if freq_match:
                    frequency = freq_match.group(1).title()
                    name = name.replace(freq_match.group(0), "").strip()
                name = re.sub(r"\s+", " ", name).strip()

            if len(parts) > 2 and frequency == "-":
                frequency = parts[2]
            if len(parts) > 3:
                purpose = parts[3]

            name_l = name.lower()
            if purpose == "-":
                if "metformin" in name_l: purpose = "Glycemic Control (Type 2 Diabetes)"
                elif "telmisartan" in name_l or "amlodipine" in name_l: purpose = "Blood Pressure Control (Hypertension)"
                elif "atorvastatin" in name_l or "rosuvastatin" in name_l: purpose = "Lipid Regulation (Cholesterol)"
                elif "pantoprazole" in name_l or "omeprazole" in name_l: purpose = "Acid-Peptic Disorder / GERD"
                elif "paracetamol" in name_l: purpose = "Antipyretic & Analgesic (Fever / Pain)"
                elif "ksheerabala" in name_l: purpose = "Joint & Neuro-Muscular Relief (Vata)"
                elif "shankha" in name_l: purpose = "Digestive Agni Support & Pitta Balance"
                elif "triphala" in name_l: purpose = "Bowel Regularity & Detoxification"
                elif "ashwagandha" in name_l: purpose = "Adaptogenic Vitality & Stress Relief"
                else: purpose = "Prescribed Clinical Therapy"

            parsed.append({
                "name": name,
                "system": system,
                "purpose": purpose,
                "dosage": dosage,
                "frequency": frequency,
                "duration": duration
            })
    return parsed


def render_prescribed_care_plan_card(p: dict):
    """
    Renders a beautifully aligned, structured Prescribed Care Plan layout:
    - Clean Header with doctor & dates
    - MEDICATIONS Table: Medication | System | Purpose / Allocated For | Dosage | Frequency | Duration
    - LIFESTYLE RECOMMENDATIONS: Visually separated list
    - DIETARY RECOMMENDATIONS: Visually separated list
    - FOLLOW-UP / MONITORING: Clear schedule & actions
    """
    title = p.get("title", "Clinical Care Plan")
    doc_name = p.get("doctor_name", "Physician")
    status = p.get("status", "Active")
    f_date = p.get("follow_up_date", "To be scheduled")
    meds = normalize_list(p.get("medications_prescribed", []))
    labs = normalize_list(p.get("investigations_ordered", []))
    life_raw = normalize_list(p.get("lifestyle_recommendations", []))
    diet_raw = normalize_list(p.get("dietary_recommendations", []))
    tasks = normalize_list(p.get("patient_tasks", []))
    issued_date = p.get("issued_date") or p.get("created_at", "")[:10]

    is_active = (str(status).lower() == "active")
    border_color = "#14532D" if is_active else "#94A3B8"
    status_bg = "#DCFCE7" if is_active else "#F1F5F9"
    status_fg = "#166534" if is_active else "#64748B"

    # Separate lifestyle vs dietary recommendations
    lifestyle_items = []
    dietary_items = []
    for item in life_raw:
        item_str = str(item).strip()
        if not item_str:
            continue
        il = item_str.lower()
        if any(w in il for w in ["food", "diet", "water", "hydration", "meal", "spice", "sour", "sugar", "salt", "tea", "coffee", "intake", "digest", "eating"]):
            dietary_items.append(item_str)
        else:
            lifestyle_items.append(item_str)
            
    for item in diet_raw:
        item_str = str(item).strip()
        if item_str and item_str not in dietary_items:
            dietary_items.append(item_str)

    parsed_meds = parse_care_plan_medications(meds)

    # Build medication table rows with guaranteed word wrapping and column alignment
    med_rows = []
    for m in parsed_meds:
        sys_val = str(m.get("system", "Allopathy")).upper()
        sys_badge_bg = "#DCFCE7" if sys_val == "AYUSH" else "#E0F2FE"
        sys_badge_fg = "#15803D" if sys_val == "AYUSH" else "#0369A1"
        med_rows.append(f"""
            <tr style="border-bottom: 1px solid #E2E8F0;">
                <td style="padding: 12px 14px; font-weight: 700; color: #0F172A; min-width: 150px; white-space: normal; word-break: normal; overflow-wrap: break-word; line-height: 1.45;">{m['name']}</td>
                <td style="padding: 12px 14px; min-width: 90px; white-space: nowrap;"><span style="background: {sys_badge_bg}; color: {sys_badge_fg}; font-size: 0.75rem; font-weight: 700; padding: 3px 8px; border-radius: 4px; display: inline-block;">{m['system']}</span></td>
                <td style="padding: 12px 14px; color: #334155; min-width: 160px; white-space: normal; word-break: normal; overflow-wrap: break-word; line-height: 1.45;">{m['purpose']}</td>
                <td style="padding: 12px 14px; color: #334155; font-weight: 600; min-width: 90px; white-space: nowrap;">{m['dosage']}</td>
                <td style="padding: 12px 14px; color: #334155; min-width: 110px; white-space: normal; word-break: normal; overflow-wrap: break-word; line-height: 1.4;">{m['frequency']}</td>
                <td style="padding: 12px 14px; color: #64748B; min-width: 80px; white-space: nowrap;">{m['duration']}</td>
            </tr>
        """)

    med_table_html = "".join(med_rows) if med_rows else """
        <tr><td colspan="6" style="padding: 16px; text-align: center; color: #64748B;">No medications prescribed in this care plan.</td></tr>
    """

    lifestyle_lis = "".join([f"<li style='margin-bottom: 6px; line-height: 1.45; word-break: normal;'>{it}</li>" for it in lifestyle_items]) if lifestyle_items else "<li>Maintain regular daily physical activity and adequate sleep.</li>"
    dietary_lis = "".join([f"<li style='margin-bottom: 6px; line-height: 1.45; word-break: normal;'>{it}</li>" for it in dietary_items]) if dietary_items else "<li>Follow a balanced, wholesome diet with sufficient daily hydration.</li>"
    
    monitoring_html = f"<b>Scheduled Follow-up:</b> {f_date}"
    if tasks:
        monitoring_html += "<br/>" + "<br/>".join([f"&bull; {t}" for t in tasks])
    if labs:
        monitoring_html += "<br/><b>Ordered Diagnostic Tests:</b> " + ", ".join([str(l) for l in labs])

    md_html(f"""
        <div style="background: #FFFFFF; border: 1.5px solid {border_color}; border-left: 6px solid {border_color}; border-radius: 12px; padding: 22px; margin-bottom: 24px; box-shadow: 0 4px 6px -1px rgba(20, 83, 45, 0.05);">
            <!-- Care Plan Header -->
            <div style="display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #DADFDC; padding-bottom: 12px; margin-bottom: 18px; flex-wrap: wrap; gap: 10px;">
                <div>
                    <div style="font-size: 0.78rem; font-weight: 800; color: #14532D; text-transform: uppercase; letter-spacing: 0.05em;">Prescribed Care Plan</div>
                    <h3 style="font-family: 'Outfit', sans-serif; font-size: 1.35rem; font-weight: 800; color: #111111; margin: 2px 0 0 0;">{title}</h3>
                    <div style="font-size: 0.85rem; color: #555555; margin-top: 3px;">
                        Prescribed by: <b>Dr. {doc_name}</b> &bull; Issued Date: <b>{issued_date or 'Recent'}</b>
                    </div>
                </div>
                <span style="background: {status_bg}; color: {status_fg}; font-weight: 800; font-size: 0.82rem; padding: 4px 12px; border-radius: 6px; border: 1px solid {status_fg};">
                    {status}
                </span>
            </div>

            <!-- SECTION 1: MEDICATIONS -->
            <div style="margin-bottom: 22px;">
                <div style="font-size: 0.95rem; font-weight: 800; color: #14532D; text-transform: uppercase; margin-bottom: 10px; display: flex; align-items: center; gap: 6px;">
                    {get_icon('pill', size=18, color='#14532D')}
                    <span>Prescribed Medications & Formulations</span>
                </div>
                <div style="overflow-x: auto; border: 1px solid #E2E8F0; border-radius: 8px;">
                    <table style="width: 100%; border-collapse: collapse; font-size: 0.88rem; text-align: left; min-width: 680px;">
                        <thead>
                            <tr style="background: #F8FAFC; border-bottom: 2px solid #CBD5E1;">
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 150px;">Medication</th>
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 90px;">System</th>
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 160px;">Purpose / Allocated For</th>
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 90px;">Dosage</th>
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 110px;">Frequency / Timing</th>
                                <th style="padding: 12px 14px; color: #14532D; font-weight: 800; min-width: 80px;">Duration</th>
                            </tr>
                        </thead>
                        <tbody>
                            {med_table_html}
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- SECTION 2 & 3: LIFESTYLE & DIETARY (VISUALLY SEPARATED) -->
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 14px; margin-bottom: 18px;">
                <div style="background: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 14px 16px;">
                    <div style="font-size: 0.88rem; font-weight: 800; color: #166534; margin-bottom: 8px; text-transform: uppercase;">
                        🏃 Lifestyle Recommendations
                    </div>
                    <ul style="margin: 0; padding-left: 20px; font-size: 0.86rem; color: #14532D; line-height: 1.55;">
                        {lifestyle_lis}
                    </ul>
                </div>
                <div style="background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 8px; padding: 14px 16px;">
                    <div style="font-size: 0.88rem; font-weight: 800; color: #92400E; margin-bottom: 8px; text-transform: uppercase;">
                        🥗 Dietary Recommendations
                    </div>
                    <ul style="margin: 0; padding-left: 20px; font-size: 0.86rem; color: #78350F; line-height: 1.55;">
                        {dietary_lis}
                    </ul>
                </div>
            </div>

            <!-- SECTION 4: FOLLOW-UP / MONITORING -->
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 14px 16px;">
                <div style="font-size: 0.88rem; font-weight: 800; color: #1E293B; margin-bottom: 6px; text-transform: uppercase;">
                    📅 Follow-up / Clinical Monitoring
                </div>
                <div style="font-size: 0.86rem; color: #334155; line-height: 1.5;">
                    {monitoring_html}
                </div>
            </div>
        </div>
    """)


def patient_dashboard_page(user):
    """
    Patient Dashboard:
    - Clean clinical journey layout without statistical clutter
    - Milestone-driven recent healthcare timeline (● ───── ● ───── ●)
    - Clearly separated Active Allopathic Medications and AYUSH Formulations with allocated purposes
    - Seamless navigation to Case Workspace, Consultation, Clinical Assistant, and Documents
    """
    patient_header(user)
    patient_id = user.get("patient_id")

    if not patient_id:
        st.warning("Your account is registered, but a Patient ID has not been assigned.")
        st.info(f"Registered User: **{user.get('full_name', 'Patient')}** (Role: `{user.get('role', 'patient')}`)")
        return

    patient, patients = get_patient_record(patient_id)
    if patient is None:
        patient = ensure_patient_record(user)
        patients[patient_id] = patient

    patient.setdefault("symptoms", [])
    patient.setdefault("labs", [])
    patient.setdefault("documents", [])
    patient.setdefault("timeline", [])
    patient.setdefault("medications", [])
    patient.setdefault("appointments", [])

    dash_lang = get_current_language(user)

    # Welcome Header Card
    full_name = user.get("full_name") or patient.get("name", "Patient")
    md_html(f"""
        <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 14px; padding: 20px 24px; margin-bottom: 20px; box-shadow: 0 2px 6px rgba(20, 83, 45, 0.05);">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px;">
                <div>
                    <div style="font-size: 0.78rem; font-weight: 800; color: #14532D; text-transform: uppercase; letter-spacing: 0.05em;">Personal Health Dashboard</div>
                    <h3 style="font-family: 'Outfit', sans-serif; font-size: 1.45rem; font-weight: 800; color: #111111; margin: 2px 0 0 0;">
                        {full_name}
                    </h3>
                    <div style="font-size: 0.85rem; color: #555555; margin-top: 3px;">
                        Patient ID: <b>{patient_id}</b> &bull; Longitudinal healthcare timeline, clinical prescriptions, and holistic care.
                    </div>
                </div>
                <div style="display: flex; gap: 8px;">
                    <span style="background: #DADFDC; color: #14532D; border: 1px solid #14532D; padding: 5px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                        Verified Identity
                    </span>
                </div>
            </div>
        </div>
    """)

    # Guided Patient Care Workflow Banner (Replaces cluttered buttons as per §8)
    consult_info = patient.get("consultation") or {}
    token_num = patient.get("case_token_number") or patient.get("token") or consult_info.get("token")
    assigned_doc = patient.get("assigned_doctor_name") or consult_info.get("assigned_doctor_name")
    assigned_doc_id = patient.get("doctor_id") or consult_info.get("doctor_id")
    assigned_ward = patient.get("ward") or consult_info.get("ward")
    slot_disp = patient.get("visit_time_slot") or consult_info.get("consultation_slot") or "30-Minute Consultation"
    is_completed = bool(patient.get("consultation_completed"))
    has_active_consult = bool(token_num and not is_completed)

    if has_active_consult:
        md_html(f"""
            <div class="clinical-card mp-3d-card" style="margin-bottom: 20px; border-left: 5px solid #14532D; background: linear-gradient(135deg, #FFFFFF 0%, #F4F7F5 100%);">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                    <div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="mp-3d-token">{token_num}</span>
                            <span style="font-weight: 800; font-size: 1.15rem; color: #14532D;">Upcoming Clinical Consultation</span>
                        </div>
                        <div style="font-size: 0.88rem; color: #333333; margin-top: 8px;">
                            <b>Doctor:</b> {assigned_doc or 'Attending Physician'}{f' (ID: {assigned_doc_id})' if assigned_doc_id else ''} &bull; 
                            <b>Ward:</b> {assigned_ward or 'General Consultation'} &bull; 
                            <b>Slot:</b> {slot_disp}
                        </div>
                    </div>
                    <div>
                        <span style="background: #E8F5E9; color: #1B5E20; border: 1.5px solid #81C784; padding: 6px 14px; border-radius: 8px; font-weight: 700; font-size: 0.85rem;">
                            Queue Status: Awaiting Consultation
                        </span>
                    </div>
                </div>
            </div>
        """)
        c_act1, _ = st.columns([1, 2])
        with c_act1:
            if st.button("📋 View Consultation Queue & Token Details", key="dash_view_consultation_btn", type="primary", use_container_width=True):
                st.session_state.page = "Consultation"
                st.rerun()
    else:
        md_html("""
            <div class="clinical-card mp-3d-card" style="margin-bottom: 20px; border-left: 5px solid #14532D; background: linear-gradient(135deg, #FFFFFF 0%, #F8FAF9 100%);">
                <div style="font-size: 0.76rem; font-weight: 800; color: #14532D; text-transform: uppercase; letter-spacing: 0.05em;">Guided Care Workflow</div>
                <h4 style="color: #14532D; margin: 4px 0 8px 0; font-size: 1.15rem; font-weight: 800;">Next Step: Patient Case Intake & Doctor Selection</h4>
                <div style="font-size: 0.88rem; color: #444444; margin-bottom: 12px; line-height: 1.5;">
                    Follow the streamlined workflow: Record symptoms via text or voice &bull; Select consulting Doctor by Doctor ID &bull; Receive your verified 30-minute consultation token.
                </div>
                <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                    <span style="background: #E8F5E9; color: #14532D; padding: 4px 10px; border-radius: 6px; font-size: 0.8rem; font-weight: 700;">1. Case Intake</span>
                    <span style="color: #94A3B8;">&rarr;</span>
                    <span style="background: #F1F5F9; color: #475569; padding: 4px 10px; border-radius: 6px; font-size: 0.8rem; font-weight: 700;">2. Doctor Selection</span>
                    <span style="color: #94A3B8;">&rarr;</span>
                    <span style="background: #F1F5F9; color: #475569; padding: 4px 10px; border-radius: 6px; font-size: 0.8rem; font-weight: 700;">3. 30-Min Token</span>
                    <span style="color: #94A3B8;">&rarr;</span>
                    <span style="background: #F1F5F9; color: #475569; padding: 4px 10px; border-radius: 6px; font-size: 0.8rem; font-weight: 700;">4. Clinical Insights</span>
                </div>
            </div>
        """)
        c_act1, _ = st.columns([1, 2])
        with c_act1:
            if st.button("🚀 Begin Case Intake & Doctor Selection", key="dash_start_intake_btn", type="primary", use_container_width=True):
                st.session_state.page = "Case Workspace"
                st.rerun()

    st.write("")

    # Recent Timeline and Active Medications Columns (§3 & §4)
    c_tl, c_med = st.columns(2)

    with c_tl:
        md_html(f"""
            <div class="clinical-card" style="height: 100%;">
                <div class="clinical-card-header">
                    <h4 class="clinical-card-title">
                        {get_icon('calendar_timeline', size=18, color='#14532D')}
                        <span>Recent Healthcare Timeline</span>
                    </h4>
                </div>
            """)
        render_simple_healthcare_timeline(patient.get("timeline", []))
        md_html("</div>")

    with c_med:
        md_html(f"""
            <div class="clinical-card" style="height: 100%;">
                <div class="clinical-card-header">
                    <h4 class="clinical-card-title">
                        {get_icon('pill', size=18, color='#14532D')}
                        <span>Active Medications & Formulations</span>
                    </h4>
                </div>
            """)
        render_active_medications_dashboard(patient)
        md_html("</div>")


def case_workspace_page(user: dict, role: str = "Patient"):
    """
    Case Intake Workspace (§1, §2, §3, §4, §9, §12):
    - Focused exclusively on pre-consultation Case Intake ("What information is being collected before consultation?")
    - Doctor Selection with Doctor ID as the primary identifier (Doctor ID, Name, Department, Ward, Ward service details)
    - Voice Case Intake (Record Voice → Transcribe → Review & Edit → Save)
    - 30-minute consultation slot generation and genuine token creation
    - Persistent case submission linking Doctor ID, Ward, and Token, immediately navigating to Consultation
    """
    patient_id = user.get("patient_id") if role.lower() == "patient" else st.session_state.get("selected_patient_id")
    if not patient_id:
        st.warning("Please select or register a patient record first.")
        return

    patient, patients = get_patient_record(patient_id)
    if not patient:
        st.error("Patient record not found.")
        return

    lang = get_current_language(user)

    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.55rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('clipboard_check', size=26, color='#14532D')}
                    <span>Patient Case Intake & Registration</span>
                </h2>
                <div style="color: #444444; font-size: 0.88rem; margin-top: 2px;">
                    Pre-consultation clinical intake: symptom capture, voice dictation, doctor selection & 30-minute consultation token generation
                </div>
            </div>
            <div>
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 5px 14px; border-radius: 8px; font-size: 0.84rem; font-weight: 700;">
                    Patient: {patient.get('name', patient_id)} ({patient_id})
                </span>
            </div>
        </div>
    """)

    tab_allo, tab_ayush = st.tabs([
        "🔬 Allopathic Clinical Intake",
        "🌿 AYUSH Holistic Intake"
    ])

    # -------------------------------------------------------------
    # 1. ALLOPATHIC CLINICAL INTAKE
    # -------------------------------------------------------------
    with tab_allo:
        if role.lower() == "doctor":
            st.markdown("#### 🩺 Clinical Case Review & Intake Findings")
            st.caption("Review documented chief complaint, symptoms, vitals, assigned doctor, and triage status.")
            chief = patient.get("chief_complaint") or "General Health Assessment"
            token = patient.get("case_token_number") or patient.get("token") or "TK-001"
            v = patient.get("vitals", {})
            assigned_doc = patient.get("assigned_doctor_name") or "Dr. Rameshwaran"
            assigned_doc_id = patient.get("doctor_id") or "DOC-016"
            assigned_ward = patient.get("ward") or "Ward A — General Outpatient Wing"
            slot = patient.get("visit_time_slot") or "30-Minute Consultation"
            
            c1, c2 = st.columns(2)
            with c1:
                st.write(f"**Primary Chief Complaint:** {chief}")
                st.write(f"**Assigned Doctor:** {assigned_doc} (`{assigned_doc_id}`)")
                st.write(f"**Ward:** {assigned_ward}")
                st.write(f"**Consultation Slot:** {slot}")
            with c2:
                st.write(f"**Consultation Token:** `{token}`")
                st.write(f"**Vitals:** BP: {v.get('bp', '-')} | Pulse: {v.get('pulse', '-')} | Temp: {v.get('temp', '-')} | SpO2: {v.get('spo2', '-')}")
                st.write(f"**Intake Registered At:** {str(patient.get('case_registered_at', 'Recent'))[:16].replace('T', ' ')}")
                st.write(f"**Status:** {'Consultation Completed' if patient.get('consultation_completed') else 'Awaiting Consultation'}")
            
            st.markdown("##### Documented Symptoms")
            syms = normalize_symptoms(patient.get("symptoms", []))
            if syms:
                for s in syms:
                    st.markdown(f"- **{s.get('name', 'Symptom')}** (Severity: {s.get('severity', 'Moderate')})")
            else:
                st.caption("No specific symptoms documented.")
        else:
            # Patient / CHW Case Registration Flow
            st.markdown("#### 1. Doctor Selection (by Doctor ID)")
            st.caption("Choose the consulting clinician for this visit. The Doctor ID is your primary clinical reference.")
            chosen_doc = render_doctor_selection_component(
                active_doc_id=patient.get("doctor_id"),
                pathway="allopathy",
                key="allo_ws_doc"
            )

            st.write("")
            st.markdown("#### 2. Clinical Case Intake (Voice or Text)")
            st.caption("Record your symptoms speaking naturally, or fill in the structured intake fields below.")
            
            voice_result = render_voice_case_intake(patient_id=patient_id, key_prefix="allo_ws_voice", lang=lang)
            
            # Default values from voice if captured, or existing patient record
            extracted = (voice_result or {}).get("extracted") or (voice_result or {})
            default_chief = extracted.get("chief_complaint") or patient.get("chief_complaint", "")
            default_dur = extracted.get("duration") or "1-3 days"
            default_assoc = extracted.get("symptoms") or []
            
            with st.form("allo_ws_intake_form"):
                st.markdown("##### 📝 Review & Submit Clinical Information")
                c_chief = st.text_input(
                    "Primary Chief Complaint / Reason for Consultation *",
                    value=default_chief,
                    placeholder="e.g. Recurrent fever, mild headache, and dry cough"
                )
                
                c1, c2 = st.columns(2)
                with c1:
                    dur_options = ["< 24 hours", "1-3 days", "4-7 days", "1-4 weeks", "1-6 months", "> 6 months"]
                    dur_idx = 1
                    for i, opt in enumerate(dur_options):
                        if opt.lower() in str(default_dur).lower():
                            dur_idx = i
                            break
                    c_dur = st.selectbox("Onset Duration", dur_options, index=dur_idx)
                with c2:
                    c_sev = st.selectbox("Severity Level", ["Mild", "Moderate", "Severe"], index=1)
                
                all_sym_choices = ["Fever", "Cough", "Chest tightness", "Headache", "Dizziness", "Fatigue", "Breathlessness", "Loss of appetite", "Nausea", "Joint pain"]
                preselected_syms = [s for s in default_assoc if s in all_sym_choices]
                c_assoc = st.multiselect("Associated Symptoms", all_sym_choices, default=preselected_syms)
                
                st.markdown("###### Baseline Vitals (Optional)")
                v1, v2, v3, v4 = st.columns(4)
                v_bp = v1.text_input("BP (mmHg)", value=patient.get("vitals", {}).get("bp", "120/80"))
                v_pulse = v2.text_input("Pulse (bpm)", value=patient.get("vitals", {}).get("pulse", "72"))
                v_temp = v3.text_input("Temp (°F)", value=patient.get("vitals", {}).get("temp", "98.6"))
                v_spo2 = v4.text_input("SpO2 (%)", value=patient.get("vitals", {}).get("spo2", "99"))

                submitted = st.form_submit_button("💾 Save Case & Generate 30-Min Consultation Token", type="primary", use_container_width=True)
                if submitted:
                    if not c_chief.strip():
                        st.error("Please provide your primary chief complaint or reason for consultation before proceeding.")
                    elif not chosen_doc or not chosen_doc.get("doctor_id"):
                        st.error("Please select a valid Doctor ID for consultation.")
                    else:
                        # 30-minute consultation slot calculation
                        slot_info = calculate_consultation_slot(queue_position=1, start_hour=9, start_minute=0)
                        slot_str = slot_info["time_slot"]
                        
                        # Generate genuine token associated with Doctor ID and Patient ID
                        assigned_doc_id = chosen_doc.get("doctor_id", "DOC-016")
                        assigned_doc_name = chosen_doc.get("full_name") or chosen_doc.get("name", "Dr. Rameshwaran")
                        if not assigned_doc_name.lower().startswith("dr."):
                            assigned_doc_name = f"Dr. {assigned_doc_name}"
                        assigned_ward = chosen_doc.get("ward", "Ward A — General Outpatient Wing")
                        assigned_ward_info = chosen_doc.get("ward_info", "OPD Block 1 • Clinical Consultation & Triage")
                        
                        token_num = generate_consultation_token(assigned_doc_id, patient_id, queue_index=1)
                        reg_timestamp = datetime.now().isoformat()
                        
                        # Persist into patient dictionary
                        patient["token"] = token_num
                        patient["case_token_number"] = token_num
                        patient["case_type"] = "allopathy"
                        patient["chief_complaint"] = c_chief.strip()
                        patient["doctor_id"] = assigned_doc_id
                        patient["assigned_doctor_name"] = assigned_doc_name
                        patient["ward"] = assigned_ward
                        patient["ward_info"] = assigned_ward_info
                        patient["consultation_slot"] = slot_str
                        patient["visit_time_slot"] = slot_str
                        patient["symptoms"] = normalize_symptoms(c_assoc if c_assoc else [c_chief.strip()])
                        patient["vitals"] = {"bp": v_bp, "pulse": v_pulse, "temp": v_temp, "spo2": v_spo2}
                        patient["case_registration_completed"] = True
                        patient["consultation_completed"] = False
                        patient["case_registered_at"] = reg_timestamp
                        
                        patient["consultation"] = {
                            "token": token_num,
                            "case_token_number": token_num,
                            "registered_at": reg_timestamp,
                            "date": date.today().strftime("%Y-%m-%d"),
                            "status": "Waiting",
                            "purpose": c_chief.strip(),
                            "doctor_id": assigned_doc_id,
                            "assigned_doctor_name": assigned_doc_name,
                            "ward": assigned_ward,
                            "ward_info": assigned_ward_info,
                            "consultation_slot": slot_str,
                            "visit_time_slot": slot_str,
                            "estimated_wait": slot_info["estimated_wait_info"],
                            "hospital_name": chosen_doc.get("hospital", "MedPath General Hospital"),
                            "pathway": "allopathy"
                        }
                        
                        # Longitudinal Timeline Event
                        if "timeline" not in patient or not isinstance(patient["timeline"], list):
                            patient["timeline"] = []
                        patient["timeline"] = [ev for ev in patient["timeline"] if ev.get("type") != "Case Registration" or ev.get("date") != date.today().strftime("%Y-%m-%d")]
                        patient["timeline"].insert(0, {
                            "id": new_id("EVT"),
                            "title": "Case Registered",
                            "type": "Case Registration",
                            "date": date.today().strftime("%Y-%m-%d"),
                            "details": f"Token: {token_num} • Doctor: {assigned_doc_name} ({assigned_doc_id}) • Ward: {assigned_ward} • Slot: {slot_str}",
                            "description": f"Allopathic case registered with Token #{token_num}.",
                            "source": "Case Workspace Intake"
                        })
                        
                        # Save in JSON database
                        save_patient_record(patient_id, patient, patients)
                        
                        # Save in SQLite Backend Database via API
                        try:
                            start_case(
                                patient_id=patient_id,
                                language=lang,
                                doctor_id=assigned_doc_id,
                                doctor_name=assigned_doc_name,
                                ward=assigned_ward,
                                ward_info=assigned_ward_info,
                                chief_complaint=c_chief.strip(),
                                token_number=token_num,
                                consultation_slot=slot_str
                            )
                        except Exception:
                            pass
                        
                        sync_patient_evidence_to_backend(patient_id, patient)
                        st.success(f"Case Intake successfully saved! Token #{token_num} generated for {assigned_doc_name} ({assigned_ward}) — 30-Min Slot: {slot_str}.")
                        st.session_state.page = "Consultation"
                        st.rerun()

    # -------------------------------------------------------------
    # 2. AYUSH CLINICAL INTAKE
    # -------------------------------------------------------------
    with tab_ayush:
        if role.lower() == "doctor":
            st.markdown("#### 🌿 AYUSH Constitutional & Nidana Review")
            st.caption("Review documented traditional constitution, Agni status, and Nidana factors.")
            ayush = patient.get("ayush_profile", {})
            if ayush:
                render_ayush_assessment_card(ayush, lang=lang)
            else:
                empty_state("No AYUSH constitutional profile recorded for this patient.")
        else:
            st.markdown("#### 1. AYUSH Doctor Selection (by Doctor ID)")
            st.caption("Choose the consulting Ayurvedic/AYUSH clinician. Ward and clinic details are mapped to their Doctor ID.")
            chosen_ayush_doc = render_doctor_selection_component(
                active_doc_id=patient.get("doctor_id"),
                pathway="ayush",
                key="ayush_ws_doc"
            )

            st.write("")
            st.markdown("#### 2. Constitutional & Holistic Intake (Voice or Text)")
            st.caption("Dictate symptoms or record Prakriti, Agni, and Nidana factors.")
            
            voice_result_ay = render_voice_case_intake(patient_id=patient_id, key_prefix="ayush_ws_voice", lang=lang)
            extracted_ay = (voice_result_ay or {}).get("extracted") or (voice_result_ay or {})
            default_chief_ay = extracted_ay.get("chief_complaint") or patient.get("chief_complaint", "")
            
            with st.form("ayush_ws_case_form"):
                st.markdown("##### 📝 Review & Submit AYUSH Holistic Intake")
                ay_chief = st.text_input(
                    "Primary Chief Complaint (Rupa / Lakshana) *",
                    value=default_chief_ay,
                    placeholder="e.g. Chronic indigestion, joint stiffness aggravated in cold weather"
                )
                
                c1, c2 = st.columns(2)
                with c1:
                    ay_prakriti = st.selectbox("Observed Prakriti", ["Vata-Pitta", "Pitta-Kapha", "Vata-Kapha", "Sama Tri-Dosha"])
                    ay_agni = st.selectbox("Agni (Digestive Fire)", ["Sama Agni (Balanced)", "Vishama Agni (Variable/Bloating)", "Tikshna Agni (Hyperacidic/Burning)", "Manda Agni (Sluggish)"])
                with c2:
                    ay_koshtha = st.selectbox("Koshtha (Bowel Tendency)", ["Madhyama (Normal)", "Krura (Hard/Constipated)", "Mrudu (Soft/Loose)"])
                    ay_diet = st.selectbox("Ahara (Dietary Pattern)", ["Sattvic / Vegetarian", "Mixed / Rajasic", "Heavy / Tamasic"])
                
                ay_vihara = st.text_input("Vihara (Daily Regimen & Sleep)", value="Moderate physical activity, 7 hours sleep")
                ay_nidana = st.text_input("Nidana (Etiological Triggers)", placeholder="e.g. Irregular meal timings, excessive stress...")

                submitted_ay = st.form_submit_button("🌿 Save AYUSH Intake & Generate 30-Min Consultation Token", type="primary", use_container_width=True)
                if submitted_ay:
                    if not ay_chief.strip():
                        st.error("Please enter the primary chief complaint or reason for consultation.")
                    elif not chosen_ayush_doc or not chosen_ayush_doc.get("doctor_id"):
                        st.error("Please select a valid AYUSH Doctor ID.")
                    else:
                        slot_info_ay = calculate_consultation_slot(queue_position=1, start_hour=9, start_minute=0)
                        slot_str_ay = slot_info_ay["time_slot"]
                        
                        assigned_ay_doc_id = chosen_ayush_doc.get("doctor_id", "DOC-018")
                        assigned_ay_doc_name = chosen_ayush_doc.get("full_name") or chosen_ayush_doc.get("name", "Dr. Mehta")
                        if not assigned_ay_doc_name.lower().startswith("dr."):
                            assigned_ay_doc_name = f"Dr. {assigned_ay_doc_name}"
                        assigned_ay_ward = chosen_ayush_doc.get("ward", "AYUSH Integrated Health Wing")
                        assigned_ay_ward_info = chosen_ayush_doc.get("ward_info", "Holistic Wellness Block • Constitutional Assessment & Panchakarma")
                        
                        token_num_ay = generate_consultation_token(assigned_ay_doc_id, patient_id, queue_index=1)
                        reg_timestamp_ay = datetime.now().isoformat()
                        
                        patient["token"] = token_num_ay
                        patient["case_token_number"] = token_num_ay
                        patient["case_type"] = "ayush"
                        patient["chief_complaint"] = ay_chief.strip()
                        patient["doctor_id"] = assigned_ay_doc_id
                        patient["assigned_doctor_name"] = assigned_ay_doc_name
                        patient["ward"] = assigned_ay_ward
                        patient["ward_info"] = assigned_ay_ward_info
                        patient["consultation_slot"] = slot_str_ay
                        patient["visit_time_slot"] = slot_str_ay
                        patient["symptoms"] = normalize_symptoms([ay_chief.strip()])
                        patient["ayush_profile"] = {
                            "prakriti": ay_prakriti,
                            "agni": ay_agni,
                            "koshtha": ay_koshtha,
                            "diet": ay_diet,
                            "vihara": ay_vihara,
                            "nidana": ay_nidana,
                            "summary": f"Constitutional assessment: {ay_prakriti}. Agni: {ay_agni}."
                        }
                        patient["case_registration_completed"] = True
                        patient["consultation_completed"] = False
                        patient["case_registered_at"] = reg_timestamp_ay
                        
                        patient["consultation"] = {
                            "token": token_num_ay,
                            "case_token_number": token_num_ay,
                            "registered_at": reg_timestamp_ay,
                            "date": date.today().strftime("%Y-%m-%d"),
                            "status": "Waiting",
                            "purpose": ay_chief.strip(),
                            "doctor_id": assigned_ay_doc_id,
                            "assigned_doctor_name": assigned_ay_doc_name,
                            "ward": assigned_ay_ward,
                            "ward_info": assigned_ay_ward_info,
                            "consultation_slot": slot_str_ay,
                            "visit_time_slot": slot_str_ay,
                            "estimated_wait": slot_info_ay["estimated_wait_info"],
                            "hospital_name": chosen_ayush_doc.get("hospital", "All India Institute of Ayurveda (AIIA)"),
                            "pathway": "ayush"
                        }
                        
                        if "timeline" not in patient or not isinstance(patient["timeline"], list):
                            patient["timeline"] = []
                        patient["timeline"] = [ev for ev in patient["timeline"] if ev.get("type") != "Case Registration" or ev.get("date") != date.today().strftime("%Y-%m-%d")]
                        patient["timeline"].insert(0, {
                            "id": new_id("EVT"),
                            "title": "Case Registered",
                            "type": "Case Registration",
                            "date": date.today().strftime("%Y-%m-%d"),
                            "details": f"Token: {token_num_ay} • Doctor: {assigned_ay_doc_name} ({assigned_ay_doc_id}) • Ward: {assigned_ay_ward} • Slot: {slot_str_ay}",
                            "description": f"AYUSH holistic intake completed with Token #{token_num_ay}.",
                            "source": "AYUSH Workspace Intake"
                        })
                        
                        save_patient_record(patient_id, patient, patients)
                        try:
                            start_case(
                                patient_id=patient_id,
                                language=lang,
                                doctor_id=assigned_ay_doc_id,
                                doctor_name=assigned_ay_doc_name,
                                ward=assigned_ay_ward,
                                ward_info=assigned_ay_ward_info,
                                chief_complaint=ay_chief.strip(),
                                token_number=token_num_ay,
                                consultation_slot=slot_str_ay
                            )
                        except Exception:
                            pass
                        
                        sync_patient_evidence_to_backend(patient_id, patient)
                        st.success(f"AYUSH intake successfully saved! Token #{token_num_ay} generated for {assigned_ay_doc_name} ({assigned_ay_ward}) — 30-Min Slot: {slot_str_ay}.")
                        st.session_state.page = "Consultation"
                        st.rerun()


def patient_profile_page(user):
    """
    Patient Profile Page (§11):
    - Default View Mode: displays saved profile data, identity badges, and clinical QR
    - Edit Mode: 'Edit Profile' button toggles editable fields
    - Save Changes: persists directly to patients.json AND updates session user state
    - Cancel: discards changes and returns to View Mode
    - Data persists permanently across page refreshes
    """
    patient_header(user)

    patient_id = user.get("patient_id")
    if not patient_id:
        st.error("Patient ID is missing from your account.")
        return

    # Always fetch latest from source of truth
    patient, patients = get_patient_record(patient_id)
    if patient is None:
        patient = ensure_patient_record(user)
        patients[patient_id] = patient

    lang = get_current_language(user)
    is_editing_key = f"patient_editing_profile_{patient_id}"
    if is_editing_key not in st.session_state:
        st.session_state[is_editing_key] = False

    is_editing = st.session_state[is_editing_key]

    # Mode Toggle Bar
    col_t1, col_t2 = st.columns([3, 1])
    with col_t1:
        st.markdown(f"### {t('nav_profile', lang, 'Patient Profile')}")
    with col_t2:
        if not is_editing:
            if st.button("✏️ Edit Profile", key=f"btn_enter_edit_{patient_id}", type="primary", use_container_width=True):
                st.session_state[is_editing_key] = True
                st.rerun()

    # -------------------------------------------------------------
    # VIEW MODE (Read-only verified view)
    # -------------------------------------------------------------
    if not is_editing:
        p_name = patient.get("name") or user.get("full_name", "Patient")
        p_email = user.get("email", "-")
        p_mobile = patient.get("phone") or user.get("mobile", "-")
        p_dob = patient.get("date_of_birth") or user.get("date_of_birth", "-")
        p_gender = patient.get("gender") or user.get("gender", "-")
        p_blood = patient.get("bloodGroup", "Not recorded")
        
        additional = patient.get("additional", {})
        p_height = additional.get("height", "-")
        p_weight = additional.get("weight", "-")
        p_allergies = additional.get("allergies", "No known allergies")
        p_conditions = additional.get("conditions", "None documented")
        p_emerg_name = additional.get("emergency_contact", "-")
        p_emerg_phone = additional.get("emergency_number", "-")
        p_address = additional.get("address", "-")
        p_hospital = additional.get("preferred_hospital", "District Hospital")

        md_html(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 14px; padding: 22px; margin-bottom: 20px; box-shadow: 0 4px 6px -1px rgba(20, 83, 45, 0.05);">
                <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #DADFDC; padding-bottom: 12px; margin-bottom: 16px; flex-wrap: wrap; gap: 10px;">
                    <div>
                        <div style="font-size: 0.75rem; font-weight: 800; color: #14532D; text-transform: uppercase;">MedPath Verified Clinical Record</div>
                        <h3 style="font-size: 1.45rem; font-weight: 800; color: #111111; margin: 2px 0 0 0;">{p_name}</h3>
                        <div style="font-size: 0.86rem; color: #14532D; font-weight: 600;">Patient ID: <code>{patient_id}</code></div>
                    </div>
                    <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 4px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                        Active Patient Account
                    </span>
                </div>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; font-size: 0.88rem; color: #111111;">
                    <div><b>Email:</b> {p_email}</div>
                    <div><b>Mobile:</b> {p_mobile}</div>
                    <div><b>Date of Birth:</b> {p_dob}</div>
                    <div><b>Gender:</b> {p_gender}</div>
                    <div><b>Blood Group:</b> {p_blood}</div>
                    <div><b>Height / Weight:</b> {p_height} cm / {p_weight} kg</div>
                </div>
            </div>
        """)

        # Cards for Clinical Summary & Contacts
        c_c1, c_c2 = st.columns(2)
        with c_c1:
            md_html(f"""
                <div class="clinical-card" style="height: 100%;">
                    <div class="clinical-card-header">
                        <h4 class="clinical-card-title">
                            {get_icon('shield_check', size=18, color='#14532D')}
                            <span>Clinical Background</span>
                        </h4>
                    </div>
                    <div style="font-size: 0.88rem; color: #111111; line-height: 1.6;">
                        <p><b>Known Allergies:</b> {p_allergies}</p>
                        <p><b>Pre-existing Conditions:</b> {p_conditions}</p>
                        <p><b>Preferred Primary Facility:</b> {p_hospital}</p>
                    </div>
                </div>
            """)
        with c_c2:
            md_html(f"""
                <div class="clinical-card" style="height: 100%;">
                    <div class="clinical-card-header">
                        <h4 class="clinical-card-title">
                            {get_icon('phone', size=18, color='#14532D')}
                            <span>Emergency Contact & Address</span>
                        </h4>
                    </div>
                    <div style="font-size: 0.88rem; color: #111111; line-height: 1.6;">
                        <p><b>Emergency Contact:</b> {p_emerg_name} ({p_emerg_phone})</p>
                        <p><b>Residential Address:</b> {p_address}</p>
                    </div>
                </div>
            """)

        st.write("")

        # QR Code & Photo Row
        col_qr, col_photo = st.columns(2, gap="medium")
        with col_qr:
            qr_img = qrcode.make(patient_id) if qrcode else None
            if qr_img:
                qr_buf = io.BytesIO()
                qr_img.save(qr_buf, format="PNG")
                qr_bytes = qr_buf.getvalue()
                md_html(f"""
                    <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 14px; padding: 18px; text-align: center; margin-bottom: 14px;">
                        <div style="font-size: 0.82rem; font-weight: 800; color: #14532D; text-transform: uppercase;">
                            {get_icon('qr_code', size=18, color='#14532D')} Clinical Access QR Code
                        </div>
                    </div>
                """)
                st.image(qr_bytes, caption=f"MedPath Patient Badge: {patient_id}", width=160)
                st.download_button(
                    label="Download Patient QR Badge",
                    data=qr_bytes,
                    file_name=f"MedPath_QR_{patient_id}.png",
                    mime="image/png",
                    use_container_width=True,
                    key=f"qr_download_btn_{patient_id}"
                )

        with col_photo:
            photo_path = patient.get("profile_image")
            md_html(f"""
                <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 14px; padding: 18px; text-align: center; margin-bottom: 14px;">
                    <div style="font-size: 0.82rem; font-weight: 800; color: #14532D; text-transform: uppercase;">
                        {get_icon('user', size=18, color='#14532D')} Patient Photo
                    </div>
                </div>
            """)
            if photo_path and os.path.exists(photo_path):
                st.image(photo_path, caption=p_name, width=160)
            else:
                initial = p_name[0].upper() if p_name else "P"
                md_html(f"""
                    <div style="width: 110px; height: 110px; border-radius: 50%; background: #14532D; color: #FFFFFF; display: flex; align-items: center; justify-content: center; font-size: 2.5rem; font-weight: 800; margin: 10px auto; border: 3px solid #4E9F63;">
                        {initial}
                    </div>
                """)

    # -------------------------------------------------------------
    # EDIT MODE (Interactive Form)
    # -------------------------------------------------------------
    else:
        st.info("💡 Edit your verified patient details below. Click 'Save Changes' to update your permanent record.")
        additional = patient.get("additional", {})

        with st.form("edit_patient_profile_form"):
            c1, c2 = st.columns(2)
            new_name = c1.text_input("Full Name", value=patient.get("name") or user.get("full_name", ""))
            new_mobile = c2.text_input("Mobile / Contact Number", value=patient.get("phone") or user.get("mobile", ""))

            c3, c4 = st.columns(2)
            new_dob = c3.text_input("Date of Birth (YYYY-MM-DD)", value=str(patient.get("date_of_birth") or user.get("date_of_birth", "1990-01-01")))
            new_gender = c4.selectbox("Gender", ["Male", "Female", "Other"], index=0 if (patient.get("gender") == "Male") else (1 if patient.get("gender") == "Female" else 2))

            c5, c6, c7 = st.columns(3)
            new_blood = c5.text_input("Blood Group", value=patient.get("bloodGroup") or "O+")
            new_height = c6.text_input("Height (cm)", value=str(additional.get("height", "170")))
            new_weight = c7.text_input("Weight (kg)", value=str(additional.get("weight", "68")))

            new_allergies = st.text_input("Known Drug & Food Allergies", value=additional.get("allergies", ""))
            new_conditions = st.text_input("Pre-existing Medical Diagnoses", value=additional.get("conditions", ""))

            ca1, ca2 = st.columns(2)
            new_emerg_name = ca1.text_input("Emergency Contact Name", value=additional.get("emergency_contact", ""))
            new_emerg_phone = ca2.text_input("Emergency Contact Phone", value=additional.get("emergency_number", ""))

            new_address = st.text_area("Residential Address", value=additional.get("address", ""))
            new_hospital = st.text_input("Preferred Hospital / Primary Clinic", value=additional.get("preferred_hospital", "District Hospital"))

            col_sub1, col_sub2 = st.columns(2)
            with col_sub1:
                saved = st.form_submit_button("✓ Save Changes", type="primary", use_container_width=True)
            with col_sub2:
                canceled = st.form_submit_button("Cancel", use_container_width=True)

        if saved:
            patient["name"] = new_name.strip()
            patient["phone"] = new_mobile.strip()
            patient["date_of_birth"] = new_dob.strip()
            patient["gender"] = new_gender
            patient["bloodGroup"] = new_blood.strip()
            patient["additional"] = {
                "height": new_height.strip(),
                "weight": new_weight.strip(),
                "allergies": new_allergies.strip(),
                "conditions": new_conditions.strip(),
                "emergency_contact": new_emerg_name.strip(),
                "emergency_number": new_emerg_phone.strip(),
                "address": new_address.strip(),
                "preferred_hospital": new_hospital.strip()
            }

            # Update session user object
            user["full_name"] = new_name.strip()
            user["mobile"] = new_mobile.strip()
            user["date_of_birth"] = new_dob.strip()
            user["gender"] = new_gender
            st.session_state["user"] = user

            # Save to permanent source of truth in patients.json
            save_patient_record(patient_id, patient, patients)

            # Persist to FastAPI SQLite database
            try:
                uid = user.get("user_id") or user.get("id")
                if uid:
                    update_user_profile(uid, {
                        "full_name": new_name.strip(),
                        "mobile": new_mobile.strip(),
                        "date_of_birth": new_dob.strip(),
                        "gender": new_gender
                    })
            except Exception:
                pass

            st.session_state[is_editing_key] = False
            st.success("Profile Updated Successfully")
            st.rerun()

        if canceled:
            st.session_state[is_editing_key] = False
            st.rerun()
def timeline_page(patient_id, editable=True):

    if not patient_id:
        st.error("No patient selected.")
        return

    patient, patients = get_patient_record(patient_id)

    if patient is None:
        empty_state("Patient record not found.")
        return

    patient.setdefault("timeline", [])
    patient.setdefault("documents", [])

    # ==========================================================
    # SYNC AI TIMELINE FROM LATEST N8N ANALYSIS
    # ==========================================================

    for document in patient["documents"]:

        ai_timeline = document.get(
            "ai_timeline",
            []
        )

        if not isinstance(ai_timeline, list):
            continue

        for ai_event in ai_timeline:

            if not isinstance(ai_event, dict):
                continue

            event_date = ai_event.get(
                "date",
                ""
            )

            event_name = ai_event.get(
                "event",
                "AI-generated medical event"
            )

            evidence = ai_event.get(
                "evidence",
                ""
            )

            # Prevent duplicate AI events
            already_exists = any(
                safe_get(event, "source") == "ai"
                and safe_get(event, "date") == event_date
                and safe_get(event, "description") == event_name
                for event in patient["timeline"]
            )

            if already_exists:
                continue

            patient["timeline"].append({

                "id": new_id("EVT"),

                "type": "AI Clinical Event",

                "date": event_date,

                "description": event_name,

                "evidence": evidence,

                "source": "ai",

                "ai_generated": True,
            })

    # ==========================================================
    # SAVE UPDATED TIMELINE
    # ==========================================================

    save_patient_record(
        patient_id,
        patient,
        patients,
    )

    # ==========================================================
    # PAGE HEADER
    # ==========================================================

    st.markdown(
        '<div class="mp-card"><h4>Healthcare Timeline</h4>',
        unsafe_allow_html=True,
    )

    st.caption(
        "A chronological view of the patient's healthcare journey, "
        "including documented and AI-generated clinical events."
    )

    # ==========================================================
    # ADD MANUAL EVENT
    # ==========================================================

    if editable:

        with st.expander(" Add Event"):

            with st.form(
                f"add_event_form_{patient_id}",
                clear_on_submit=True
            ):

                event_type = st.selectbox(
                    "Event Type",
                    TIMELINE_EVENT_TYPES,
                )

                event_date = st.date_input(
                    "Date",
                    value=date.today(),
                )

                description = st.text_area(
                    "Description",
                    placeholder="Enter event details",
                )

                submitted = st.form_submit_button(
                    "Add to Timeline",
                    type="primary",
                )

                if submitted:

                    if not description.strip():

                        st.warning(
                            "Please enter a description."
                        )

                    else:

                        patient["timeline"].append({

                            "id": new_id("EVT"),

                            "type": event_type,

                            "date": str(event_date),

                            "description": description.strip(),

                            "source": "manual",

                            "ai_generated": False,
                        })

                        save_patient_record(
                            patient_id,
                            patient,
                            patients,
                        )

                        st.success(
                            "Event added to timeline."
                        )

                        st.rerun()

    # ==========================================================
    # DISPLAY TIMELINE
    # ==========================================================

    if patient["timeline"]:
        render_connected_timeline(
            patient["timeline"],
            editable=editable,
            patient_id=patient_id
        )
    else:
        render_empty_state(
            title="No Timeline Records Yet",
            description="Clinical events, doctor consultations, lab results, and patient intake records will automatically connect chronologically here."
        )

    # ==========================================================
    # CLOSE CARD
    # ==========================================================

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )


def find_n8n_value(data, target_key):
    import json
    if isinstance(data, dict):
        if target_key in data:
            value = data.get(target_key)
            if value is not None:
                if isinstance(value, str):
                    if value.strip():
                        return value
                elif value != "":
                    return value
        for value in data.values():
            result = find_n8n_value(value, target_key)
            if result is not None:
                return result
    elif isinstance(data, list):
        for item in data:
            result = find_n8n_value(item, target_key)
            if result is not None:
                return result
    elif isinstance(data, str):
        text = data.strip()
        if not text:
            return None
        try:
            parsed = json.loads(text)
            if parsed != data:
                result = find_n8n_value(parsed, target_key)
                if result is not None:
                    return result
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    return None


def run_n8n_analysis_for_document(patient_id, document, patient, patients):
    """
    Triggers/retries native MedPath AI document reasoning pipeline,
    updates document analysis status, and syncs to Evidence Graph.
    """
    import os
    import json
    import time
    from datetime import datetime
    import api_client

    try:
        from backend.document_engine import process_document_pipeline
    except ImportError:
        try:
            from document_engine import process_document_pipeline
        except ImportError:
            process_document_pipeline = None

    filename = document.get("name", "document.pdf")
    doc_id = document.get("id") or document.get("document_id") or "DOC_UNKNOWN"
    rel_path = document.get("file_path", "")

    possible_paths = [
        rel_path,
        os.path.abspath(rel_path) if rel_path else "",
        os.path.join(UPLOADS_DIR, str(patient_id), filename),
        os.path.join("uploads", str(patient_id), filename),
        os.path.join(DATA_DIR, "uploads", str(patient_id), filename),
        filename
    ]

    actual_file_path = None
    for p in possible_paths:
        if p and os.path.exists(p) and os.path.isfile(p):
            actual_file_path = p
            break

    if not actual_file_path:
        st.error(f" Document file '{filename}' was not found on disk. Please re-upload the document.")
        return False

    try:
        with st.spinner(f" Analysing '{filename}' with MedPath AI Clinical Core..."):
            if process_document_pipeline is not None:
                process_document_pipeline(doc_id, patient_id, actual_file_path)
            else:
                api_client.retry_document_analysis(patient_id, doc_id)
                start_t = time.time()
                while time.time() - start_t < 60:
                    time.sleep(1.0)
                    s_res = api_client.get_document_status(doc_id, patient_id)
                    if s_res.status_code == 200:
                        s_data = s_res.json()
                        if s_data.get("status") in ("COMPLETED", "FAILED"):
                            break

        # Reload updated record from disk
        p_fresh, pts_fresh = get_patient_record(patient_id)
        if p_fresh:
            patient = p_fresh
            patients = pts_fresh
            st.session_state["patients"] = patients
            st.session_state["patient_record"] = patient

        fresh_doc = next((d for d in patient.get("documents", []) if d.get("id") == doc_id), None)
        if fresh_doc and fresh_doc.get("processing_status") == "Completed":
            st.success(f" AI Clinical Analysis for '{filename}' completed and Evidence Graph updated!")
            return True
        elif fresh_doc and fresh_doc.get("error_message"):
            st.error(f" Document analysis failed: {fresh_doc.get('error_message')}")
            return False
        else:
            st.success(f" Document analysis completed.")
            return True

    except Exception as e:
        st.error(f"AI analysis could not be completed: {e}")
        return False


def patient_inputs_page(patient_id=None, editable=True, default_tab=0):
    """
    Comprehensive Patient Inputs Workspace (Req §12, §13, §14, §15, §16, §17, §18, §19, §20, §21, §22):
    Represents everything the patient tells MedPath:
    1. Overview of all collected patient-provided information & unified chronological intake feed
    2. Symptoms (Symptom, Duration, Severity, Description) -> auto-sync to timeline & clinical insights
    3. Reason for Consultation -> auto-sync to chief complaint & timeline
    4. Voice Intake -> record voice, Whisper transcription, display in editable text box, review/edit, confirm & save
    5. Patient Responses & Questionnaires
    6. Uploaded Health Documents & Reports
    """
    import voice_engine
    from data_normalization import map_transcript_to_symptoms

    if not patient_id:
        patient_id = st.session_state.get("selected_patient_id")
    if not patient_id:
        u = current_user()
        if u:
            patient_id = u.get("patient_id")

    if not patient_id:
        st.error("No patient selected.")
        return

    patient, patients = get_patient_record(patient_id)
    if not patient:
        st.error(f"Could not locate patient record for {patient_id}.")
        return

    # Ensure required collections exist
    patient.setdefault("patient_inputs", [])
    patient.setdefault("symptoms", [])
    patient.setdefault("voice_intakes", [])
    patient.setdefault("timeline", [])
    patient.setdefault("documents", [])

    p_name = patient.get("name", "Patient")
    current_lang = get_current_language()

    # Deduplicated helper for logging patient intake events to record and timeline (§15 & §21)
    def record_patient_intake_event(title: str, description: str, input_type: str = "Patient Input", source: str = "Patient Intake"):
        today_str = datetime.now().strftime("%Y-%m-%d")
        display_date = datetime.now().strftime("%d %b %Y")
        clean_desc = description.strip()
        if not clean_desc:
            return

        # 1. Stored in patient record under patient_inputs
        already_in_inputs = any(
            isinstance(pi, dict) and pi.get("description", "").strip().lower() == clean_desc.lower()
            and (pi.get("date") == today_str or pi.get("date") == display_date)
            for pi in patient["patient_inputs"]
        )
        if not already_in_inputs:
            patient["patient_inputs"].append({
                "id": f"inp_{uuid.uuid4().hex[:8]}",
                "type": input_type,
                "title": title,
                "description": clean_desc,
                "date": today_str,
                "timestamp": datetime.now().isoformat(),
                "source": source
            })

        # 2. Added to timeline with deduplication (§15 & §21: Date -> Patient Input -> Description)
        already_in_timeline = any(
            isinstance(ev, dict) and (ev.get("date") == today_str or ev.get("date") == display_date)
            and ev.get("description", "").strip().lower() == clean_desc.lower()
            for ev in patient["timeline"]
        )
        if not already_in_timeline:
            patient["timeline"].append({
                "id": f"evt_{uuid.uuid4().hex[:8]}",
                "type": "Patient Input",
                "title": "Patient Input",
                "description": clean_desc,
                "date": today_str,
                "source": source,
                "ai_generated": False
            })

        save_patient_record(patient_id, patient, patients)

    # Workspace Banner
    md_html(f"""
        <div style="background: linear-gradient(135deg, #20575B 0%, #14532D 100%); padding: 22px 26px; border-radius: 16px; color: #FFFFFF; margin-bottom: 20px; box-shadow: 0 4px 14px rgba(32,87,91,0.15);">
            <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;">
                <div>
                    <h2 style="color: #FFFFFF; font-size: 24px; font-weight: 800; margin: 0 0 6px 0;">Patient Inputs</h2>
                    <p style="color: #AFD5D0; font-size: 14px; margin: 0; font-weight: 500;">
                        Everything the patient tells MedPath — symptoms, reasons for consultation, voice dictations, responses, and health records.
                    </p>
                </div>
                <div style="background: rgba(255,255,255,0.15); padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 700; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.25);">
                    Patient: {p_name} ({patient_id})
                </div>
            </div>
        </div>
    """)

    tabs = st.tabs([
        "📋 Intake Overview",
        "🩺 Symptoms",
        "🎯 Reason for Consultation",
        "🎙️ Voice Intake",
        "📝 Patient Responses",
        "📁 Uploaded Documents & Reports"
    ])
    tab_overview, tab_symptoms, tab_reason, tab_voice, tab_responses, tab_docs = tabs

    with tab_overview:
        st.markdown("#### 📋 Intake Overview & Unified Patient Feed")
        st.caption("A consolidated view of all information provided directly by the patient across visits and consultations.")

        # Top Metric Cards
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            chief_disp = patient.get("chief_complaint") or "Not yet recorded"
            md_html(f"""
                <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 10px; padding: 14px 16px;">
                    <div style="font-size: 0.76rem; font-weight: 800; color: #14532D; text-transform: uppercase;">Reason for Consultation</div>
                    <div style="font-size: 0.95rem; font-weight: 700; color: #111111; margin-top: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{chief_disp}</div>
                </div>
            """)
        with c2:
            sym_count = len(patient.get("symptoms", []))
            md_html(f"""
                <div style="background: #FFFFFF; border: 1.5px solid #0369A1; border-radius: 10px; padding: 14px 16px;">
                    <div style="font-size: 0.76rem; font-weight: 800; color: #0369A1; text-transform: uppercase;">Active Symptoms</div>
                    <div style="font-size: 1.4rem; font-weight: 800; color: #0369A1; margin-top: 2px;">{sym_count}</div>
                </div>
            """)
        with c3:
            voice_count = len(patient.get("voice_intakes", []))
            md_html(f"""
                <div style="background: #FFFFFF; border: 1.5px solid #D97706; border-radius: 10px; padding: 14px 16px;">
                    <div style="font-size: 0.76rem; font-weight: 800; color: #D97706; text-transform: uppercase;">Voice Intakes</div>
                    <div style="font-size: 1.4rem; font-weight: 800; color: #D97706; margin-top: 2px;">{voice_count}</div>
                </div>
            """)
        with c4:
            docs_count = len(patient.get("documents", []))
            md_html(f"""
                <div style="background: #FFFFFF; border: 1.5px solid #64748B; border-radius: 10px; padding: 14px 16px;">
                    <div style="font-size: 0.76rem; font-weight: 800; color: #64748B; text-transform: uppercase;">Uploaded Records</div>
                    <div style="font-size: 1.4rem; font-weight: 800; color: #64748B; margin-top: 2px;">{docs_count}</div>
                </div>
            """)

        st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)
        st.markdown("##### Recent Patient Intake Entries")

        all_inputs = list(patient.get("patient_inputs", []))
        if all_inputs:
            for item in reversed(all_inputs[-15:]):
                i_date = item.get("date", "Recent")
                i_type = item.get("type", "Patient Input")
                i_title = item.get("title", i_type)
                i_desc = item.get("description", "")
                i_src = item.get("source", "Patient Intake")
                md_html(f"""
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-left: 4px solid #14532D; border-radius: 8px; padding: 12px 16px; margin-bottom: 10px; box-shadow: 0 1px 3px rgba(0,0,0,0.04);">
                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                            <span style="font-size: 0.82rem; font-weight: 700; color: #64748B;">{i_date}</span>
                            <span style="background: #DCFCE7; color: #14532D; border: 1px solid #16A34A; border-radius: 4px; padding: 2px 8px; font-size: 0.74rem; font-weight: 700;">{i_type}</span>
                        </div>
                        <div style="font-size: 0.95rem; font-weight: 700; color: #14532D;">{i_title}</div>
                        <div style="font-size: 0.88rem; color: #1E293B; margin-top: 4px; line-height: 1.5;">{i_desc}</div>
                        <div style="font-size: 0.75rem; color: #94A3B8; margin-top: 6px;">Source: {i_src}</div>
                    </div>
                """)
        else:
            render_empty_state("No Patient Inputs Documented Yet", "Symptoms, reason for consultation, voice dictations, and questionnaires entered by the patient will appear chronologically here.")

    with tab_symptoms:
        st.markdown("#### 🩺 Documented Symptoms")
        st.caption("Record and track all symptoms reported by the patient. Added symptoms are automatically added to the patient timeline, clinical insights, and the AI chatbot context.")

        if editable:
            with st.expander("➕ Add New Symptom", expanded=True):
                with st.form(f"add_symptom_form_{patient_id}", clear_on_submit=True):
                    s_name = st.text_input("Symptom Name", placeholder="e.g. Headache, Fatigue, Joint Pain, Persistent Cough")
                    col_dur, col_sev = st.columns(2)
                    with col_dur:
                        s_dur = st.text_input("Duration", placeholder="e.g. 3 weeks, 4 days, 2 months")
                    with col_sev:
                        s_sev = st.selectbox("Severity", ["Mild", "Moderate", "Severe"])
                    s_desc = st.text_area("Description / Characteristics", placeholder="Describe how the symptom feels, what triggers it, or when it worsens...")
                    s_submit = st.form_submit_button("Add Symptom to Record & Timeline", type="primary")

                if s_submit and s_name.strip():
                    name_clean = s_name.strip()
                    dur_clean = s_dur.strip()
                    desc_clean = s_desc.strip()
                    formatted_desc = f"{name_clean} — {dur_clean}" if dur_clean else name_clean
                    if desc_clean:
                        formatted_desc += f". Severity: {s_sev}. {desc_clean}"
                    else:
                        formatted_desc += f". Severity: {s_sev}."

                    # Add to symptoms list if not existing
                    already_sym = any((s.get("name") if isinstance(s, dict) else str(s)).lower() == name_clean.lower() for s in patient["symptoms"])
                    if not already_sym:
                        patient["symptoms"].append({
                            "name": name_clean,
                            "duration": dur_clean,
                            "severity": s_sev,
                            "description": desc_clean,
                            "status": "Active"
                        })

                    # Record input and timeline event (§15 & §21: Date -> Patient Input -> Headache — 3 weeks)
                    record_patient_intake_event(f"Patient Input: {name_clean}", formatted_desc, input_type="Symptom", source="Patient Intake")
                    st.success(f"✓ Symptom '{name_clean}' saved and added to patient timeline!")
                    st.rerun()

        # Display Symptoms Table / Cards
        if patient.get("symptoms"):
            st.markdown("##### Active Symptoms:")
            for s in patient["symptoms"]:
                s_n = s.get("name", str(s)) if isinstance(s, dict) else str(s)
                s_d = s.get("duration", "Not specified") if isinstance(s, dict) else "Not specified"
                s_v = s.get("severity", "Moderate") if isinstance(s, dict) else "Moderate"
                s_c = s.get("description", "") if isinstance(s, dict) else ""
                md_html(f"""
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 12px 16px; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                        <div>
                            <span style="font-size: 1rem; font-weight: 700; color: #14532D;">{s_n}</span>
                            <span style="font-size: 0.84rem; color: #64748B; margin-left: 10px;">Duration: <b>{s_d}</b></span>
                            {f'<div style="font-size: 0.85rem; color: #334155; margin-top: 4px;">{s_c}</div>' if s_c else ''}
                        </div>
                        <span style="background: {'#FEE2E2' if s_v == 'Severe' else ('#FEF3C7' if s_v == 'Moderate' else '#DCFCE7')}; color: {'#991B1B' if s_v == 'Severe' else ('#92400E' if s_v == 'Moderate' else '#166534')}; padding: 3px 10px; border-radius: 12px; font-weight: 700; font-size: 0.78rem;">
                            {s_v}
                        </span>
                    </div>
                """)
        else:
            st.info("No symptoms recorded yet.")

    with tab_reason:
        st.markdown("#### 🎯 Reason for Consultation")
        st.caption("What the patient is consulting the doctor about. Updating this saves directly to the medical record, timeline, and AI clinical context.")

        curr_reason = patient.get("chief_complaint", "")
        if curr_reason:
            st.info(f"**Current Chief Concern:** {curr_reason}")

        if editable:
            with st.form(f"reason_form_{patient_id}", clear_on_submit=False):
                r_text = st.text_area("What are you consulting the doctor about?", value=curr_reason, placeholder="e.g. Headache for 3 weeks and feeling tired...")
                c_rd, c_rg = st.columns(2)
                with c_rd:
                    r_dur = st.text_input("Duration of Concern", placeholder="e.g. 3 weeks, 1 month")
                with c_rg:
                    r_goal = st.text_input("Consultation Goal", placeholder="e.g. Clinical diagnosis, prescription review, test recommendation")
                r_submit = st.form_submit_button("Save Reason for Consultation", type="primary")

            if r_submit and r_text.strip():
                clean_r = r_text.strip()
                patient["chief_complaint"] = clean_r
                reason_desc = f"Reason for Consultation: {clean_r}"
                if r_dur.strip():
                    reason_desc += f" (Duration: {r_dur.strip()})"
                if r_goal.strip():
                    reason_desc += f" (Goal: {r_goal.strip()})"

                record_patient_intake_event("Reason for Consultation", reason_desc, input_type="Reason for Consultation", source="Patient Intake")
                st.success("✓ Reason for consultation saved and added to patient timeline!")
                st.rerun()

    with tab_voice:
        st.markdown("#### 🎙️ Voice Intake & Speech-to-Text")
        st.caption(
            "Speak your symptoms and health updates naturally in English, Tamil, or Hindi. "
            "Speech is accurately transcribed using OpenAI Whisper. "
            "You can review and edit the transcription before confirming and saving to your medical record."
        )

        # Audio Input
        audio_file = st.audio_input("Record Voice Intake", key=f"voice_input_rec_{patient_id}")
        if audio_file is not None:
            raw_audio_bytes = audio_file.read()
            if raw_audio_bytes and raw_audio_bytes != st.session_state.get(f"last_voice_raw_{patient_id}"):
                st.session_state[f"last_voice_raw_{patient_id}"] = raw_audio_bytes
                with st.spinner("Transcribing speech with medical vocabulary..."):
                    transcription = voice_engine.transcribe_speech(raw_audio_bytes, lang=current_lang)
                    if transcription:
                        st.session_state[f"voice_draft_text_{patient_id}"] = transcription
                    else:
                        st.warning("Could not transcribe speech. Please ensure microphone permissions are allowed or type your intake.")

        draft_text = st.session_state.get(f"voice_draft_text_{patient_id}", "")
        if draft_text:
            st.markdown("##### Transcribed Text")
            st.caption("Review and edit the transcription below before saving:")
            edited_text = st.text_area(
                "Transcribed Text (Editable)",
                value=draft_text,
                key=f"voice_edit_box_{patient_id}",
                height=120,
                label_visibility="collapsed"
            )
            col_v1, col_v2 = st.columns([2, 1])
            with col_v1:
                if st.button("✓ Confirm & Save Intake", key=f"voice_save_btn_{patient_id}", type="primary", use_container_width=True):
                    final_txt = edited_text.strip()
                    if final_txt:
                        # Save to voice_intakes
                        patient["voice_intakes"].append({
                            "id": f"vi_{uuid.uuid4().hex[:8]}",
                            "date": datetime.now().strftime("%Y-%m-%d"),
                            "transcript": final_txt,
                            "confirmed": True
                        })
                        # Add to patient inputs & timeline (§15 & §21: Date -> Patient Input -> Voice Intake)
                        record_patient_intake_event("Voice Intake", f"Voice Intake: {final_txt}", input_type="Voice Intake", source="Voice Transcription")
                        
                        # Extract symptoms
                        matched_syms = map_transcript_to_symptoms(final_txt, lang=current_lang)
                        for sym in matched_syms:
                            if not any((s.get("name") if isinstance(s, dict) else str(s)).lower() == sym.lower() for s in patient["symptoms"]):
                                patient["symptoms"].append({
                                    "name": sym,
                                    "severity": "Moderate",
                                    "duration": "Reported via voice",
                                    "status": "Active"
                                })

                        save_patient_record(patient_id, patient, patients)
                        st.session_state.pop(f"voice_draft_text_{patient_id}", None)
                        st.session_state.pop(f"last_voice_raw_{patient_id}", None)
                        st.success("✓ Confirmed voice intake saved to patient record, timeline, and AI clinical context!")
                        st.rerun()
                    else:
                        st.warning("Please record or enter text before confirming.")
            with col_v2:
                if st.button("🔄 Clear / Record Again", key=f"voice_clear_btn_{patient_id}", use_container_width=True):
                    st.session_state.pop(f"voice_draft_text_{patient_id}", None)
                    st.session_state.pop(f"last_voice_raw_{patient_id}", None)
                    st.rerun()

        # Display previous voice intakes
        if patient.get("voice_intakes"):
            st.markdown("---")
            st.markdown("##### Documented Voice Intakes:")
            for vi in reversed(patient["voice_intakes"]):
                v_date = vi.get("date", "Recent") if isinstance(vi, dict) else "Recent"
                v_text = vi.get("transcript", str(vi)) if isinstance(vi, dict) else str(vi)
                md_html(f"""
                    <div style="background: #F8FAFC; border: 1px solid #CBD5E1; border-left: 4px solid #D97706; border-radius: 8px; padding: 12px 16px; margin-bottom: 8px;">
                        <div style="font-size: 0.8rem; font-weight: 700; color: #D97706; margin-bottom: 4px;">{v_date} • Voice Dictation</div>
                        <div style="font-size: 0.9rem; color: #1E293B; line-height: 1.5;">"{v_text}"</div>
                    </div>
                """)

    with tab_responses:
        st.markdown("#### 📝 Patient Questionnaire Responses")
        st.caption("Structured intake responses regarding daily lifestyle, known allergies, and specific questions for your doctor.")

        if editable:
            with st.form(f"patient_responses_form_{patient_id}", clear_on_submit=True):
                q_lifestyle = st.text_area("Lifestyle & Habits", placeholder="Dietary habits, daily routine, physical activity, alcohol/tobacco use...")
                q_allergies = st.text_input("Allergies & Sensitivities", placeholder="Medication allergies, food allergies, environmental sensitivities...")
                q_sleep = st.text_input("Sleep & Energy Quality", placeholder="Sleep duration, fatigue, insomnia, energy levels...")
                q_questions = st.text_area("Questions for the Attending Doctor", placeholder="Specific questions you would like your doctor to address during your consultation...")
                q_submit = st.form_submit_button("Save Responses to Patient Record", type="primary")

            if q_submit:
                resp_parts = []
                if q_lifestyle.strip():
                    resp_parts.append(f"Lifestyle: {q_lifestyle.strip()}")
                if q_allergies.strip():
                    resp_parts.append(f"Allergies: {q_allergies.strip()}")
                    patient["allergies"] = [q_allergies.strip()]
                if q_sleep.strip():
                    resp_parts.append(f"Sleep & Energy: {q_sleep.strip()}")
                if q_questions.strip():
                    resp_parts.append(f"Doctor Questions: {q_questions.strip()}")

                if resp_parts:
                    full_resp = "; ".join(resp_parts)
                    record_patient_intake_event("Patient Responses", full_resp, input_type="Patient Responses", source="Patient Engagement")
                    st.success("✓ Patient responses saved and added to medical record & timeline!")
                    st.rerun()

    with tab_docs:
        render_documents_tab_content(patient_id, patient=patient, patients=patients, editable=editable)


def render_documents_tab_content(patient_id, patient=None, patients=None, editable=True):

    # ==========================================================
    # IMPORTS
    # ==========================================================

    import json
    import os
    from datetime import datetime, date

    # ==========================================================
    # DEFENSIVELY GET PATIENT ID
    # ==========================================================

    if not patient_id:
        patient_id = st.session_state.get(
            "selected_patient_id"
        )

    if not patient_id:
        st.error("Patient ID not found.")
        return

    if patient is None or patients is None:
        patient, patients = get_patient_record(
            patient_id
        )

    if patient is None:
        st.error("Patient record not found.")
        return

    # ==========================================================
    # REQUIRED LISTS
    # ==========================================================

    patient.setdefault(
        "documents",
        []
    )

    patient.setdefault(
        "timeline",
        []
    )

    # ==========================================================
    # HELPER:
    # FIND svghtml / svgtext ANYWHERE IN N8N RESPONSE
    #
    # Handles:
    #   - dictionaries
    #   - lists
    #   - JSON strings
    #   - nested JSON strings
    # ==========================================================

    def find_n8n_value(
        data,
        target_key
    ):

        # ------------------------------------------------------
        # DICTIONARY
        # ------------------------------------------------------

        if isinstance(
            data,
            dict
        ):

            # Direct key
            if target_key in data:

                value = data.get(
                    target_key
                )

                if value is not None:

                    if isinstance(
                        value,
                        str
                    ):

                        if value.strip():

                            return value

                    elif value != "":

                        return value

            # Search all dictionary values
            for value in data.values():

                result = find_n8n_value(
                    value,
                    target_key
                )

                if result is not None:

                    return result

        # ------------------------------------------------------
        # LIST
        # ------------------------------------------------------

        elif isinstance(
            data,
            list
        ):

            for item in data:

                result = find_n8n_value(
                    item,
                    target_key
                )

                if result is not None:

                    return result

        # ------------------------------------------------------
        # STRING
        #
        # n8n can sometimes return:
        #
        # "{\"svghtml\":\"...\",\"svgtext\":\"...\"}"
        # ------------------------------------------------------

        elif isinstance(
            data,
            str
        ):

            text = data.strip()

            if not text:

                return None

            try:

                parsed = json.loads(
                    text
                )

                # Make sure we don't recurse forever
                if parsed != data:

                    result = find_n8n_value(
                        parsed,
                        target_key
                    )

                    if result is not None:

                        return result

            except (
                json.JSONDecodeError,
                TypeError,
                ValueError
            ):

                pass

        return None

    # ==========================================================
    # PAGE HEADER
    # ==========================================================

    st.markdown(
        f'<div class="mp-logo" style="display: flex; align-items: center; gap: 8px;">{get_icon("medpath_brand_mark", size=28)} <span style="font-family: Outfit, sans-serif; font-weight: 800; font-size: 1.3rem; color: #14532D;">MedPath</span></div>',
        unsafe_allow_html=True
    )

    st.markdown(
        "### Medical Documents"
    )

    st.caption(
        "Upload and organize your healthcare documents. "
        "Uploaded documents are processed through the "
        "MedPath AI workflow."
    )

    # ==========================================================
    # UPLOAD DOCUMENT CARD
    # ==========================================================

    st.markdown(
        '<div class="mp-card">'
        '<h4>Upload Medical Document</h4>',
        unsafe_allow_html=True
    )

    if editable:

        uploaded = st.file_uploader(
            "Choose a medical document",
            type=[
                "pdf",
                "jpg",
                "jpeg",
                "png",
                "doc",
                "docx"
            ],
            help=(
                "Supported formats: PDF, JPG, JPEG, "
                "PNG, DOC and DOCX."
            ),
            key=(
                f"medical_document_upload_"
                f"{patient_id}"
            )
        )

        if uploaded is not None:

            st.write(
                f"**Selected file:** {uploaded.name}"
            )

            selected_size_kb = round(
                len(
                    uploaded.getvalue()
                ) / 1024,
                1
            )

            st.caption(
                f"{uploaded.type or 'Unknown file type'} "
                f"• {selected_size_kb} KB"
            )

            # ==================================================
            # UPLOAD BUTTON
            # ==================================================

            if st.button(
                " Upload Document",
                type="primary",
                use_container_width=True,
                key=(
                    f"confirm_document_upload_"
                    f"{patient_id}"
                )
            ):

                st.error(
                    " BUTTON CLICKED"
                )

                # ==================================================
                # DUPLICATE CHECK
                # ==================================================

                duplicate_doc = next(
                    (d for d in patient["documents"] if d.get("name") == uploaded.name),
                    None
                )

                if duplicate_doc:

                    st.warning(
                        f" A document named '{uploaded.name}' is already "
                        "present in this patient's record."
                    )
                    if st.button(f"🔄 Re-analyze '{uploaded.name}' with MedPath AI", key="btn_reanalyze_dup"):
                        if run_n8n_analysis_for_document(patient_id, duplicate_doc, patient, patients):
                            st.rerun()

                else:

                    # ==================================================
                    # DOCUMENT ID & DIRECTORIES
                    # ==================================================

                    document_id = new_id("DOC")

                    patient_upload_dir = os.path.join(
                        UPLOADS_DIR,
                        str(patient_id)
                    )
                    os.makedirs(patient_upload_dir, exist_ok=True)

                    safe_filename = os.path.basename(uploaded.name)
                    file_path = os.path.join(patient_upload_dir, safe_filename)

                    with open(file_path, "wb") as f:
                        f.write(uploaded.getbuffer())

                    relative_file_path = os.path.relpath(file_path, BASE_DIR)
                    file_size_kb = round(os.path.getsize(file_path) / 1024, 1)

                    # Initial document record
                    document = {
                        "id": document_id,
                        "name": safe_filename,
                        "type": uploaded.type or "application/pdf",
                        "size_kb": file_size_kb,
                        "uploadedAt": datetime.now().isoformat(),
                        "file_path": relative_file_path,
                        "status": "Uploaded",
                        "processing_status": "Processing",
                        "analysis_status": "Processing",
                        "analysis": None,
                        "analysis_html": None,
                        "analysis_data": None,
                        "overall_summary": None,
                        "patterns": [],
                        "alerts": [],
                        "missing_data": [],
                        "care_gaps": [],
                        "next_best_test": None,
                        "clinical_notes": None,
                        "evidence_graph": None,
                        "ai_timeline": [],
                        "insights": [],
                        "timeline_events": [],
                        "missing_information": [],
                        "workflow_id": None,
                        "processedAt": None
                    }

                    patient["documents"].append(document)
                    save_patient_record(patient_id, patient, patients)

                    # ==================================================
                    # EXECUTE NATIVE CLINICAL ANALYSIS PIPELINE
                    # ==================================================
                    try:
                        from backend.document_engine import process_document_pipeline
                    except ImportError:
                        try:
                            from document_engine import process_document_pipeline
                        except ImportError:
                            process_document_pipeline = None

                    try:
                        with st.spinner("Analysing document with MedPath AI Clinical Core..."):
                            if process_document_pipeline is not None:
                                process_document_pipeline(document_id, patient_id, file_path)
                            else:
                                api_client.upload_patient_document(patient_id, file_path)

                        # Reload patient data after processing
                        p_fresh, pts_fresh = get_patient_record(patient_id)
                        if p_fresh:
                            patient = p_fresh
                            patients = pts_fresh
                            st.session_state["patients"] = patients
                            st.session_state["patient_record"] = patient

                        fresh_doc = next((d for d in patient.get("documents", []) if d.get("id") == document_id), None)
                        if fresh_doc and fresh_doc.get("processing_status") == "Completed":
                            st.success(f" Medical document '{safe_filename}' uploaded and AI clinical intelligence extracted successfully!")
                        elif fresh_doc and fresh_doc.get("error_message"):
                            st.error(f" Document upload completed, but analysis reported an issue: {fresh_doc.get('error_message')}")
                        else:
                            st.success(f" Medical document '{safe_filename}' uploaded and processed successfully.")

                    except Exception as e:
                        render_friendly_error(
                            title="Document Processing Pipeline Error",
                            message=f"Document '{safe_filename}' was saved safely, but automated AI analysis failed to complete.",
                            technical_details=f"{type(e).__name__}: {str(e)}"
                        )

                    st.rerun()

    # ==========================================================
    # CLOSE UPLOAD CARD
    # ==========================================================

    st.markdown(
        '</div>',
        unsafe_allow_html=True
    )

    # ==========================================================
    # UPLOADED DOCUMENTS
    # ==========================================================

    st.markdown(
        '<div class="mp-card">'
        '<h4>Uploaded Documents</h4>',
        unsafe_allow_html=True
    )

    documents = patient.get(
        "documents",
        []
    )

    if not documents:

        empty_state(
            "No medical documents uploaded yet."
        )

    else:

        st.caption(
            f"{len(documents)} document(s) "
            "in this patient's record."
        )

        # ======================================================
        # NEWEST DOCUMENT FIRST
        # ======================================================

        for index, document in enumerate(
            reversed(documents)
        ):

            name = document.get(
                "name",
                "Unnamed document"
            )

            status = document.get(
                "status",
                "Uploaded"
            )

            processing_status = document.get(
                "processing_status",
                "Waiting for workflow"
            )

            # ==================================================
            # DETERMINE ACTUAL ANALYSIS AVAILABILITY
            # ==================================================

            stored_analysis_html = document.get(
                "analysis_html"
            )

            stored_analysis_text = document.get(
                "analysis"
            )

            actual_analysis_available = bool(
                document.get("overall_summary")
                or document.get("patterns")
                or document.get("alerts")
                or document.get("missing_data")
                or document.get("care_gaps")
                or document.get("next_best_test")
                or document.get("timeline_events")
                or document.get("clinical_notes")
                or document.get("evidence_graph")
            )

            if actual_analysis_available:

                analysis_status = "Completed"

            else:

                analysis_status = document.get(
                    "analysis_status",
                    "Not analyzed"
                )

            uploaded_at = document.get(
                "uploadedAt",
                "-"
            )

            file_type = document.get(
                "type",
                "Unknown"
            )

            size_kb = document.get(
                "size_kb",
                "-"
            )

            # ==================================================
            # DOCUMENT HEADER
            # ==================================================

            st.markdown(
                f"###  {name}"
            )

            st.caption(
                f"{file_type} • {size_kb} KB"
            )

            # ==================================================
            # STATUS COLUMNS
            # ==================================================

            c1, c2, c3, c4 = st.columns([1, 1, 1, 1.2])

            # --------------------------------------------------
            # UPLOAD STATUS
            # --------------------------------------------------

            with c1:

                st.write(
                    "**Upload Status**"
                )

                if status == "Uploaded":

                    st.success(
                        " Uploaded"
                    )

                else:

                    st.info(
                        status
                    )

            # --------------------------------------------------
            # WORKFLOW STATUS
            # --------------------------------------------------

            with c2:

                st.write(
                    "**Processing Status**"
                )

                if processing_status == "Completed":

                    st.success(
                        " Completed"
                    )

                elif processing_status in ("Processing", "ANALYZING", "UPLOADED", "Waiting for workflow"):

                    st.warning(
                        " Analysing…"
                    )

                elif processing_status == "Failed":

                    st.error(
                        " Failed"
                    )

                else:

                    st.info(
                        processing_status
                    )

            # --------------------------------------------------
            # ANALYSIS STATUS
            # --------------------------------------------------

            with c3:

                st.write(
                    "**Analysis**"
                )

                if analysis_status == "Completed":

                    st.success(
                        " Available"
                    )

                elif analysis_status in ("Processing", "ANALYZING"):

                    st.warning(
                        " Analysing…"
                    )

                elif analysis_status == "Failed":

                    st.error(
                        " Failed"
                    )

                else:

                    st.info(
                        " Not analyzed"
                    )

            # --------------------------------------------------
            # ACTION / RETRY BUTTON
            # --------------------------------------------------

            with c4:

                st.write(
                    "**Action**"
                )

                doc_id = document.get("id", f"doc_{index}")

                if actual_analysis_available and processing_status == "Completed":
                    btn_label = "🔄 Re-run Analysis"
                else:
                    btn_label = "🔄 Retry Analysis"

                if st.button(
                    btn_label,
                    key=f"btn_retry_col_{doc_id}_{index}",
                    help="Trigger or retry MedPath AI clinical review for this document"
                ):
                    if run_n8n_analysis_for_document(patient_id, document, patient, patients):
                        st.rerun()

            # ==================================================
            # DOCUMENT DETAILS
            # ==================================================

            with st.expander(
                f"View details — {name}",
                expanded=False
            ):

                st.write(
                    f"**Document ID:** "
                    f"{document.get('id', '-')}"
                )

                st.write(
                    f"**File type:** "
                    f"{file_type}"
                )

                st.write(
                    f"**File size:** "
                    f"{size_kb} KB"
                )

                st.write(
                    f"**Uploaded:** "
                    f"{uploaded_at}"
                )

                st.write(
                    f"**Processing:** "
                    f"{processing_status}"
                )

                st.write(
                    f"**Analysis:** "
                    f"{analysis_status}"
                )

                if document.get("error_message"):
                    st.error(f"**Error Details:** {document.get('error_message')}")

                # ==================================================
                # WORKFLOW STATUS
                # ==================================================

                st.markdown("---")

                st.write(
                    "**MedPath AI Clinical Pipeline**"
                )

                st.write(
                    "1.  Document uploaded & saved"
                )

                if processing_status == "Completed":

                    st.write(
                        "2.  Text extracted via PyMuPDF/OCR"
                    )

                    st.write(
                        "3.  Document classified & structured"
                    )

                    st.write(
                        "4.  Clinical hypotheses generated"
                    )

                    if actual_analysis_available:

                        st.write(
                            "5.  Clinical review available"
                        )

                    else:

                        st.write(
                            "5.  Analysis not available"
                        )

                    st.write(
                        "6.  Evidence Graph updated"
                    )

                else:

                    st.write(
                        "2.  Text extraction"
                    )

                    st.write(
                        "3.  Document classification"
                    )

                    st.write(
                        "4.  Clinical hypotheses generation"
                    )

                    st.write(
                        "5.  Analysis and insights"
                    )

                    st.write(
                        "6.  Evidence Graph integration"
                    )

                st.caption(
                    "Processed by native MedPath AI clinical pipeline."
                )

                st.markdown("---")
                if st.button(
                    "🔄 Run / Retry AI Clinical Analysis Now",
                    key=f"btn_exp_retry_{doc_id}_{index}",
                    type="primary"
                ):
                    if run_n8n_analysis_for_document(patient_id, document, patient, patients):
                        st.rerun()

                # ==================================================
                # MEDPATH STRUCTURED ANALYSIS
                # ==================================================

                if actual_analysis_available:

                    st.markdown("---")
                    st.markdown("## MedPath AI Clinical Review")

                    # ------------------------------------------------------
                    # SYMPTOM SUMMARY (§4)
                    # ------------------------------------------------------
                    doc_analysis = document.get("analysis_data") if isinstance(document.get("analysis_data"), dict) else {}
                    doc_symptoms = document.get("symptoms") or doc_analysis.get("symptoms", [])
                    if not doc_symptoms:
                        doc_symptoms = normalize_symptoms(patient.get("symptoms", []))

                    if doc_symptoms:
                        st.markdown("### 🩺 SYMPTOM SUMMARY")
                        sym_cards_html = []
                        for sym in doc_symptoms:
                            if isinstance(sym, dict):
                                s_name = sym.get("name") or sym.get("symptom") or "Symptom"
                                raw_conf = sym.get("confidence")
                                if raw_conf is not None and str(raw_conf).strip():
                                    try:
                                        conf_num = float(str(raw_conf).replace("%", "").strip())
                                        if 0.0 < conf_num <= 1.0:
                                            conf_str = f"{int(conf_num * 100)}%"
                                        else:
                                            conf_str = f"{int(conf_num)}%"
                                    except Exception:
                                        conf_str = f"{raw_conf}%" if "%" not in str(raw_conf) else str(raw_conf)
                                else:
                                    conf_str = "Documented"

                                raw_sev = str(sym.get("severity", "MODERATE")).upper()
                                if any(k in raw_sev for k in ["HIGH", "SEVERE", "ACUTE"]):
                                    sev_label = "HIGH"
                                    sev_bg = "#FEE2E2"
                                    sev_fg = "#B91C1C"
                                elif any(k in raw_sev for k in ["LOW", "MILD"]):
                                    sev_label = "LOW"
                                    sev_bg = "#DCFCE7"
                                    sev_fg = "#15803D"
                                else:
                                    sev_label = "MEDIUM"
                                    sev_bg = "#FEF3C7"
                                    sev_fg = "#B45309"

                                sym_cards_html.append(f"""
                                    <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-left: 4px solid {sev_fg}; border-radius: 8px; padding: 12px 16px; margin-bottom: 10px;">
                                        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                                            <div>
                                                <div style="font-weight: 800; color: #0F172A; font-size: 1.05rem;">{s_name}</div>
                                                <div style="font-size: 0.84rem; color: #475569; margin-top: 2px;">Confidence: <b>{conf_str}</b></div>
                                            </div>
                                            <span style="background: {sev_bg}; color: {sev_fg}; font-size: 0.78rem; font-weight: 800; padding: 4px 12px; border-radius: 6px; border: 1px solid {sev_fg}40;">
                                                Severity: {sev_label}
                                            </span>
                                        </div>
                                    </div>
                                """)
                        md_html("".join(sym_cards_html))

                    # Render neatly aligned, crisp HTML report if present
                    if document.get("analysis_html"):
                        md_html(document["analysis_html"])

                    # ------------------------------------------------------
                    # OVERALL SUMMARY
                    # ------------------------------------------------------
                    summary = document.get("overall_summary") or doc_analysis.get("overall_summary")

                    if summary:
                        st.markdown("### Overall Summary")
                        st.write(display_value(summary))

                    # ------------------------------------------------------
                    # CLINICAL PATTERNS
                    # ------------------------------------------------------
                    patterns_data = document.get("patterns", [])
                    if not patterns_data and isinstance(document.get("analysis_data"), dict):
                        patterns_data = document["analysis_data"].get("patterns", [])

                    if patterns_data:
                        st.markdown("### Clinical Patterns & Confidence")
                        for i, pattern in enumerate(patterns_data, 1):
                            if not isinstance(pattern, dict):
                                continue

                            name = pattern.get("name", "Clinical pattern")
                            likelihood = pattern.get("likelihood", "Unknown")
                            confidence = pattern.get("confidence")

                            st.markdown(f"**{i}. {name}**")
                            st.write(f"Likelihood: **{likelihood}**")

                            if confidence is not None:
                                try:
                                    conf_val = float(str(confidence).replace("%", "").strip())
                                    st.progress(min(max(conf_val, 0.0), 100.0) / 100.0)
                                    st.caption(f"Evidence confidence: {conf_val:g}%")
                                except Exception:
                                    st.caption(f"Evidence confidence: {confidence}")
                            else:
                                st.caption("Evidence confidence: Not available")

                            evidence = normalize_list(pattern.get("evidence") or pattern.get("supporting_evidence"))
                            if evidence:
                                st.write("**Supporting evidence:**")
                                for item in evidence:
                                    st.write(f"• {item}")

                    # ------------------------------------------------------
                    # ALERTS
                    # ------------------------------------------------------

                    alerts_data = document.get(
                        "alerts",
                        []
                    )

                    if alerts_data:

                        st.markdown("### Alerts")

                        for alert in alerts_data:

                            if isinstance(alert, dict):

                                level = alert.get(
                                    "level",
                                    "Alert"
                                )

                                message = alert.get(
                                    "message",
                                    ""
                                )

                                evidence = alert.get(
                                    "evidence",
                                    ""
                                )

                                st.warning(
                                    f"**{level} — {message}**"
                                )

                                if evidence:

                                    st.caption(
                                        f"Evidence: {evidence}"
                                    )

                    # ------------------------------------------------------
                    # MISSING DATA
                    # ------------------------------------------------------

                    missing_data = document.get(
                        "missing_data",
                        []
                    )

                    if missing_data:

                        st.markdown(
                            "###  Missing Data & Care Gaps"
                        )

                        for item in missing_data:

                            st.write(
                                f"• {item}"
                            )

                    # ------------------------------------------------------
                    # CARE GAPS
                    # ------------------------------------------------------

                    care_gaps = document.get(
                        "care_gaps",
                        []
                    )

                    if care_gaps:

                        st.markdown(
                            "###  Potential Care Gaps"
                        )

                        for item in care_gaps:

                            st.write(
                                f"• {item}"
                            )

                    # ------------------------------------------------------
                    # NEXT BEST TEST
                    # ------------------------------------------------------

                    next_test = document.get(
                        "next_best_test"
                    )

                    if next_test:

                        st.markdown(
                            "###  Next Best Test"
                        )

                        if isinstance(
                            next_test,
                            dict
                        ):

                            st.write(
                                f"**{next_test.get('name', 'Recommended test')}**"
                            )

                            if next_test.get("reason"):

                                st.write(
                                    next_test["reason"]
                                )

                        else:

                            st.write(next_test)

                    # ------------------------------------------------------
                    # TIMELINE
                    # ------------------------------------------------------

                    timeline_data = document.get(
                        "timeline_events",
                        []
                    )

                    if timeline_data:

                        st.markdown(
                            "###  Timeline Overview"
                        )

                        for event in timeline_data:

                            if not isinstance(event, dict):
                                continue

                            st.markdown(
                                f"**{event.get('date', '-')}**"
                            )

                            st.write(
                                event.get(
                                    "event",
                                    ""
                                )
                            )

                            if event.get("evidence"):

                                st.caption(
                                    f"Evidence: {event['evidence']}"
                                )

                    # ------------------------------------------------------
                    # CLINICAL NOTES
                    # ------------------------------------------------------

                    notes = document.get(
                        "clinical_notes"
                    )

                    if notes:

                        st.markdown(
                            "###  Clinical Notes"
                        )

                        st.write(display_value(notes))

                    # ------------------------------------------------------
                    # EVIDENCE GRAPH
                    # ------------------------------------------------------

                    graph = document.get(
                        "evidence_graph"
                    )

                    if graph:

                        st.markdown(
                            "###  Clinical Evidence Graph"
                        )

                        if isinstance(graph, dict):

                            st.write(
                                f"**Evidence nodes:** "
                                f"{graph.get('nodes', 0)}"
                            )

                            st.write(
                                f"**Evidence relationships:** "
                                f"{graph.get('relationships', 0)}"
                            )

                else:

                    st.info(
                        " AI analysis is not available yet."
                    )

            # ==================================================
            # SEPARATOR
            # ==================================================

            if index < len(documents) - 1:

                st.markdown(
                    "---"
                )

    # ==========================================================
    # CLOSE DOCUMENT CARD
    # ==========================================================

    st.markdown(
        '</div>',
        unsafe_allow_html=True
    )

    # ==========================================================
    # AI PROCESSING INFORMATION
    # ==========================================================

    st.markdown(
        '<div class="mp-card">'
        '<h4>AI Processing</h4>',
        unsafe_allow_html=True
    )

    st.write(
        "MedPath sends uploaded medical documents "
        "through the connected AI automation workflow."
    )

    st.write(
        "The workflow analyzes the document and returns "
        "a clinical review. The returned analysis is stored "
        "with the patient's document and displayed in "
        "the document details."
    )

    st.write(
        "The processed information can later be used "
        "for healthcare timeline generation, insights, "
        "and the MedPath AI Assistant."
    )

    st.caption(
        "AI-generated information should be verified by "
        "a healthcare professional."
    )

    st.markdown(
        '</div>',
        unsafe_allow_html=True
    )


def documents_page(patient_id, editable=True):
    """Backward-compatible redirect to the Patient Inputs workspace (§12)."""
    return patient_inputs_page(patient_id, editable=editable, default_tab=5)


def symptoms_medications_appointments_page(patient_id, editable=True):
    patient, patients = get_patient_record(patient_id)

    # Make sure required lists always exist
    patient.setdefault("symptoms", [])
    patient.setdefault("medications", [])
    patient.setdefault("appointments", [])
    patient.setdefault("timeline", [])

    # ==========================================================
    # SYMPTOMS
    # ==========================================================

    st.markdown(
        '<div class="mp-card"><h4>Symptoms</h4>',
        unsafe_allow_html=True
    )

    if editable:
        lang = get_current_language()
        
        # Audio guidance & voice dictation
        v_col1, v_col2 = st.columns([1, 4])
        with v_col1:
            render_audio_narrator_button("What symptoms are you experiencing?", label="Listen", lang=lang)
        
        voice_sym = render_voice_input_widget(
            label="Dictate Symptom / அறிகுறியைப் பேசுங்கள்",
            key=f"voice_sym_input_{patient_id}",
            language=lang,
            placeholder="e.g. Severe headache since yesterday..."
        )

        with st.form("add_symptom_form", clear_on_submit=True):

            c1, c2, c3 = st.columns(3)

            default_s_val = voice_sym.strip() if voice_sym else ""
            name = c1.text_input(
                "Symptom",
                value=default_s_val,
                placeholder="Enter symptom"
            )

            sev_def_idx = 0
            if "severe" in default_s_val.lower() or "தீவிர" in default_s_val.lower():
                sev_def_idx = 2
            elif "moderate" in default_s_val.lower() or "மிதமான" in default_s_val.lower():
                sev_def_idx = 1

            severity = c2.selectbox(
                "Severity",
                ["Mild", "Moderate", "Severe"],
                index=sev_def_idx
            )

            onset = c3.date_input(
                "Onset / Reported Date",
                value=date.today()
            )

            submitted = st.form_submit_button(
                "Add Symptom",
                type="primary"
            )

            if submitted:

                if not name.strip():
                    st.warning("Please enter a symptom.")
                else:

                    patient["symptoms"].append({
                        "id": new_id("SYM"),
                        "name": name.strip(),
                        "severity": severity,
                        "onset": str(onset)
                    })

                    patient["timeline"].append({
                        "id": new_id("EVT"),
                        "type": "Symptom",
                        "date": str(onset),
                        "description": f"{name.strip()} ({severity})"
                    })

                    save_patient_record(
                        patient_id,
                        patient,
                        patients
                    )

                    st.success("Symptom added successfully.")

                    st.rerun()

    if patient["symptoms"]:

        for s in patient["symptoms"]:

            st.write(
                f"- {safe_get(s, 'name', '-')}"
                f" — {safe_get(s, 'severity', '-')}"
                f" (since {safe_get(s, 'onset', '-')})"
            )

    else:

        empty_state(
            "No symptoms recorded yet."
        )

    st.markdown('</div>', unsafe_allow_html=True)

    # ==========================================================
    # MEDICATIONS
    # ==========================================================

    st.markdown(
        '<div class="mp-card"><h4>Medications</h4>',
        unsafe_allow_html=True
    )

    if editable:
        lang = get_current_language()
        
        v_mcol1, v_mcol2 = st.columns([1, 4])
        with v_mcol1:
            render_audio_narrator_button("What medications are you currently taking?", label="Listen", lang=lang)
        
        voice_med = render_voice_input_widget(
            label="Dictate Medication / மருந்தைப் பேசுங்கள்",
            key=f"voice_med_input_{patient_id}",
            language=lang,
            placeholder="e.g. Paracetamol 500 mg twice daily..."
        )

        with st.form(
            "add_medication_form",
            clear_on_submit=True
        ):

            c1, c2, c3 = st.columns(3)

            default_m_val = voice_med.strip() if voice_med else ""
            mname = c1.text_input(
                "Medicine Name",
                value=default_m_val,
                placeholder="Enter medicine name"
            )

            dosage = c2.text_input(
                "Dosage",
                placeholder="Example: 500 mg"
            )

            frequency = c3.text_input(
                "Frequency",
                placeholder="Example: Twice daily"
            )

            submitted = st.form_submit_button(
                "Add Medication",
                type="primary"
            )

            if submitted:

                if not mname.strip():

                    st.warning(
                        "Please enter a medicine name."
                    )

                else:

                    patient["medications"].append({
                        "id": new_id("MED"),
                        "name": mname.strip(),
                        "dosage": dosage.strip(),
                        "frequency": frequency.strip(),
                        "status": "Active"
                    })

                    save_patient_record(
                        patient_id,
                        patient,
                        patients
                    )

                    st.success(
                        "Medication added successfully."
                    )

                    st.rerun()

    if patient["medications"]:

        for m in patient["medications"]:

            st.write(
                f"- {safe_get(m, 'name', '-')}"
                f" — {safe_get(m, 'dosage', '-')}, "
                f"{safe_get(m, 'frequency', '-')}"
                f" ({safe_get(m, 'status', 'Active')})"
            )

    else:

        empty_state(
            "No medications on record."
        )

    st.markdown('</div>', unsafe_allow_html=True)

    # ==========================================================
    # APPOINTMENTS
    # ==========================================================

    st.markdown(
        '<div class="mp-card"><h4>Appointments</h4>',
        unsafe_allow_html=True
    )

    if editable:
        lang = get_current_language()
        
        v_acol1, v_acol2 = st.columns([1, 4])
        with v_acol1:
            render_audio_narrator_button("What is the reason for your consultation?", label="Listen", lang=lang)
            
        voice_apt = render_voice_input_widget(
            label="Dictate Reason / சந்திப்புக் காரணத்தைப் பேசுங்கள்",
            key=f"voice_apt_input_{patient_id}",
            language=lang,
            placeholder="e.g. General checkup and blood pressure review..."
        )

        with st.form(
            "add_appt_form",
            clear_on_submit=True
        ):

            c1, c2 = st.columns(2)

            adate = c1.date_input(
                "Appointment Date",
                value=date.today()
            )

            default_a_val = voice_apt.strip() if voice_apt else ""
            reason = c2.text_input(
                "Reason",
                value=default_a_val,
                placeholder="Example: Follow-up consultation"
            )

            submitted = st.form_submit_button(
                "Add Appointment",
                type="primary"
            )

            if submitted:

                if not reason.strip():

                    st.warning(
                        "Please enter the appointment reason."
                    )

                else:

                    patient["appointments"].append({
                        "id": new_id("APT"),
                        "date": str(adate),
                        "reason": reason.strip(),
                        "status": "Pending"
                    })

                    save_patient_record(
                        patient_id,
                        patient,
                        patients
                    )

                    st.success(
                        "Appointment added successfully."
                    )

                    st.rerun()

    if patient["appointments"]:

        for a in patient["appointments"]:

            st.write(
                f"- {a.get('date', '-')}"
                f" — {a.get('reason', '-')}"
                f" ({a.get('status', 'Pending')})"
            )

    else:

        empty_state(
            "No appointments on record."
        )

    st.markdown('</div>', unsafe_allow_html=True)
#==============================================================
def generate_hypotheses(patient):
    """
    MedPath rule-based analysis engine.

    Uses ONLY information already stored in the patient's record:
    - Symptoms
    - Laboratory results
    - Medications
    - Timeline
    - Appointments
    - Documents

    It does not read/OCR documents and does not invent medical facts.
    """

    if not patient:
        return {
            "hypotheses": [],
            "missing_test": None,
            "summary": "No patient record is available."
        }

    symptoms = normalize_symptoms(patient.get("symptoms", []))
    labs = normalize_labs(patient.get("labs", []))
    medications = normalize_medications(patient.get("medications", []))
    timeline = normalize_timeline(patient.get("timeline", []))
    appointments = patient.get("appointments") or []
    documents = normalize_documents(patient.get("documents", []))

    # ----------------------------------------------------------
    # NORMALIZE DATA
    # ----------------------------------------------------------

    symptom_names = [
        str(s.get("name", "") if isinstance(s, dict) else str(s)).strip().lower()
        for s in symptoms
        if (s.get("name") if isinstance(s, dict) else str(s))
    ]

    lab_map = {}

    for lab in labs:
        test_name = str(
            lab.get("test", "") if isinstance(lab, dict) else str(lab)
        ).strip().lower()

        if test_name:
            lab_map[test_name] = lab

    hypotheses = []
    missing_test = None

    # ----------------------------------------------------------
    # SYMPTOM FLAGS
    # ----------------------------------------------------------

    fatigue = any(
        "fatigue" in s or
        "tired" in s or
        "weakness" in s or
        "weak" in s
        for s in symptom_names
    )

    breathlessness = any(
        "breath" in s or
        "shortness of breath" in s or
        "breathlessness" in s
        for s in symptom_names
    )

    dizziness = any(
        "dizziness" in s or
        "dizzy" in s
        for s in symptom_names
    )

    headache = any(
        "headache" in s or
        "head pain" in s
        for s in symptom_names
    )

    thirst = any(
        "thirst" in s
        for s in symptom_names
    )

    frequent_urination = any(
        "urination" in s or
        "urinating" in s or
        "frequent urine" in s
        for s in symptom_names
    )

    blurred_vision = any(
        "blurred vision" in s or
        "blurry vision" in s or
        "vision" in s
        for s in symptom_names
    )

    # ----------------------------------------------------------
    # ANEMIA-RELATED PATTERN
    # ----------------------------------------------------------

    anemia_evidence = []

    if fatigue:
        anemia_evidence.append("Fatigue recorded")

    if breathlessness:
        anemia_evidence.append(
            "Breathlessness recorded"
        )

    if dizziness:
        anemia_evidence.append(
            "Dizziness recorded"
        )

    hemoglobin = None

    for name, lab in lab_map.items():

        if (
            "hemoglobin" in name
            or name == "hb"
            or name == "haemoglobin"
        ):
            try:
                hemoglobin = float(
                    lab.get("value")
                )
            except (TypeError, ValueError):
                hemoglobin = None

            break

    if hemoglobin is not None:

        anemia_evidence.append(
            f"Hemoglobin {hemoglobin} "
            f"{(lab_map.get(name) or {}).get('unit', '')}".strip()
        )

        if hemoglobin < 12:

            hypotheses.append({
                "condition": "Possible anemia pattern",
                "likelihood": "Medium",
                "evidence": anemia_evidence
            })

        elif fatigue or breathlessness or dizziness:

            hypotheses.append({
                "condition": "Symptoms requiring further evaluation",
                "likelihood": "Low",
                "evidence": anemia_evidence
            })

    elif fatigue and (
        breathlessness or dizziness
    ):

        hypotheses.append({
            "condition": "Possible anemia pattern",
            "likelihood": "Low",
            "evidence": anemia_evidence
        })

        missing_test = (
            "Complete Blood Count (CBC) / Hemoglobin"
        )

    # ----------------------------------------------------------
    # BLOOD-SUGAR-RELATED PATTERN
    # ----------------------------------------------------------

    glucose_evidence = []

    if thirst:
        glucose_evidence.append(
            "Increased thirst recorded"
        )

    if frequent_urination:
        glucose_evidence.append(
            "Frequent urination recorded"
        )

    if blurred_vision:
        glucose_evidence.append(
            "Blurred vision recorded"
        )

    glucose_value = None

    for name, lab in lab_map.items():

        if (
            "glucose" in name
            or "blood sugar" in name
            or "fasting sugar" in name
        ):

            try:
                glucose_value = float(
                    lab.get("value")
                )
            except (TypeError, ValueError):
                glucose_value = None

            if glucose_value is not None:

                glucose_evidence.append(
                    f"{lab.get('test', 'Glucose')} "
                    f"{glucose_value} "
                    f"{lab.get('unit', '')}".strip()
                )

            break

    if (
        len(glucose_evidence) >= 2
        and glucose_value is not None
        and glucose_value >= 100
    ):

        hypotheses.append({
            "condition": "Possible blood glucose abnormality pattern",
            "likelihood": "Medium",
            "evidence": glucose_evidence
        })

    elif len(glucose_evidence) >= 2:

        hypotheses.append({
            "condition": "Symptoms requiring blood glucose evaluation",
            "likelihood": "Low",
            "evidence": glucose_evidence
        })

        if missing_test is None:
            missing_test = "Blood glucose / HbA1c"

    # ----------------------------------------------------------
    # HEADACHE / DIZZINESS PATTERN
    # ----------------------------------------------------------

    if headache and dizziness:

        hypotheses.append({
            "condition": "Headache and dizziness pattern",
            "likelihood": "Low",
            "evidence": [
                "Headache recorded",
                "Dizziness recorded"
            ]
        })

    # ----------------------------------------------------------
    # GENERAL SYMPTOM ANALYSIS
    # ----------------------------------------------------------

    if not hypotheses and symptoms:

        evidence = [
            f"{s.get('name') if isinstance(s, dict) else str(s)} ({(s.get('severity') if isinstance(s, dict) else '') or 'severity not recorded'})"
            for s in symptoms
            if (s.get("name") if isinstance(s, dict) else str(s))
        ]

        hypotheses.append({
            "condition": "Symptoms recorded — further evaluation required",
            "likelihood": "Low",
            "evidence": evidence
        })

    # ----------------------------------------------------------
    # NO MEDICAL DATA
    # ----------------------------------------------------------

    if not symptoms and not labs:

        hypotheses.append({
            "condition": "No clinical pattern identified yet",
            "likelihood": "Low",
            "evidence": [
                "No symptoms or laboratory results recorded"
            ]
        })

    # ----------------------------------------------------------
    # SUMMARY
    # ----------------------------------------------------------

    summary_parts = []

    if symptoms:
        summary_parts.append(
            f"{len(symptoms)} symptom(s)"
        )

    if labs:
        summary_parts.append(
            f"{len(labs)} laboratory result(s)"
        )

    if medications:
        summary_parts.append(
            f"{len(medications)} medication(s)"
        )

    if documents:
        summary_parts.append(
            f"{len(documents)} document(s)"
        )

    if timeline:
        summary_parts.append(
            f"{len(timeline)} timeline event(s)"
        )

    if appointments:
        pending = [
            a for a in appointments
            if str(a.get("status", "")).lower()
            == "pending"
        ]

        if pending:
            summary_parts.append(
                f"{len(pending)} pending appointment(s)"
            )

    if summary_parts:

        summary = (
            "Current patient record contains: "
            + ", ".join(summary_parts)
            + "."
        )

    else:

        summary = (
            "No medical information has been "
            "recorded for this patient yet."
        )

    # ----------------------------------------------------------
    # FINAL RESULT
    # ----------------------------------------------------------

    return {
        "hypotheses": hypotheses,
        "missing_test": missing_test,
        "summary": summary
    }
def insights_page(patient_id):

    patient, _ = get_patient_record(patient_id)

    if patient is None:
        empty_state("Patient record not found.")
        return

    # ==========================================================
    # GET LATEST AI ANALYSIS FROM DOCUMENTS
    # ==========================================================

    documents = patient.get("documents", [])

    analysis_data = None

    for document in reversed(documents):

        if not isinstance(document, dict):
            continue

        data = document.get("analysis_data")

        if isinstance(data, dict) and (
            data.get("overall_summary")
            or data.get("patterns")
            or data.get("alerts")
            or data.get("timeline")
            or data.get("clinical_notes")
            or data.get("evidence_graph")
        ):
            analysis_data = data
            break

    # ==========================================================
    # PAGE HEADER
    # ==========================================================

    st.markdown(
        '<div class="mp-card"><h4>Clinical Insights</h4>',
        unsafe_allow_html=True,
    )

    st.caption(
        "Explainable AI insights generated from the patient's "
        "documented medical evidence."
    )

    if not analysis_data:

        st.info(
            "No AI analysis is available yet. "
            "Upload and process a medical document first."
        )

        st.markdown(
            '<div class="mp-disclaimer">'
            'AI-generated information should be verified by '
            'a healthcare professional.'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            "</div>",
            unsafe_allow_html=True,
        )

        return

    # ==========================================================
    # GET ALL ANALYSIS COMPONENTS
    # ==========================================================

    overall_summary = analysis_data.get(
        "overall_summary",
        "No overall summary available."
    )

    patterns = analysis_data.get(
        "patterns",
        []
    )

    alerts = analysis_data.get(
        "alerts",
        []
    )

    missing_data = analysis_data.get(
        "missing_data",
        []
    )

    care_gaps = analysis_data.get(
        "care_gaps",
        []
    )

    next_test = analysis_data.get(
        "next_best_test"
    )

    timeline = analysis_data.get(
        "timeline",
        []
    )

    clinical_notes = analysis_data.get(
        "clinical_notes",
        ""
    )

    evidence_graph = analysis_data.get(
        "evidence_graph",
        {}
    )

    # ==========================================================
    # OVERALL SUMMARY
    # ==========================================================

    st.markdown("### Overall Summary")

    st.info(
        overall_summary
    )

    render_elevenlabs_listen_button(
        overall_summary,
        key=f"insights_summary_{patient_id}",
        lang=get_current_language(patient),
        label="🔊 Listen to Summary"
    )

    # ==========================================================
    # PATTERN ANALYSIS
    # ==========================================================

    st.markdown(
        "###  Patterns & Observations"
    )

    if patterns:

        for index, pattern in enumerate(
            patterns,
            start=1
        ):

            if not isinstance(
                pattern,
                dict
            ):
                continue

            name = pattern.get(
                "name",
                "Clinical pattern"
            )

            likelihood = pattern.get(
                "likelihood",
                "Not specified"
            )

            confidence = pattern.get(
                "confidence"
            )

            evidence = normalize_list(pattern.get("evidence") or pattern.get("supporting_evidence"))

            st.markdown(f"#### {index}. {name}")
            c1, c2 = st.columns(2)

            with c1:
                st.write(f"**Likelihood:** {likelihood}")

            with c2:
                if confidence is not None:
                    try:
                        confidence_value = float(str(confidence).replace("%", "").strip())
                        st.write(f"**Evidence Confidence:** {confidence_value:g}%")
                        st.progress(min(max(confidence_value, 0.0), 100.0) / 100.0)
                    except (ValueError, TypeError):
                        st.write(f"**Evidence Confidence:** {confidence}%")
                else:
                    st.write("**Evidence Confidence:** Not available")

            if evidence:
                st.markdown("**Clinical Evidence:**")
                for item in evidence:
                    st.markdown(f"- {item}")

            st.markdown("---")

    else:

        st.info(
            "No clinical patterns identified."
        )

    # ==========================================================
    # ALERT SUMMARY
    # ==========================================================

    st.markdown(
        "###  Alert Summary"
    )

    high_count = 0
    medium_count = 0
    low_count = 0

    valid_alerts = []

    if isinstance(
        alerts,
        list
    ):

        for alert in alerts:

            if isinstance(
                alert,
                dict
            ):

                valid_alerts.append(
                    alert
                )

                level = str(
                    alert.get(
                        "level",
                        ""
                    )
                ).lower()

                if level == "high":

                    high_count += 1

                elif level == "medium":

                    medium_count += 1

                elif level == "low":

                    low_count += 1

    c1, c2, c3 = st.columns(3)

    with c1:

        st.metric(
            " High Alerts",
            high_count
        )

    with c2:

        st.metric(
            " Medium Alerts",
            medium_count
        )

    with c3:

        st.metric(
            " Low Alerts",
            low_count
        )

    # ==========================================================
    # ALERT DETAILS
    # ==========================================================

    if valid_alerts:

        for index, alert in enumerate(
            valid_alerts,
            start=1
        ):

            level = str(
                alert.get(
                    "level",
                    "Information"
                )
            )

            message = alert.get(
                "message",
                ""
            )

            evidence = alert.get(
                "evidence",
                ""
            )

            if level.lower() == "high":

                st.error(
                    f" **{level} Alert**\n\n"
                    f"{message}"
                )

            elif level.lower() == "medium":

                st.warning(
                    f" **{level} Alert**\n\n"
                    f"{message}"
                )

            else:

                st.info(
                    f"ℹ **{level} Alert**\n\n"
                    f"{message}"
                )

            if evidence:

                st.caption(
                    f"Evidence: {evidence}"
                )

    else:

        st.success(
            "No active alerts identified."
        )

    # ==========================================================
    # MISSING DATA
    # ==========================================================

    st.markdown(
        "###  Missing Data"
    )

    if missing_data:

        if not isinstance(
            missing_data,
            list
        ):

            missing_data = [
                missing_data
            ]

        for item in missing_data:

            st.markdown(
                f"- {item}"
            )

    else:

        st.success(
            "No important missing data identified."
        )

    # ==========================================================
    # CARE GAPS
    # ==========================================================

    st.markdown(
        "###  Potential Care Gaps"
    )

    if care_gaps:

        if not isinstance(
            care_gaps,
            list
        ):

            care_gaps = [
                care_gaps
            ]

        for gap in care_gaps:

            st.warning(
                f"• {gap}"
            )

    else:

        st.success(
            "No potential care gaps identified."
        )

    # ==========================================================
    # NEXT BEST TEST
    # ==========================================================

    st.markdown(
        "###  Next Best Test"
    )

    if isinstance(
        next_test,
        dict
    ):

        test_name = next_test.get(
            "name",
            "Not specified"
        )

        reason = next_test.get(
            "reason",
            ""
        )

        st.markdown(
            f"**Recommended investigation:** "
            f"{test_name}"
        )

        if reason:

            st.info(
                reason
            )

    elif next_test:

        st.info(
            str(next_test)
        )

    else:

        st.info(
            "No next best test identified."
        )

    # ==========================================================
    # TIMELINE OVERVIEW
    # ==========================================================

    st.markdown(
        "###  Timeline Overview"
    )

    if timeline:

        for event in timeline:

            if not isinstance(
                event,
                dict
            ):
                continue

            event_date = event.get(
                "date",
                ""
            )

            event_name = event.get(
                "event",
                "Medical event"
            )

            evidence = event.get(
                "evidence",
                ""
            )

            st.markdown(
                f"**{event_date}** — "
                f"{event_name}"
            )

            if evidence:

                st.caption(
                    f"Evidence: {evidence}"
                )

    else:

        st.info(
            "No AI-generated timeline events available."
        )

    # ==========================================================
    # CLINICAL NOTES
    # ==========================================================

    st.markdown(
        "###  Clinical Notes"
    )

    if clinical_notes:

        st.info(
            clinical_notes
        )

    else:

        st.info(
            "No clinical notes available."
        )

    # ==========================================================
    # CLINICAL EVIDENCE GRAPH
    # ==========================================================

    st.markdown(
        '<div class="mp-card">'
        '<h4>Clinical Evidence Graph</h4>',
        unsafe_allow_html=True,
    )

    # ----------------------------------------------------------
    # GRAPH COUNTS
    # ----------------------------------------------------------

    graph_nodes = 0
    graph_relationships = 0

    if isinstance(
        evidence_graph,
        dict
    ):

        graph_nodes = evidence_graph.get(
            "nodes",
            0
        )

        graph_relationships = evidence_graph.get(
            "relationships",
            0
        )

    # ----------------------------------------------------------
    # CREATE VISUAL GRAPH
    # ----------------------------------------------------------

    dot = graphviz.Digraph(
        comment="Clinical Evidence Graph"
    )

    dot.attr(
        rankdir="LR"
    )

    dot.attr(
        "node",
        shape="box",
        style="rounded,filled",
        fontname="Arial"
    )

    evidence_index = 0
    pattern_index = 0
    alert_index = 0

    # ----------------------------------------------------------
    # EVIDENCE → PATTERN
    # ----------------------------------------------------------

    for pattern in patterns:

        if not isinstance(
            pattern,
            dict
        ):
            continue

        pattern_name = str(
            pattern.get(
                "name",
                "Clinical Pattern"
            )
        )

        pattern_id = (
            f"pattern_{pattern_index}"
        )

        dot.node(
            pattern_id,
            f" {pattern_name}",
            fillcolor="lightblue"
        )

        pattern_evidence = pattern.get(
            "evidence",
            []
        )

        if not isinstance(
            pattern_evidence,
            list
        ):

            pattern_evidence = [
                pattern_evidence
            ]

        for evidence_item in pattern_evidence:

            evidence_text = str(
                evidence_item
            ).strip()

            if not evidence_text:
                continue

            evidence_id = (
                f"evidence_{evidence_index}"
            )

            dot.node(
                evidence_id,
                f" {evidence_text}",
                fillcolor="lightyellow"
            )

            dot.edge(
                evidence_id,
                pattern_id,
                label="supports"
            )

            evidence_index += 1

        pattern_index += 1

    # ----------------------------------------------------------
    # PATTERN → ALERT
    # ----------------------------------------------------------

    for alert in valid_alerts:

        level = str(
            alert.get(
                "level",
                "Information"
            )
        )

        message = str(
            alert.get(
                "message",
                "Clinical alert"
            )
        )

        alert_id = (
            f"alert_{alert_index}"
        )

        dot.node(
            alert_id,
            f" {level.upper()}\n{message}",
            fillcolor="mistyrose"
        )

        alert_evidence = alert.get(
            "evidence",
            ""
        )

        if alert_evidence:

            alert_evidence_id = (
                f"alert_evidence_{alert_index}"
            )

            dot.node(
                alert_evidence_id,
                f" {alert_evidence}",
                fillcolor="lightyellow"
            )

            dot.edge(
                alert_evidence_id,
                alert_id,
                label="supports"
            )

        alert_index += 1

    # ----------------------------------------------------------
    # DISPLAY GRAPH
    # ----------------------------------------------------------

    if (
        evidence_index > 0
        or pattern_index > 0
        or alert_index > 0
    ):

        st.graphviz_chart(
            dot,
            use_container_width=True
        )

        # ------------------------------------------------------
        # GRAPH METRICS
        # ------------------------------------------------------

        c1, c2 = st.columns(2)

        with c1:

            st.metric(
                "Evidence Nodes",
                (
                    graph_nodes
                    if graph_nodes
                    else evidence_index
                )
            )

        with c2:

            st.metric(
                "Evidence Relationships",
                (
                    graph_relationships
                    if graph_relationships
                    else evidence_index
                )
            )

    else:

        st.info(
            "No evidence relationships are available "
            "in the current analysis."
        )

    st.caption(
        "The graph connects documented clinical evidence "
        "to AI-identified patterns and alerts."
    )

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )

    # ==========================================================
    # DISCLAIMER
    # ==========================================================

    st.markdown(
        '<div class="mp-disclaimer">'
        'AI-generated information is based on documented '
        'patient data and should be reviewed and verified '
        'by a qualified healthcare professional. '
        'It is not a diagnosis.'
        '</div>',
        unsafe_allow_html=True,
    )

    # ==========================================================
    # CLOSE MAIN CARD
    # ==========================================================

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )
def alerts_page(patient_id):

    patient, _ = get_patient_record(patient_id)

    if patient is None:
        empty_state("Patient record not found.")
        return

    # ==========================================================
    # GET LATEST AI ANALYSIS & ALERTS
    # ==========================================================

    documents = patient.get("documents", [])

    alerts = []
    seen_msgs = set()

    for document in reversed(documents):
        d_alerts = []
        if isinstance(document.get("analysis_data"), dict) and document["analysis_data"].get("alerts"):
            d_alerts = document["analysis_data"]["alerts"]
        elif document.get("alerts") and isinstance(document.get("alerts"), list):
            d_alerts = document["alerts"]

        for a in d_alerts:
            msg = a if isinstance(a, str) else (a.get("message") if isinstance(a, dict) else str(a))
            if msg and msg not in seen_msgs:
                seen_msgs.add(msg)
                alerts.append(a)

    if not alerts and patient.get("alerts") and isinstance(patient.get("alerts"), list):
        for a in patient.get("alerts"):
            msg = a if isinstance(a, str) else (a.get("message") if isinstance(a, dict) else str(a))
            if msg and msg not in seen_msgs:
                seen_msgs.add(msg)
                alerts.append(a)

    # ==========================================================
    # PAGE HEADER
    # ==========================================================

    st.markdown(
        f'<div class="mp-card"><h4>Alerts — {patient.get("name", "Patient")} ({patient_id})</h4>',
        unsafe_allow_html=True,
    )

    st.caption(
        "Important clinical findings identified from "
        "the documented patient information."
    )

    if not alerts:

        empty_state(
            "No alerts"
        )

        st.markdown(
            "</div>",
            unsafe_allow_html=True,
        )

        return

    if alerts:

        for index, alert in enumerate(
            alerts,
            start=1
        ):

            # --------------------------------------------------
            # Handle unexpected alert format safely
            # --------------------------------------------------

            if isinstance(alert, str):

                level = "Information"
                message = alert
                evidence = ""

            elif isinstance(alert, dict):

                level = alert.get(
                    "level",
                    "Information"
                )

                message = alert.get(
                    "message",
                    "No alert message available."
                )

                evidence = alert.get(
                    "evidence",
                    ""
                )

            else:

                continue

            # --------------------------------------------------
            # HIGH ALERT
            # --------------------------------------------------

            if str(level).lower() == "high":

                st.error(
                    f" **HIGH ALERT**\n\n"
                    f"{message}"
                )

            # --------------------------------------------------
            # MEDIUM ALERT
            # --------------------------------------------------

            elif str(level).lower() == "medium":

                st.warning(
                    f" **MEDIUM ALERT**\n\n"
                    f"{message}"
                )

            # --------------------------------------------------
            # LOW / INFORMATION
            # --------------------------------------------------

            else:

                st.info(
                    f"ℹ **{level}**\n\n"
                    f"{message}"
                )

            # --------------------------------------------------
            # CLINICAL EVIDENCE
            # --------------------------------------------------

            if evidence:

                with st.expander(
                    f"View supporting evidence — Alert {index}"
                ):
                    if isinstance(evidence, dict):
                        for ek, ev_val in evidence.items():
                            st.markdown(f"**{clean_atomic_name(ek)}**: {ev_val}")
                    elif isinstance(evidence, list):
                        for ev_item in evidence:
                            st.markdown(f"- {str(ev_item)}")
                    else:
                        st.markdown(str(evidence))

            if index < len(alerts):

                st.markdown("---")

    else:

        st.success(
            " No active clinical alerts identified "
            "from the available patient data."
        )

    # ==========================================================
    # ALERT SUMMARY
    # ==========================================================

    st.markdown("---")

    st.markdown(
        "###  Alert Summary"
    )

    high_count = 0
    medium_count = 0
    low_count = 0

    for alert in alerts:

        if not isinstance(alert, dict):
            continue

        level = str(
            alert.get(
                "level",
                ""
            )
        ).lower()

        if level == "high":

            high_count += 1

        elif level == "medium":

            medium_count += 1

        elif level == "low":

            low_count += 1

    c1, c2, c3 = st.columns(3)

    with c1:

        st.metric(
            "High",
            high_count
        )

    with c2:

        st.metric(
            "Medium",
            medium_count
        )

    with c3:

        st.metric(
            "Low",
            low_count
        )

    # ==========================================================
    # DISCLAIMER
    # ==========================================================

    st.markdown(
        '<div class="mp-disclaimer">'
        'Alerts are AI-generated from documented patient '
        'information and are intended to support clinical '
        'review. They are not a diagnosis.'
        '</div>',
        unsafe_allow_html=True,
    )

    # ==========================================================
    # CLOSE CARD
    # ==========================================================

    st.markdown(
        "</div>",
        unsafe_allow_html=True,
    )


# ==============================================================
# CLINICAL EVIDENCE GRAPH FRONTEND COMPONENTS
# ==============================================================

def render_clinical_evidence_dashboard_card(patient_id, patient_record):
    st.markdown('<div class="mp-card"><h4>Clinical Evidence</h4>', unsafe_allow_html=True)
    
    if patient_id and patient_record:
        sync_patient_evidence_to_backend(patient_id, patient_record)
        
    res = get_patient_evidence_graph(patient_id)
    if res.status_code == 200:
        graph_data = res.json()
        nodes = graph_data.get("nodes", [])
        total_nodes = len(nodes)
        symptoms_cnt = len([n for n in nodes if n.get("evidence_type") == "SYMPTOM"])
        labs_cnt = len([n for n in nodes if n.get("evidence_type") == "LAB_RESULT"])
        meds_cnt = len([n for n in nodes if n.get("evidence_type") == "MEDICATION"])
        docs_cnt = len([n for n in nodes if n.get("evidence_type") == "DOCUMENT"])
        
        last_update = nodes[-1].get("created_at", "N/A")[:10] if nodes else "N/A"
        
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Total Nodes", total_nodes)
            st.metric("Symptoms", symptoms_cnt)
        with c2:
            st.metric("Lab Findings", labs_cnt)
            st.metric("Medications", meds_cnt)
        with c3:
            st.metric("Documents", docs_cnt)
            st.caption(f"Last Update: {last_update}")
    else:
        st.write("Evidence node data loading...")

    if st.button("View Evidence Graph", key=f"btn_view_graph_{patient_id}", use_container_width=True):
        st.session_state.page = "Clinical Evidence Graph"
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


def render_clinical_evidence_graph_page(patient_id, patient_record=None, key_prefix: str = ""):
    st.markdown("## Clinical Evidence Graph")

    st.info(
        " **AI Decision Support Notice**: This hierarchical clinical evidence map connects patient diagnoses and hypotheses with supporting, contradicting, and missing atomic findings. "
        "Click any **Diagnosis node** (`[+]`) to expand its evidence branches. Click any node to view detailed clinical provenance and metadata below."
    )

    if not patient_id:
        st.error("No patient selected.")
        return

    pfx = key_prefix if key_prefix else f"ev_graph_{patient_id}"

    if patient_record:
        sync_patient_evidence_to_backend(patient_id, patient_record)

    res = get_patient_evidence_graph(patient_id)
    if res.status_code != 200:
        st.error("Failed to fetch evidence graph from backend API.")
        return

    graph_data = res.json()
    all_nodes = graph_data.get("nodes", [])
    all_edges = graph_data.get("edges", [])

    if not all_nodes:
        empty_state("No evidence nodes found yet for this patient. Upload a document or record symptoms/labs to populate the evidence graph.")
        return

    # Patient name resolution
    patient_name = "Patient"
    if patient_record and isinstance(patient_record, dict):
        patient_name = patient_record.get("name") or "Patient"

    # Metrics Summary Row (preserved)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Total Evidence Nodes", len(all_nodes))
    m2.metric("Symptoms", len([n for n in all_nodes if n.get("evidence_type") == "SYMPTOM"]))
    m3.metric("Lab Results", len([n for n in all_nodes if n.get("evidence_type") == "LAB_RESULT"]))
    m4.metric("Medications", len([n for n in all_nodes if n.get("evidence_type") == "MEDICATION"]))
    m5.metric("Documents", len([n for n in all_nodes if n.get("evidence_type") == "DOCUMENT"]))

    st.write("")

    # Manage State for Interactive Collapsible Graph
    if "expanded_diagnosis_ids" not in st.session_state:
        st.session_state["expanded_diagnosis_ids"] = set()
    if "selected_evidence_node_id" not in st.session_state:
        st.session_state["selected_evidence_node_id"] = None

    node_map = {n["id"]: n for n in all_nodes}
    diagnosis_nodes = [n for n in all_nodes if n.get("evidence_type") == "DIAGNOSIS"]
    diagnosis_ids = {n["id"] for n in diagnosis_nodes}

    # Controls Bar: Expand All / Collapse to High-Level
    col_ctrl1, col_ctrl2, col_ctrl3 = st.columns([1.5, 1.5, 3])
    with col_ctrl1:
        if st.button(" Expand All Diagnoses", key=f"btn_expand_all_{pfx}", use_container_width=True):
            st.session_state["expanded_diagnosis_ids"] = set(diagnosis_ids)
            st.rerun()
    with col_ctrl2:
        if st.button(" Collapse to High-Level", key=f"btn_collapse_all_{pfx}", use_container_width=True):
            st.session_state["expanded_diagnosis_ids"] = set()
            st.rerun()
    with col_ctrl3:
        num_expanded = len(st.session_state["expanded_diagnosis_ids"])
        st.caption(f"Showing **{len(diagnosis_nodes)} Diagnoses** ({num_expanded}/{len(diagnosis_nodes)} expanded). Click a diagnosis node (`[+]`) to toggle its evidence tree.")

    # BUILD DETERMINISTIC HIERARCHICAL GRAPH (Level 0: Patient -> Level 1: Diagnoses -> Level 2: Categories -> Level 3: Evidence -> Level 4: Source Documents)
    expanded_diag_ids = st.session_state["expanded_diagnosis_ids"]
    selected_node_id = st.session_state["selected_evidence_node_id"]

    agraph_nodes = []
    agraph_edges = []
    seen_graph_ids = set()

    def add_agraph_node(n_obj):
        if n_obj.id not in seen_graph_ids:
            seen_graph_ids.add(n_obj.id)
            agraph_nodes.append(n_obj)

    # 1. Level 0: Patient Root Node
    root_id = "node_patient_root"
    is_root_selected = selected_node_id == "patient_root"
    add_agraph_node(Node(
        id=root_id,
        label=f" Patient: {patient_name}\nID: {patient_id}",
        title=f"<b>Patient: {patient_name}</b><br>ID: {patient_id}<br>Total Diagnoses: {len(diagnosis_nodes)}",
        shape="box",
        level=0,
        color={"background": "#FFFFFF" if is_root_selected else "#DADFDC", "border": "#000000" if is_root_selected else "#14532D"},
        font={"color": "#000000", "size": 13, "bold": True, "face": "Outfit, sans-serif"},
        borderWidth=3 if is_root_selected else 2,
        shadow=True
    ))

    # 2. Level 1: Diagnoses
    for d in diagnosis_nodes:
        did = str(d["id"])
        dname = d.get("name", "Diagnosis")
        conf = d.get("confidence", "High")
        conf_str = f"{conf}%" if str(conf).isdigit() else str(conf)
        is_exp = d["id"] in expanded_diag_ids
        exp_badge = "[−]" if is_exp else "[＋]"
        dlabel = f" {dname}\n{conf_str}  {exp_badge}"
        
        is_sel = selected_node_id == d["id"]
        add_agraph_node(Node(
            id=did,
            label=dlabel,
            title=f"<b>{dname}</b><br>Confidence: {conf_str}<br>Click to {'collapse' if is_exp else 'expand evidence'}",
            shape="box",
            level=1,
            color={"background": "#DADFDC" if is_sel else "#FFFFFF", "border": "#14532D" if is_sel else "#14532D"},
            font={"color": "#000000", "size": 12, "bold": True, "face": "Outfit, sans-serif"},
            borderWidth=3 if is_sel else 2,
            shadow=True
        ))

        agraph_edges.append(Edge(
            source=root_id,
            target=did,
            color="#14532D",
            arrows="to",
            smooth={"type": "cubicBezier", "roundness": 0.4}
        ))

        # 3. If Diagnosis is expanded, build Level 2 (Categories), Level 3 (Evidence), Level 4 (Source)
        if is_exp:
            connected_edges = [e for e in all_edges if e["target_node_id"] == d["id"] or e["source_node_id"] == d["id"]]
            
            sup_items = []
            con_items = []
            mis_items = []
            seen_finding_ids = set()

            for e in connected_edges:
                other_id = e["source_node_id"] if e["target_node_id"] == d["id"] else e["target_node_id"]
                if other_id == d["id"] or other_id in seen_finding_ids:
                    continue
                fnode = node_map.get(other_id)
                if not fnode or fnode.get("evidence_type") == "DIAGNOSIS":
                    continue
                
                seen_finding_ids.add(other_id)
                rel = e.get("relationship_type", "SUPPORTS")
                estate = fnode.get("evidence_state", "PRESENT")

                if estate == "NOT_YET_TESTED" or rel == "INDICATES":
                    mis_items.append((fnode, e))
                elif rel == "CONTRADICTS":
                    con_items.append((fnode, e))
                else:
                    sup_items.append((fnode, e))

            branches = [
                ("Supporting", sup_items, "#DADFDC", "#14532D", "#000000", "cat_sup", ""),
                ("Contradicting", con_items, "#FFFFFF", "#14532D", "#000000", "cat_con", ""),
                ("Missing / Needed", mis_items, "#DADFDC", "#14532D", "#000000", "cat_mis", "")
            ]

            for cat_title, findings_list, bg_col, border_col, font_col, prefix, icon in branches:
                if not findings_list:
                    continue
                
                cat_id = f"{prefix}_{d['id']}"
                add_agraph_node(Node(
                    id=cat_id,
                    label=f"{icon} {cat_title}\n({len(findings_list)})",
                    title=f"Category: {cat_title} evidence for {dname}",
                    shape="box",
                    level=2,
                    color={"background": bg_col, "border": border_col},
                    font={"color": font_col, "size": 11, "bold": True, "face": "Arial"},
                    borderWidth=1.5
                ))

                agraph_edges.append(Edge(
                    source=did,
                    target=cat_id,
                    color=border_col,
                    arrows="to",
                    smooth={"type": "cubicBezier"}
                ))

                for fnode, edge_obj in findings_list:
                    fid = str(fnode["id"])
                    fname = fnode.get("name", "Finding")
                    fval = fnode.get("value")
                    funit = fnode.get("unit")
                    ftype = fnode.get("evidence_type", "CLINICAL_NOTE")
                    festate = fnode.get("evidence_state", "PRESENT")
                    fconf = fnode.get("confidence", "High")

                    type_icon = "" if ftype == "LAB_RESULT" else ("" if ftype == "SYMPTOM" else ("" if ftype == "MEDICATION" else ("" if ftype == "TIMELINE_EVENT" else "")))
                    flabel = f"{type_icon} {fname}"
                    if fval and fval not in ("Present", "Documented", "Absent"):
                        flabel += f"\n{fval} {funit or ''}".strip()
                    elif festate == "NOT_YET_TESTED":
                        flabel += "\n(Not Tested)"
                    elif festate == "TESTED_NEGATIVE" or fval == "Absent":
                        flabel += "\n(Negative / Absent)"

                    is_f_sel = selected_node_id == fnode["id"]
                    add_agraph_node(Node(
                        id=fid,
                        label=flabel,
                        title=f"<b>{fname}</b><br>Type: {ftype}<br>State: {festate}<br>Value: {fval or 'N/A'}<br>Confidence: {fconf}",
                        shape="box",
                        level=3,
                        color={"background": "#DADFDC" if is_f_sel else bg_col, "border": "#000000" if is_f_sel else border_col},
                        font={"color": font_col, "size": 11, "face": "Outfit, sans-serif"},
                        borderWidth=2.5 if is_f_sel else 1
                    ))

                    agraph_edges.append(Edge(
                        source=cat_id,
                        target=fid,
                        color=border_col,
                        arrows="to",
                        smooth={"type": "cubicBezier"}
                    ))

                    # Level 4: Source Document
                    doc_name = fnode.get("source_document_name")
                    if doc_name:
                        doc_id = f"doc_{doc_name.replace(' ', '_').lower()}"
                        add_agraph_node(Node(
                            id=doc_id,
                            label=f" {doc_name[:22]}",
                            title=f"Source Document: {doc_name}",
                            shape="box",
                            level=4,
                            color={"background": "#E0F2FE", "border": "#0284C7"},
                            font={"color": "#0369A1", "size": 10, "face": "Arial"},
                            borderWidth=1
                        ))
                        agraph_edges.append(Edge(
                            source=fid,
                            target=doc_id,
                            color="#94A3B8",
                            arrows="to",
                            dashes=True,
                            label="Source"
                        ))

    # Graph Configuration for Deterministic Hierarchical Layout with STABLE VIEWPORT (No Auto-Fit / No Progressive Shrinking)
    graph_config = Config(
        height=660,
        directed=True,
        hierarchical=True,
        physics=False,
        direction="UD",
        sortMethod="directed",
        levelSeparation=120,
        nodeSpacing=180,
        treeSpacing=200,
        blockShifting=False,
        edgeMinimization=False,
        parentCentralization=True,
        improvedLayout=False,
        stabilization=False,
        fit=False,
        autoResize=False,
        interaction={
            "zoomView": True,
            "dragView": True,
            "hover": True,
            "navigationButtons": False,
            "keyboard": False,
            "zoomSpeed": 0.15,
            "minZoom": 0.5,
            "maxZoom": 3.0
        }
    )
    # Fix Config's default '100%px' bug to ensure valid 100% CSS width
    graph_config.width = "100%"

    # Render interactive graph with unique key to prevent StreamlitDuplicateElementId
    clicked_node_id = agraph(nodes=agraph_nodes, edges=agraph_edges, config=graph_config, key=f"agraph_canvas_{patient_id}_{pfx}")

    # Inject Floating Zoom Controls, Viewport Stabilizer, and Click-to-Activate Wheel Handler
    zoom_controls_html = """
    <script>
    (function() {
      const parentDoc = window.parent.document;
      let checkCount = 0;

      function setupZoomControls() {
        checkCount++;
        const iframes = Array.from(parentDoc.querySelectorAll('iframe'));
        const agraphIframe = iframes.find(f => (f.title && f.title.includes('agraph')) || (f.src && f.src.includes('streamlit_agraph')));
        
        if (!agraphIframe) {
          if (checkCount < 60) setTimeout(setupZoomControls, 50);
          return;
        }

        const container = agraphIframe.closest('[data-testid="stCustomComponentV1"]') || agraphIframe.parentElement;
        if (!container) return;

        container.style.position = 'relative';
        container.style.width = '100%';
        agraphIframe.style.width = '100%';

        // Clean up previous elements on re-render to prevent duplicate toolbars
        const oldToolbar = container.querySelector('#graph-zoom-toolbar');
        if (oldToolbar) oldToolbar.remove();
        const oldBadge = container.querySelector('#graph-zoom-status');
        if (oldBadge) oldBadge.remove();

        const toolbar = parentDoc.createElement('div');
        toolbar.id = 'graph-zoom-toolbar';
        toolbar.style.cssText = `
          position: absolute;
          top: 14px;
          right: 18px;
          z-index: 1000;
          display: flex;
          flex-direction: column;
          gap: 4px;
          background: rgba(255, 255, 255, 0.95);
          backdrop-filter: blur(8px);
          border: 1px solid #CBD5E1;
          border-radius: 8px;
          padding: 5px;
          box-shadow: 0 4px 14px rgba(0,0,0,0.12);
          user-select: none;
        `;

        const statusBadge = parentDoc.createElement('div');
        statusBadge.id = 'graph-zoom-status';
        statusBadge.style.cssText = `
          position: absolute;
          top: 14px;
          left: 18px;
          z-index: 999;
          background: rgba(248, 250, 252, 0.92);
          backdrop-filter: blur(6px);
          border: 1px solid #CBD5E1;
          border-radius: 6px;
          padding: 4px 10px;
          font-size: 11px;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          font-weight: 600;
          color: #64748B;
          pointer-events: none;
          transition: all 0.2s ease;
        `;

        let isZoomActive = false;
        const MIN_ZOOM = 0.5;
        const MAX_ZOOM = 3.0;
        const ZOOM_STEP = 0.15;
        let currentZoom = 1.0;

        function updateBadge() {
          const zoomPct = Math.round(currentZoom * 100);
          if (isZoomActive) {
            statusBadge.style.background = '#DADFDC';
            statusBadge.style.borderColor = '#14532D';
            statusBadge.style.color = '#14532D';
            statusBadge.innerText = ` Zoom Mode Active (${zoomPct}%) • Scroll to Zoom • Click outside to lock`;
          } else {
            statusBadge.style.background = '#FFFFFF';
            statusBadge.style.borderColor = '#DADFDC';
            statusBadge.style.color = '#000000';
            statusBadge.innerText = ` Page Scroll (${zoomPct}%) • Click Graph to Zoom`;
          }
        }

        function triggerVisZoom(deltaY) {
          try {
            const innerDoc = agraphIframe.contentDocument || (agraphIframe.contentWindow && agraphIframe.contentWindow.document);
            if (innerDoc) {
              const canvas = innerDoc.querySelector('canvas');
              if (canvas) {
                const rect = canvas.getBoundingClientRect();
                const wheelEvent = new WheelEvent('wheel', {
                  deltaY: deltaY,
                  clientX: rect.left + rect.width / 2,
                  clientY: rect.top + rect.height / 2,
                  bubbles: true,
                  cancelable: true
                });
                canvas.dispatchEvent(wheelEvent);
              }
            }
          } catch(e) {
            console.warn('Vis zoom dispatch error:', e);
          }
        }

        function applyZoomDelta(delta) {
          const targetZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, currentZoom + delta));
          if (targetZoom === currentZoom) return;

          currentZoom = Math.round(targetZoom * 100) / 100;
          triggerVisZoom(delta > 0 ? -120 : 120);
          updateBadge();
        }

        function resetZoom() {
          const stepsNeeded = Math.round((1.0 - currentZoom) / ZOOM_STEP);
          currentZoom = 1.0;

          if (stepsNeeded !== 0) {
            const deltaY = stepsNeeded > 0 ? -120 * Math.abs(stepsNeeded) : 120 * Math.abs(stepsNeeded);
            triggerVisZoom(deltaY);
          }
          updateBadge();
        }

        function createBtn(text, title, onClick, isSmall = false) {
          const btn = parentDoc.createElement('button');
          btn.type = 'button';
          btn.title = title;
          btn.innerText = text;
          btn.style.cssText = `
            width: ${isSmall ? 'auto' : '32px'};
            min-width: ${isSmall ? '48px' : '32px'};
            height: ${isSmall ? '24px' : '32px'};
            border: 1px solid #CBD5E1;
            background: #FFFFFF;
            color: #1E293B;
            border-radius: 5px;
            font-size: ${isSmall ? '11px' : '16px'};
            font-weight: 700;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.15s ease;
            outline: none;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
          `;
          btn.onmouseenter = () => { btn.style.background = '#F1F5F9'; btn.style.borderColor = '#94A3B8'; };
          btn.onmouseleave = () => { btn.style.background = '#FFFFFF'; btn.style.borderColor = '#CBD5E1'; };
          btn.onmousedown = (e) => { e.stopPropagation(); btn.style.transform = 'scale(0.95)'; };
          btn.onmouseup = () => { btn.style.transform = 'scale(1)'; };
          btn.onclick = (e) => {
            e.stopPropagation();
            e.preventDefault();
            onClick();
          };
          return btn;
        }

        const zoomInBtn = createBtn('+', 'Zoom In (+)', () => applyZoomDelta(ZOOM_STEP));
        const zoomOutBtn = createBtn('−', 'Zoom Out (−)', () => applyZoomDelta(-ZOOM_STEP));
        const resetBtn = createBtn('Reset', 'Reset Zoom to Default (100%)', resetZoom, true);

        toolbar.appendChild(zoomInBtn);
        toolbar.appendChild(zoomOutBtn);
        toolbar.appendChild(resetBtn);

        container.appendChild(toolbar);
        container.appendChild(statusBadge);

        // Click-to-activate logic
        container.addEventListener('click', (e) => {
          isZoomActive = true;
          updateBadge();
        }, true);

        parentDoc.addEventListener('click', (e) => {
          if (!container.contains(e.target)) {
            isZoomActive = false;
            updateBadge();
          }
        });

        try {
          const innerDoc = agraphIframe.contentDocument || (agraphIframe.contentWindow && agraphIframe.contentWindow.document);
          if (innerDoc) {
            innerDoc.addEventListener('click', () => {
              isZoomActive = true;
              updateBadge();
            });
          }
        } catch(e) {}

        // Wheel event listener: passive false so preventDefault works when active
        container.addEventListener('wheel', (e) => {
          if (!isZoomActive) {
            // Inactive: allow default page scroll
            return;
          }
          e.preventDefault();
          e.stopPropagation();
          if (e.deltaY < 0) {
            applyZoomDelta(ZOOM_STEP);
          } else if (e.deltaY > 0) {
            applyZoomDelta(-ZOOM_STEP);
          }
        }, { passive: false });

        updateBadge();
      }

      setupZoomControls();
    })();
    </script>
    """
    if hasattr(st, "html"):
        st.html(zoom_controls_html)
    else:
        components.html(zoom_controls_html, height=0)

    # Handle interactive clicks
    if clicked_node_id:
        if clicked_node_id == "node_patient_root":
            st.session_state["selected_evidence_node_id"] = "patient_root"
            st.rerun()
        elif str(clicked_node_id).startswith("cat_"):
            # Clicked a category node
            st.session_state["selected_evidence_node_id"] = clicked_node_id
            st.rerun()
        elif str(clicked_node_id).startswith("doc_"):
            # Clicked a document node
            st.session_state["selected_evidence_node_id"] = clicked_node_id
            st.rerun()
        elif str(clicked_node_id).isdigit():
            clicked_id_int = int(clicked_node_id)
            # Check if clicked node was a diagnosis -> toggle expansion
            if clicked_id_int in diagnosis_ids:
                if clicked_id_int in st.session_state["expanded_diagnosis_ids"]:
                    st.session_state["expanded_diagnosis_ids"].remove(clicked_id_int)
                else:
                    st.session_state["expanded_diagnosis_ids"].add(clicked_id_int)
            st.session_state["selected_evidence_node_id"] = clicked_id_int
            st.rerun()

    # Evidence Detail Panel (outside graph canvas)
    st.markdown("---")
    st.markdown("### Evidence Detail Panel")

    # Build node dropdown options
    dropdown_options = {}
    dropdown_options["[PATIENT] Patient Overview"] = "patient_root"
    for d in diagnosis_nodes:
        dropdown_options[f"[DIAGNOSIS] {d.get('name')} (ID: {d['id']})"] = d["id"]
    for n in all_nodes:
        if n.get("evidence_type") != "DIAGNOSIS":
            dropdown_options[f"[{n.get('evidence_type')}] {n.get('name')} (ID: {n['id']})"] = n["id"]

    default_index = 0
    if st.session_state.get("selected_evidence_node_id"):
        for idx, (lbl, nid_val) in enumerate(dropdown_options.items()):
            if nid_val == st.session_state["selected_evidence_node_id"]:
                default_index = idx
                break

    selected_option = st.selectbox(
        "Select a node to inspect provenance and clinical metadata (or click any node on the graph):",
        list(dropdown_options.keys()),
        index=default_index,
        key=f"sel_node_{pfx}"
    )

    if selected_option:
        sel_id = dropdown_options[selected_option]
        st.session_state["selected_evidence_node_id"] = sel_id

        # Render detail based on selection type
        if sel_id == "patient_root":
            st.markdown(f"####  Patient: {patient_name} ({patient_id})")
            p_c1, p_c2, p_c3 = st.columns(3)
            with p_c1:
                st.write(f"**Total Diagnoses:** {len(diagnosis_nodes)}")
                st.write(f"**Total Clinical Findings:** {len(all_nodes)}")
            with p_c2:
                st.write(f"**Laboratory Results:** {len([n for n in all_nodes if n.get('evidence_type') == 'LAB_RESULT'])}")
                st.write(f"**Symptoms Recorded:** {len([n for n in all_nodes if n.get('evidence_type') == 'SYMPTOM'])}")
            with p_c3:
                st.write(f"**Source Documents:** {len([n for n in all_nodes if n.get('evidence_type') == 'DOCUMENT'])}")
                st.write(f"**Active Relationships:** {len(all_edges)}")

        elif isinstance(sel_id, int):
            det_res = get_evidence_details(patient_id, sel_id)
            if det_res.status_code == 200:
                det = det_res.json()
                n_data = det.get("node", {})
                out_edges = det.get("outgoing_edges", [])
                in_edges = det.get("incoming_edges", [])
                rel_nodes = det.get("related_nodes", [])

                etype = n_data.get("evidence_type", "CLINICAL_NOTE")

                # If selected node is a Diagnosis
                if etype == "DIAGNOSIS":
                    st.markdown(f"####  Diagnosis: {n_data.get('name')}")
                    d_c1, d_c2 = st.columns(2)
                    with d_c1:
                        conf_val = n_data.get("confidence")
                        conf_str = f"{conf_val}%" if str(conf_val).isdigit() else str(conf_val or "High")
                        st.write(f"**Confidence Assessment:** `{conf_str}`")
                        st.write(f"**Clinical Status:** `{n_data.get('value') or 'Active Diagnosis'}`")
                    with d_c2:
                        st.write(f"**Source Document:** {n_data.get('source_document_name') or 'Clinical Evidence Extraction'}")
                        st.write(f"**Verification:** `{n_data.get('verification_status') or 'Pending Review'}`")

                    # Categorized Evidence Breakdown for this Diagnosis
                    connected_rel_nodes = []
                    for e in in_edges + out_edges:
                        other_nid = e["source_node_id"] if e["target_node_id"] == n_data["id"] else e["target_node_id"]
                        item = next((r for r in rel_nodes if r["id"] == other_nid), None)
                        if item and item.get("evidence_type") != "DIAGNOSIS":
                            connected_rel_nodes.append((item, e.get("relationship_type", "SUPPORTS")))

                    sup_list = [item for item, rel in connected_rel_nodes if rel in {"SUPPORTS", "CONFIRMS", "CORROBORATES"} and item.get("evidence_state") != "NOT_YET_TESTED"]
                    con_list = [item for item, rel in connected_rel_nodes if rel == "CONTRADICTS"]
                    mis_list = [item for item, rel in connected_rel_nodes if rel == "INDICATES" or item.get("evidence_state") == "NOT_YET_TESTED"]

                    st.markdown("---")
                    st.markdown("##### Evidence Breakdown for this Diagnosis")
                    b_col1, b_col2, b_col3 = st.columns(3)
                    with b_col1:
                        st.markdown(f"** Supporting ({len(sup_list)})**")
                        if not sup_list:
                            st.caption("None documented")
                        else:
                            for item in sup_list:
                                val_s = f" ({item.get('value')} {item.get('unit') or ''})" if item.get('value') and item.get('value') not in ('Present', 'Documented') else ""
                                st.write(f"- **{item.get('name')}**{val_s} `[{item.get('evidence_type')}]`")

                    with b_col2:
                        st.markdown(f"** Contradicting ({len(con_list)})**")
                        if not con_list:
                            st.caption("None documented")
                        else:
                            for item in con_list:
                                val_s = f" ({item.get('value')})" if item.get('value') else ""
                                st.write(f"- **{item.get('name')}**{val_s} `[{item.get('evidence_type')}]`")

                    with b_col3:
                        st.markdown(f"** Missing / Indicated ({len(mis_list)})**")
                        if not mis_list:
                            st.caption("None documented")
                        else:
                            for item in mis_list:
                                st.write(f"- **{item.get('name')}** `(Not Yet Tested)`")

                else:
                    # Regular atomic evidence finding
                    icon = "" if etype == "LAB_RESULT" else ("" if etype == "SYMPTOM" else ("" if etype == "MEDICATION" else ("" if etype == "TIMELINE_EVENT" else "")))
                    st.markdown(f"#### {icon} Finding: {n_data.get('name')}")
                    c_left, c_right = st.columns(2)

                    with c_left:
                        st.write(f"**Type:** `{etype}`")
                        st.write(f"**Value:** `{n_data.get('value') if n_data.get('value') is not None else 'Not available'}` {n_data.get('unit') or ''}")
                        st.write(f"**Evidence State:** `{n_data.get('evidence_state') or 'PRESENT'}`")
                        st.write(f"**Date:** {n_data.get('date') if n_data.get('date') is not None else 'Document Date'}")

                    with c_right:
                        st.write(f"**Source Document:** {n_data.get('source_document_name') or 'N8N AI Analysis'}")
                        st.write(f"**Confidence:** `{n_data.get('confidence') or 'High'}`")
                        st.write(f"**Verification:** `{n_data.get('verification_status') or 'Confirmed'}`")
                        st.write(f"**Recorded:** {n_data.get('created_at')[:10] if n_data.get('created_at') else 'N/A'}")

                    st.markdown("##### Connected Diagnoses & Relationships")
                    if not out_edges and not in_edges:
                        st.caption("No active graph relationships")
                    else:
                        for edge in out_edges:
                            tgt_item = next((r for r in rel_nodes if r["id"] == edge["target_node_id"]), None)
                            tgt_name = tgt_item.get("name") if tgt_item else f"Node #{edge['target_node_id']}"
                            rel_color = "green" if edge.get("relationship_type") in {"SUPPORTS", "CONFIRMS"} else ("red" if edge.get("relationship_type") == "CONTRADICTS" else "orange")
                            st.markdown(f"- **{n_data.get('name')}** --[:{rel_color}[`{edge.get('relationship_type')}`]]--> **{tgt_name}** (Confidence: {edge.get('confidence', 'High')})")
                        for edge in in_edges:
                            src_item = next((r for r in rel_nodes if r["id"] == edge["source_node_id"]), None)
                            src_name = src_item.get("name") if src_item else f"Node #{edge['source_node_id']}"
                            rel_color = "green" if edge.get("relationship_type") in {"SUPPORTS", "CONFIRMS"} else ("red" if edge.get("relationship_type") == "CONTRADICTS" else "orange")
                            st.markdown(f"- **{src_name}** --[:{rel_color}[`{edge.get('relationship_type')}`]]--> **{n_data.get('name')}** (Confidence: {edge.get('confidence', 'High')})")



def render_clinical_insights_page(patient_id: str, patient_record: dict = None, role: str = "Patient"):
    """
    Unified Clinical Insights Hub (§10 & §11):
    Organized into 5 prominent clinical intelligence sections:
    1. Clinical Evidence Graph (Symptoms, Diagnoses, Tests, Reports, Medications, Consultations, Events)
    2. Medications History (Separated: Previous Medications vs Current Medications)
    3. Patient Journey Insights (Concise summary of patient's longitudinal trajectory)
    4. Clinical Analysis (Meaningful AI diagnostic patterns & hypotheses, moved from Case Workspace)
    5. Clinical Alerts (Sorted High → Medium → Low with risk scores, e.g. High — 87%)
    """
    if not patient_id:
        st.error("No patient selected for Clinical Insights.")
        return

    patients = load_db(PATIENTS_FILE)
    if not patient_record:
        patient_record = patients.get(patient_id, {})

    lang = get_current_language()
    p_name = patient_record.get("name") or "Patient"

    # Subtle 3D Header
    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.6rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('chart', size=26, color='#14532D')}
                    <span>Clinical Insights</span>
                </h2>
                <div style="color: #444444; font-size: 0.88rem; margin-top: 3px;">
                    Longitudinal Clinical Intelligence &bull; Evidence Graph, Medication History, Patient Journey, Clinical Analysis & Prioritized Alerts
                </div>
            </div>
            <div>
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 6px 14px; border-radius: 8px; font-size: 0.84rem; font-weight: 700;">
                    Patient: {p_name} ({patient_id})
                </span>
            </div>
        </div>
    """)

    # 5 Major Structured Clinical Intelligence Tabs (§11)
    tab_graph, tab_meds, tab_journey, tab_analysis, tab_alerts = st.tabs([
        "📊 1. Clinical Evidence Graph",
        "💊 2. Medications History",
        "🧭 3. Patient Journey Insights",
        "🧠 4. Clinical Analysis",
        "⚠️ 5. Alerts (High → Low)"
    ])

    with tab_graph:
        st.markdown("### 📊 Clinical Evidence Graph")
        st.caption("Visual evidence map correlating patient symptoms, lab investigations, clinical conditions, medications, and visits.")
        render_clinical_evidence_graph_page(patient_id, patient_record, key_prefix="insights_eg")

    with tab_meds:
        st.markdown("### 💊 Medication History & Regimens")
        st.caption("Clearly separated Previous Medications (ended/past) vs. Current Medications (active) with dosage and duration.")
        render_medication_history_separated(patient_record, lang=lang)

    with tab_journey:
        st.markdown("### 🧭 Patient Journey Insights")
        st.caption("Concise longitudinal medical journey summary for rapid clinician review without opening every document individually.")
        render_patient_journey_insights(patient_record, role=role, lang=lang)

    with tab_analysis:
        st.markdown("### 🧠 AI Clinical Analysis & Diagnostic Patterns")
        st.caption("Evidence-grounded pattern synthesis, diagnostic hypotheses, and integrative care recommendations.")
        render_structured_ai_summary(patient_record=patient_record, lang=lang)

    with tab_alerts:
        st.markdown("### ⚠️ Clinical Risk Alerts & Safeguards")
        st.caption("Stratified clinical alerts organized strictly by priority (High → Medium → Low) with risk assessment scores.")
        render_clinical_alerts_by_priority(patient_record, lang=lang)



# ==============================================================
# DOCTOR DASHBOARD & CONSULTATION QUEUE
# ==============================================================

def get_doctor_assigned_patients(doctor_user):
    """
    Returns an ordered list of patient records assigned to or registered for this doctor.
    Matches doctor_name, attending_doctor, assigned_doctor, or appointments.
    If no doctor assigned specifically, includes unassigned clinic patients so the doctor can review them.
    Assigns deterministic tokens (TK-001, TK-002, ...) based on registration time.
    """
    all_patients = load_db(PATIENTS_FILE)
    if not isinstance(all_patients, dict):
        return []

    doc_id = str(doctor_user.get("user_id") or doctor_user.get("id") or "").strip().lower()
    doc_name = str(doctor_user.get("full_name") or doctor_user.get("name") or "").strip().lower()
    doc_email = str(doctor_user.get("email") or "").strip().lower()
    valid_doc_keys = {k for k in [doc_id, doc_name, doc_email] if k}

    assigned_list = []
    unassigned_list = []

    for pid, p in all_patients.items():
        if not isinstance(p, dict):
            continue
        p_doc_keys = [
            str(p.get("assigned_doctor") or "").strip().lower(),
            str(p.get("attending_doctor") or "").strip().lower(),
            str(p.get("doctor_name") or "").strip().lower(),
            str(p.get("case_taking_assigned_doctor") or "").strip().lower(),
        ]
        # Check appointments array
        for appt in p.get("appointments", []):
            if isinstance(appt, dict):
                p_doc_keys.append(str(appt.get("doctor_name") or "").strip().lower())
                p_doc_keys.append(str(appt.get("doctor_id") or "").strip().lower())

        is_assigned = any(dk in valid_doc_keys for dk in p_doc_keys if dk)
        
        # Build token number if not already present
        token = p.get("token") or p.get("token_number")
        if not token:
            short_id = pid[-3:] if len(pid) >= 3 else "001"
            token = f"TK-{short_id}"
            p["token"] = token

        # Extract registration / appointment time
        reg_time = p.get("case_registered_at") or p.get("createdAt") or datetime.now().isoformat()
        p["_sort_key"] = reg_time

        if is_assigned:
            assigned_list.append((pid, p))
        else:
            unassigned_list.append((pid, p))

    # Strictly return only patients assigned to or registered for this doctor
    candidate_list = assigned_list

    # Sort deterministically by registration/token time
    candidate_list.sort(key=lambda item: item[1].get("_sort_key", ""))
    return candidate_list


def doctor_dashboard_page(user):
    lang = get_current_language()
    st.markdown(
        f'<div class="mp-logo" style="display: flex; align-items: center; gap: 8px;">{get_icon("medpath_brand_mark", size=28)} <span style="font-family: Outfit, sans-serif; font-weight: 800; font-size: 1.3rem; color: #14532D;">MedPath</span></div>',
        unsafe_allow_html=True,
    )

    doc_name = user.get("full_name") or user.get("name") or "Physician"
    specialization = user.get("specialization") or "General Medicine & Integrative Care"
    hospital = user.get("hospital") or "District Health Centre"

    md_html(f"""
        <div style="background: white; border: 1px solid #C8E5E1; border-radius: 12px; padding: 20px 24px; margin-bottom: 20px;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                <div>
                    <div style="font-size: 22px; font-weight: 800; color: #14532D; font-family: 'Outfit', sans-serif;">
                        Doctor Consultation Dashboard
                    </div>
                    <div style="font-size: 14px; color: #4A6B6C; margin-top: 4px;">
                        Welcome, <b>Dr. {doc_name}</b> | {specialization} • <b>{hospital}</b>
                    </div>
                </div>
                <div style="background: #E8F4F2; color: #14532D; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 700;">
                    {datetime.now().strftime('%A, %d %B %Y')}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    queue_patients = get_doctor_assigned_patients(user)

    # Calculate summary stats from real data
    total_in_queue = len(queue_patients)
    pending_count = sum(1 for _, p in queue_patients if not p.get("consultation_completed"))
    completed_count = sum(1 for _, p in queue_patients if p.get("consultation_completed"))
    high_alerts_count = 0
    for _, p in queue_patients:
        for doc in p.get("documents", []):
            if isinstance(doc, dict) and isinstance(doc.get("analysis_data"), dict):
                for a in doc["analysis_data"].get("alerts", []):
                    if isinstance(a, dict) and str(a.get("level", "")).lower() == "high":
                        high_alerts_count += 1

    # Metric Row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        md_html(f"""
            <div class="mp-metric" style="border-top: 4px solid #14532D;">
                <div style="font-size: 24px; font-weight: 800; color: #14532D;">{total_in_queue}</div>
                <div style="font-size: 12px; color: #64748B; font-weight: 600; text-transform: uppercase;">Patients in Queue</div>
            </div>
            """)
    with c2:
        md_html(f"""
            <div class="mp-metric" style="border-top: 4px solid #D97706;">
                <div style="font-size: 24px; font-weight: 800; color: #D97706;">{pending_count}</div>
                <div style="font-size: 12px; color: #64748B; font-weight: 600; text-transform: uppercase;">Pending Assessment</div>
            </div>
            """)
    with c3:
        md_html(f"""
            <div class="mp-metric" style="border-top: 4px solid #059669;">
                <div style="font-size: 24px; font-weight: 800; color: #059669;">{completed_count}</div>
                <div style="font-size: 12px; color: #64748B; font-weight: 600; text-transform: uppercase;">Completed Today</div>
            </div>
            """)
    with c4:
        md_html(f"""
            <div class="mp-metric" style="border-top: 4px solid #DC2626;">
                <div style="font-size: 24px; font-weight: 800; color: #DC2626;">{high_alerts_count}</div>
                <div style="font-size: 12px; color: #64748B; font-weight: 600; text-transform: uppercase;">Active Alerts</div>
            </div>
            """)

    st.markdown("<br>", unsafe_allow_html=True)

    # Check if a specific patient is selected for Assessment View
    active_pid = st.session_state.get("doctor_active_patient_id")

    if active_pid:
        # Render Full Clinical Assessment Report for Selected Patient
        render_doctor_assessment_report(active_pid, user)
        return

    # ==========================================================
    # CONSULTATION QUEUE VIEW
    # ==========================================================
    st.markdown("###  Today's Patient Consultation Queue")
    st.caption("Patients assigned for consultation, ordered by token registration sequence. Click any patient to open their comprehensive clinical assessment.")

    if not queue_patients:
        render_empty_state(
            title="No Patients in Consultation Queue",
            description="There are currently no patients waiting in your consultation queue. New appointments and registrations will appear here automatically.",
            icon="user"
        )
        return

    for idx, (pid, p) in enumerate(queue_patients, start=1):
        token = p.get("token") or f"TK-{idx:03d}"
        pname = p.get("name", "Unknown Patient")
        age = p.get("age", "N/A")
        gender = p.get("gender", "N/A")
        chief = p.get("chief_complaint") or (p.get("symptoms")[0].get("name") if (p.get("symptoms") and isinstance(p.get("symptoms")[0], dict)) else "General Health Review")
        reg_time = str(p.get("case_registered_at") or p.get("createdAt") or datetime.now().isoformat())[:16].replace("T", " ")
        is_completed = bool(p.get("consultation_completed"))
        has_ayush = bool(p.get("ayush_profile"))

        badge_bg = "#DCFCE7" if is_completed else "#FEF3C7"
        badge_color = "#166534" if is_completed else "#92400E"
        status_text = "Care Plan Signed" if is_completed else "Awaiting Consultation"

        ayush_tag = '<span style="background: #E0E7FF; color: #3730A3; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; margin-left: 6px;">AYUSH Data</span>' if has_ayush else ''

        md_html(f"""
            <div style="background: white; border: 1.5px solid {'#14532D' if not is_completed else '#E2E8F0'}; border-radius: 10px; padding: 16px 20px; margin-bottom: 12px; box-shadow: 0 2px 6px rgba(0,0,0,0.04);">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                    <div style="display: flex; align-items: center; gap: 12px;">
                        <span style="background: #14532D; color: white; font-weight: 800; font-size: 14px; padding: 6px 14px; border-radius: 6px; letter-spacing: 0.5px;">
                            {token}
                        </span>
                        <div>
                            <div style="font-weight: 800; color: #1E293B; font-size: 16px;">
                                {pname} <span style="font-size: 13px; font-weight: 500; color: #64748B;">({age} yrs • {gender})</span> {ayush_tag}
                            </div>
                            <div style="font-size: 13px; color: #475569; margin-top: 2px;">
                                <b>Chief Concern:</b> {chief}
                            </div>
                        </div>
                    </div>
                    <div style="display: flex; align-items: center; gap: 12px;">
                        <div style="text-align: right;">
                            <span style="background: {badge_bg}; color: {badge_color}; font-weight: 700; font-size: 12px; padding: 3px 10px; border-radius: 12px;">
                                {status_text}
                            </span>
                            <div style="font-size: 11px; color: #94A3B8; margin-top: 3px;">Reg: {reg_time}</div>
                        </div>
                    </div>
                </div>
            </div>
            """)

        col_act1, col_act2 = st.columns([4, 1.2])
        with col_act2:
            btn_label = "Review Care Plan" if is_completed else "Start Assessment →"
            if st.button(btn_label, key=f"btn_open_assess_{pid}", type="primary" if not is_completed else "secondary", use_container_width=True):
                st.session_state["doctor_active_patient_id"] = pid
                st.session_state["selected_patient_id"] = pid
                st.rerun()


def render_doctor_assessment_report(patient_id, doctor_user):
    """
    Renders the complete, source-grounded Clinical Assessment Report for a selected patient.
    Includes intake responses, scoped Allopathy/AYUSH dimensions, timeline, documents, evidence graph,
    and the physician Care Plan formulation form.
    """
    patients = load_db(PATIENTS_FILE)
    patient = patients.get(patient_id, {})
    lang = get_current_language()

    # Back Button
    c_back, c_title = st.columns([1.5, 5])
    with c_back:
        if st.button("← Back to Queue", key="btn_back_to_queue", type="secondary", use_container_width=True):
            st.session_state["doctor_active_patient_id"] = None
            st.rerun()
    with c_title:
        st.markdown(f"### Clinical Assessment Report — {patient.get('name', 'Patient')} (`{patient_id}`)")

    # 1. Patient Vitals & Identification Banner
    vitals = patient.get("vitals", {})
    bp = vitals.get("bp", "120/80")
    pulse = vitals.get("pulse", "72")
    temp = vitals.get("temp", "98.6")
    spo2 = vitals.get("spo2", "99")
    blood_grp = patient.get("bloodGroup") or "Not recorded"

    md_html(f"""
        <div style="background: #F8FAFC; border: 1.5px solid #CBD5E1; border-radius: 10px; padding: 16px 20px; margin-bottom: 20px;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
                <div>
                    <div style="font-size: 18px; font-weight: 800; color: #1E293B;">{patient.get('name', 'Patient')}</div>
                    <div style="font-size: 13px; color: #64748B;">Token: <b>{patient.get('token', 'TK-001')}</b> • Age: <b>{patient.get('age', '-')}</b> • Gender: <b>{patient.get('gender', '-')}</b> • Blood: <b>{blood_grp}</b></div>
                </div>
                <div style="display: flex; gap: 14px; flex-wrap: wrap;">
                    <div style="background: white; border: 1px solid #E2E8F0; padding: 6px 12px; border-radius: 6px; text-align: center;">
                        <div style="font-size: 10px; color: #64748B; font-weight: 700;">BP</div>
                        <div style="font-size: 13px; font-weight: 800; color: #14532D;">{bp} mmHg</div>
                    </div>
                    <div style="background: white; border: 1px solid #E2E8F0; padding: 6px 12px; border-radius: 6px; text-align: center;">
                        <div style="font-size: 10px; color: #64748B; font-weight: 700;">PULSE</div>
                        <div style="font-size: 13px; font-weight: 800; color: #14532D;">{pulse} bpm</div>
                    </div>
                    <div style="background: white; border: 1px solid #E2E8F0; padding: 6px 12px; border-radius: 6px; text-align: center;">
                        <div style="font-size: 10px; color: #64748B; font-weight: 700;">TEMP</div>
                        <div style="font-size: 13px; font-weight: 800; color: #14532D;">{temp} °F</div>
                    </div>
                    <div style="background: white; border: 1px solid #E2E8F0; padding: 6px 12px; border-radius: 6px; text-align: center;">
                        <div style="font-size: 10px; color: #64748B; font-weight: 700;">SpO2</div>
                        <div style="font-size: 13px; font-weight: 800; color: #14532D;">{spo2}%</div>
                    </div>
                </div>
            </div>
        </div>
        """)

    # Assessment Tabs for Doctor Review
    tab_intake, tab_ayush, tab_timeline_docs, tab_evidence, tab_care_plan = st.tabs([
        " Intake & History",
        " AYUSH Profile",
        " Timeline & Documents",
        " Evidence Graph",
        " Issue Care Plan",
    ])

    # TAB 1: Intake & History
    with tab_intake:
        st.markdown("#### Clinical Intake & HPI Summary")
        hpi = patient.get("hpi_data", {})
        chief = patient.get("chief_complaint") or hpi.get("chief_complaint") or "General Assessment"
        onset = hpi.get("onset_duration", "Not specified")
        severity = hpi.get("severity", "Moderate")

        c1, c2 = st.columns(2)
        with c1:
            st.write(f"**Chief Complaint:** {chief}")
            st.write(f"**Onset & Duration:** {onset}")
            st.write(f"**Intake Severity:** `{severity}`")
        with c2:
            st.write(f"**Known Allergies:** {patient.get('allergies') or 'None recorded'}")
            st.write(f"**Past Medical History:** {patient.get('medical_history') or 'None'}")
            st.write(f"**Registration Completed By:** {patient.get('case_registered_by_chw') or 'Self / Clinic'}")

        st.markdown("##### Documented Symptoms")
        symptoms = patient.get("symptoms", [])
        if symptoms:
            for s in symptoms:
                s_name = s.get("name") if isinstance(s, dict) else str(s)
                s_sev = f"({s.get('severity')})" if isinstance(s, dict) and s.get("severity") else ""
                s_dur = f"• Duration: {s.get('duration')}" if isinstance(s, dict) and s.get("duration") else ""
                st.markdown(f"- **{s_name}** {s_sev} {s_dur}")
        else:
            st.caption("No individual symptoms tagged.")

        st.markdown("##### Current Medications")
        meds = patient.get("medications", [])
        if isinstance(meds, list) and meds:
            for m in meds:
                if isinstance(m, dict):
                    st.markdown(f"- **{m.get('name')}** — {m.get('dosage', '')} `[{m.get('system', 'allopathy').upper()}]`")
                else:
                    st.markdown(f"- {m}")
        elif isinstance(meds, str) and meds.strip():
            st.write(meds)
        else:
            st.caption("No existing medications on record.")

    # TAB 2: AYUSH Profile
    with tab_ayush:
        ayush = patient.get("ayush_profile", {})
        if ayush:
            st.markdown("#### Traditional AYUSH Assessment Profile")
            render_ayush_assessment_card(ayush, lang=lang)
        else:
            render_empty_state(
                title="No AYUSH Profile Documented",
                description="This patient has not completed a traditional AYUSH Prakriti and Agni assessment yet.",
                icon="document"
            )

    # TAB 3: Timeline & Documents
    with tab_timeline_docs:
        c_tl, c_doc = st.columns(2)
        with c_tl:
            st.markdown("#### Health Timeline")
            timeline = patient.get("timeline", [])
            if timeline:
                for ev in timeline[:8]:
                    e_title = ev.get("title") or ev.get("type") or "Clinical Event"
                    e_date = ev.get("date", "")
                    e_desc = ev.get("details") or ev.get("description", "")
                    md_html(f"""
                        <div style="border-left: 3px solid #14532D; padding-left: 10px; margin-bottom: 10px;">
                            <div style="font-weight: 700; color: #1E293B; font-size: 13px;">{e_title} <span style="color: #64748B; font-size: 11px;">({e_date})</span></div>
                            <div style="font-size: 12px; color: #475569;">{e_desc}</div>
                        </div>
                        """)
            else:
                st.caption("No historical timeline events.")

        with c_doc:
            st.markdown("#### Uploaded Medical Documents")
            docs = patient.get("documents", [])
            if docs:
                for d in docs:
                    if not isinstance(d, dict):
                        continue
                    d_name = d.get("name", "Document")
                    d_type = d.get("type", "Medical Report")
                    d_analysis = d.get("analysis_data") if isinstance(d.get("analysis_data"), dict) else {}
                    d_summary = d.get("overall_summary") or d_analysis.get("overall_summary") or "Processed"
                    md_html(f"""
                        <div style="background: white; border: 1px solid #E2E8F0; border-radius: 6px; padding: 10px 14px; margin-bottom: 8px;">
                            <div style="font-weight: 700; color: #14532D; font-size: 13px;">{d_name} <span style="color: #64748B; font-size: 11px;">({d_type})</span></div>
                            <div style="font-size: 12px; color: #475569; margin-top: 2px;">{d_summary}</div>
                        </div>
                        """)
            else:
                st.caption("No documents uploaded.")

    # TAB 4: Evidence Graph
    with tab_evidence:
        st.markdown("#### Patient Clinical Evidence Graph")
        render_clinical_evidence_graph_page(patient_id, patient, key_prefix="doc_care")

    # TAB 5: Formulate & Issue Care Plan
    with tab_care_plan:
        st.markdown("#### Formulate & Sign Clinical Care Plan")
        st.caption("Assign personalized allopathic and AYUSH prescriptions, order diagnostics, and schedule follow-ups.")

        # Show existing care plan if already issued
        existing_plans = patient.get("care_plans", [])
        if existing_plans:
            st.success(" Care Plan currently active for this patient.")
            with st.expander("📋 View Currently Active Prescribed Care Plan", expanded=False):
                render_prescribed_care_plan_card(existing_plans[0])

        with st.form(f"form_doctor_care_plan_{patient_id}"):
            plan_title = st.text_input("Care Plan Title", value="Integrated Clinical Care Plan")
            
            st.markdown("##### 1. Prescribed Medications (Allopathy & AYUSH)")
            col_med1, col_med2 = st.columns(2)
            with col_med1:
                allopathy_meds_text = st.text_area(
                    "Allopathic Prescriptions (Medicine, Dose, Frequency, Duration)",
                    value="Tab Metformin 500mg - 1 tablet BD after meals\nTab Telmisartan 40mg - 1 tablet OD morning",
                    height=100,
                    help="Enter one prescription per line."
                )
            with col_med2:
                ayush_meds_text = st.text_area(
                    "AYUSH / Herbal Regimens (Formulation, Dosage, Anupana/Timing)",
                    value="Ksheerabala Taila - External application (Abhyanga) OD\nShankha Vati - 2 tabs twice daily after food",
                    height=100,
                    help="Enter traditional formulations, classical oils, or herbs."
                )

            st.markdown("##### 2. Diagnostic Investigations & Tests Ordered")
            labs_ordered_text = st.text_area(
                "Ordered Investigations",
                value="Fast Blood Sugar (FBS) & HbA1c\nSerum Creatinine & eGFR",
                height=80,
                placeholder="e.g. Complete Blood Count, Liver Function Tests, Knee X-Ray..."
            )

            st.markdown("##### 3. Lifestyle, Dietary & Wellness Advice")
            lifestyle_text = st.text_area(
                "Recommendations",
                value="Maintain regular hydration (2-3L water daily).\nAvoid spicy and sour foods during Pitta aggravation.\nGentle walking 20 minutes daily.",
                height=80
            )

            st.markdown("##### 4. Follow-up Consultation Schedule")
            c_f1, c_f2 = st.columns(2)
            follow_up_date = c_f1.date_input("Follow-up Date", value=date.today())
            follow_up_slot = c_f2.selectbox("Consultation Slot", ["10:00 AM - 10:30 AM", "11:30 AM - 12:00 PM", "02:30 PM - 03:00 PM", "04:00 PM - 04:30 PM"])

            sign_submitted = st.form_submit_button(" Sign & Issue Care Plan", type="primary", use_container_width=True)

        if sign_submitted:
            all_prescribed = [m.strip() for m in allopathy_meds_text.split("\n") if m.strip()]
            ayush_prescribed = [m.strip() for m in ayush_meds_text.split("\n") if m.strip()]
            combined_meds = [f"{m} [ALLOPATHY]" for m in all_prescribed] + [f"{m} [AYUSH]" for m in ayush_prescribed]
            
            labs_list = [l.strip() for l in labs_ordered_text.split("\n") if l.strip()]
            life_list = [w.strip() for w in lifestyle_text.split("\n") if w.strip()]

            new_care_plan = {
                "id": f"CP-{uuid.uuid4().hex[:6].upper()}",
                "title": plan_title.strip() or "Clinical Care Plan",
                "doctor_name": doctor_user.get("full_name") or doctor_user.get("name") or "Physician",
                "status": "Active",
                "issued_date": datetime.now().strftime("%Y-%m-%d"),
                "follow_up_date": f"{follow_up_date} ({follow_up_slot})",
                "medications_prescribed": combined_meds,
                "investigations_ordered": labs_list,
                "lifestyle_recommendations": life_list,
                "patient_tasks": [f"Attend scheduled follow-up on {follow_up_date} at {follow_up_slot}"]
            }

            # Save in backend API
            create_care_plan(patient_id, new_care_plan)

            # Update local patient record
            if "care_plans" not in patient or not isinstance(patient["care_plans"], list):
                patient["care_plans"] = []
            patient["care_plans"].insert(0, new_care_plan)
            patient["consultation_completed"] = True
            patient["consultation_completed_at"] = datetime.now().isoformat()
            patient["consultation_doctor"] = doctor_user.get("full_name") or doctor_user.get("name") or "Physician"

            # Add to timeline
            if "timeline" not in patient or not isinstance(patient["timeline"], list):
                patient["timeline"] = []
            patient["timeline"].insert(0, {
                "id": f"EVT-CP-{uuid.uuid4().hex[:6]}",
                "type": "Doctor Consultation",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "title": "Clinical Consultation & Care Plan Issued",
                "description": f"Dr. {new_care_plan['doctor_name']} completed clinical consultation and signed care plan with follow-up scheduled for {follow_up_date}.",
                "source": "doctor"
            })

            patients[patient_id] = patient
            save_db(PATIENTS_FILE, patients)

            st.success(" Care Plan signed and issued successfully! The patient can now view their care plan, prescriptions, and follow-up in their workspace.")
            st.rerun()


# ==============================================================
# DOCTOR PATIENTS PAGE (UNIFIED SEARCH & DIRECTORY)
# ==============================================================

def doctor_patients_page(user):
    lang = get_current_language()
    st.markdown(f"### {t('nav_doctor_patients', lang, 'Patient Directory & Search')}")
    st.caption("Search, filter, and inspect clinical records for all registered patients across Allopathic and AYUSH pathways.")

    all_patients = load_db(PATIENTS_FILE)
    if not all_patients:
        render_empty_state(
            title="No Patients in System",
            description="Patients registered via patient portal or community health workers will appear here.",
            icon="user"
        )
        return

    # Filter Bar
    c_search, c_filter = st.columns([3, 1.5])
    with c_search:
        search_query = st.text_input(" Search Patients by Name, ID, or Phone", placeholder="Type patient name, MP ID, or mobile number...", key="doc_patient_search_query")
    with c_filter:
        system_filter = st.selectbox("Pathway Filter", ["All Patients", "AYUSH Assessment Data", "Allopathy Only", "High Alerts Only"], key="doc_system_filter")

    filtered_patients = {}
    for pid, p in all_patients.items():
        if not isinstance(p, dict):
            continue
        pname = p.get("name", "").lower()
        pphone = p.get("phone", "")
        pchief = str(p.get("chief_complaint", "")).lower()

        # Search match
        matches_search = (not search_query) or (search_query.lower() in pname or search_query.lower() in pid.lower() or search_query in pphone or search_query.lower() in pchief)

        # System match
        matches_system = True
        if system_filter == "AYUSH Assessment Data":
            matches_system = bool(p.get("ayush_profile"))
        elif system_filter == "Allopathy Only":
            matches_system = not bool(p.get("ayush_profile"))
        elif system_filter == "High Alerts Only":
            has_high = False
            for d in p.get("documents", []):
                if isinstance(d, dict) and isinstance(d.get("analysis_data"), dict):
                    for a in d["analysis_data"].get("alerts", []):
                        if isinstance(a, dict) and str(a.get("level", "")).lower() == "high":
                            has_high = True
            matches_system = has_high

        if matches_search and matches_system:
            filtered_patients[pid] = p

    st.markdown(f"**Found {len(filtered_patients)} patient record(s)**")

    for pid, p in filtered_patients.items():
        pname = p.get("name", "Unknown Patient")
        age = p.get("age", "-")
        gender = p.get("gender", "-")
        phone = p.get("phone", "N/A")
        chief = p.get("chief_complaint") or "General Health Record"
        has_ayush = bool(p.get("ayush_profile"))
        is_completed = bool(p.get("consultation_completed"))

        ayush_badge = '<span style="background: #EEF2FF; color: #4338CA; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; margin-left: 8px;">AYUSH Data</span>' if has_ayush else ''
        status_badge = '<span style="background: #DCFCE7; color: #166534; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px;">Consulted</span>' if is_completed else '<span style="background: #FEF3C7; color: #92400E; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px;">Awaiting Review</span>'

        md_html(f"""
            <div style="background: white; border: 1px solid #E2E8F0; border-radius: 10px; padding: 16px 18px; margin-bottom: 12px; box-shadow: 0 1px 4px rgba(0,0,0,0.03);">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                    <div>
                        <div style="font-size: 16px; font-weight: 800; color: #1E293B;">
                            {pname} <span style="font-size: 12px; font-weight: 600; color: #64748B;">({pid})</span> {ayush_badge}
                        </div>
                        <div style="font-size: 13px; color: #475569; margin-top: 3px;">
                            <b>Demographics:</b> {age} yrs • {gender} • Phone: {phone}
                        </div>
                        <div style="font-size: 13px; color: #475569; margin-top: 2px;">
                            <b>Primary Concern:</b> {chief}
                        </div>
                    </div>
                    <div>
                        {status_badge}
                    </div>
                </div>
            </div>
            """)

        col_a1, col_a2, col_a3, col_a4 = st.columns([1.5, 1, 1, 1])
        with col_a1:
            if st.button(" Open Assessment in Dashboard", key=f"btn_open_dash_{pid}", type="primary", use_container_width=True):
                st.session_state["doctor_active_patient_id"] = pid
                st.session_state["selected_patient_id"] = pid
                st.session_state.page = "Dashboard"
                st.rerun()
        with col_a2:
            if st.button(" Timeline", key=f"btn_pat_tl_{pid}", use_container_width=True):
                st.session_state["selected_patient_id"] = pid
                st.session_state.page = "Timeline"
                st.rerun()
        with col_a3:
            if st.button(" Docs", key=f"btn_pat_docs_{pid}", use_container_width=True):
                st.session_state["selected_patient_id"] = pid
                st.session_state.page = "Documents"
                st.rerun()
        with col_a4:
            if st.button(" Graph", key=f"btn_pat_graph_{pid}", use_container_width=True):
                st.session_state["selected_patient_id"] = pid
                st.session_state.page = "Clinical Evidence Graph"
                st.rerun()


# ==============================================================
# DOCTOR PROFILE PAGE (CREDENTIALS & QR CODE)
# ==============================================================

def doctor_profile_page(user):
    lang = get_current_language()
    st.markdown("### Doctor Professional Profile")
    st.caption("Verified clinician identity, medical council registration, OPD availability, and ABHA QR verification badge.")

    doc_name = user.get("full_name") or user.get("name") or "Dr. Physician"
    doc_email = user.get("email") or "doctor@medpath.in"
    doc_phone = user.get("mobile") or user.get("phone") or "+91 98765 43210"
    specialization = user.get("specialization") or "General Medicine & Integrative Ayush Care"
    license_no = user.get("license_number") or "MCI-TN-2024-88492"
    council = user.get("medical_council") or "Tamil Nadu Medical Council / National AYUSH Commission"
    qualifications = user.get("qualifications") or "MBBS, MD (General Medicine), Dip. Ayurveda"
    experience = user.get("experience_years") or "12 Years Clinical Experience"
    hospital = user.get("hospital") or "District General Hospital / Apex Health Centre"
    opd_timings = user.get("opd_timings") or "Monday - Saturday: 09:00 AM - 01:00 PM, 04:00 PM - 07:00 PM"

    # View Mode vs Edit Mode
    if "doctor_profile_edit_mode" not in st.session_state:
        st.session_state["doctor_profile_edit_mode"] = False

    c_hdr1, c_hdr2 = st.columns([4, 1.5])
    with c_hdr2:
        edit_toggle = st.toggle(" Edit Profile Mode", value=st.session_state["doctor_profile_edit_mode"], key="toggle_doc_profile_edit")
        if edit_toggle != st.session_state["doctor_profile_edit_mode"]:
            st.session_state["doctor_profile_edit_mode"] = edit_toggle
            st.rerun()

    if not st.session_state["doctor_profile_edit_mode"]:
        # View Mode with Doctor Card & QR Code
        col_cred, col_qr = st.columns([2.5, 1.5])
        with col_cred:
            md_html(f"""
                <div style="background: white; border: 1.5px solid #14532D; border-radius: 12px; padding: 24px; box-shadow: 0 4px 12px rgba(20,83,45,0.06);">
                    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">
                        <div style="background: #14532D; color: white; width: 48px; height: 48px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 800;">
                            Dr
                        </div>
                        <div>
                            <div style="font-size: 20px; font-weight: 800; color: #1E293B;">Dr. {doc_name}</div>
                            <div style="font-size: 13px; font-weight: 600; color: #14532D;">{specialization}</div>
                        </div>
                    </div>
                    <hr style="border: 0; border-top: 1px solid #E2E8F0; margin: 12px 0;"/>
                    <div style="font-size: 13px; color: #334155; line-height: 1.8;">
                        <div><b>Qualifications:</b> {qualifications}</div>
                        <div><b>Registration / License:</b> <code>{license_no}</code></div>
                        <div><b>Medical Council:</b> {council}</div>
                        <div><b>Experience:</b> {experience}</div>
                        <div><b>Hospital / Clinic:</b> {hospital}</div>
                        <div><b>OPD Timings:</b> {opd_timings}</div>
                        <div><b>Email:</b> {doc_email} • <b>Phone:</b> {doc_phone}</div>
                    </div>
                </div>
                """)

        with col_qr:
            md_html(f"""
                <div style="background: #F8FAFC; border: 1.5px solid #CBD5E1; border-radius: 12px; padding: 20px; text-align: center;">
                    <div style="font-size: 14px; font-weight: 800; color: #14532D; margin-bottom: 8px;">
                        ABDM Provider QR
                    </div>
                    <div style="font-size: 11px; color: #64748B; margin-bottom: 14px;">
                        Scan for clinician credentials &amp; consultation check-in
                    </div>
                """)

            # Generate QR code
            qr_payload = f"MEDPATH:DOCTOR:{license_no}:{doc_name}:{hospital}"
            if qrcode is not None:
                qr = qrcode.QRCode(version=1, box_size=5, border=2)
                qr.add_data(qr_payload)
                qr.make(fit=True)
                img = qr.make_image(fill_color="#14532D", back_color="white")
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                st.image(buf.getvalue(), width=160)
            else:
                st.info(f"Doctor Code: `{license_no}`")

            st.caption(f"Verification Code: {license_no}")
            st.markdown("</div>", unsafe_allow_html=True)

    else:
        # Edit Profile Mode
        st.markdown("#### Edit Clinician Credentials")
        with st.form("form_edit_doctor_profile"):
            new_name = st.text_input("Full Name", value=doc_name)
            new_spec = st.text_input("Specialization", value=specialization)
            new_license = st.text_input("License / Registration Number", value=license_no)
            new_council = st.text_input("Medical / AYUSH Council", value=council)
            new_qual = st.text_input("Qualifications", value=qualifications)
            new_exp = st.text_input("Experience", value=experience)
            new_hosp = st.text_input("Hospital / Medical Facility", value=hospital)
            new_opd = st.text_input("OPD Timings", value=opd_timings)
            new_phone = st.text_input("Contact Mobile", value=doc_phone)

            save_btn = st.form_submit_button(" Save Doctor Profile Changes", type="primary")

        if save_btn:
            user["full_name"] = new_name.strip()
            user["name"] = new_name.strip()
            user["specialization"] = new_spec.strip()
            user["license_number"] = new_license.strip()
            user["medical_council"] = new_council.strip()
            user["qualifications"] = new_qual.strip()
            user["experience_years"] = new_exp.strip()
            user["hospital"] = new_hosp.strip()
            user["opd_timings"] = new_opd.strip()
            user["mobile"] = new_phone.strip()
            st.session_state.user = user

            # Persist to FastAPI SQLite database
            try:
                uid = user.get("user_id") or user.get("id")
                if uid:
                    update_user_profile(uid, {
                        "full_name": new_name.strip(),
                        "specialization": new_spec.strip(),
                        "license_number": new_license.strip(),
                        "hospital": new_hosp.strip(),
                        "mobile": new_phone.strip()
                    })
            except Exception:
                pass

            st.session_state["doctor_profile_edit_mode"] = False
            st.success("Profile Updated Successfully")
            st.rerun()

# ==============================================================
# DOCTOR / CHW ADD PATIENT & SCOPING
# ==============================================================

def get_chw_scoped_patients(user):
    """
    Returns a dictionary of patient records scoped strictly to the logged in CHW.
    Matches created_by_chw, assigned_chw_id, chw_id, linked_chw_id, or chw_name.
    """
    all_patients = load_db(PATIENTS_FILE)
    if not isinstance(all_patients, dict):
        return {}
    
    if not user or not isinstance(user, dict):
        return {}
    
    user_id = str(user.get("user_id") or user.get("id") or "").strip()
    emp_id = str(user.get("employee_id") or "").strip()
    email = str(user.get("email") or "").strip()
    full_name = str(user.get("full_name") or user.get("name") or "").strip()

    valid_ids = {x.lower() for x in [user_id, emp_id, email, full_name] if x}

    scoped = {}
    for pid, p in all_patients.items():
        if not isinstance(p, dict):
            continue
        p_chw_ids = [
            str(p.get("created_by_chw") or "").strip().lower(),
            str(p.get("assigned_chw_id") or "").strip().lower(),
            str(p.get("chw_id") or "").strip().lower(),
            str(p.get("linked_chw_id") or "").strip().lower(),
            str(p.get("chw_name") or "").strip().lower(),
            str(p.get("assisted_by") or "").strip().lower(),
        ]
        if any(cid in valid_ids for cid in p_chw_ids if cid):
            scoped[pid] = p
            
    return scoped


def doctor_add_patient_form(chw_user=None):
    lang = get_current_language()
    st.markdown(
        f'<div class="mp-card"><h4>{t("action_add_patient", lang, "Add / Register Patient")}</h4>',
        unsafe_allow_html=True,
    )

    with st.form("doctor_add_patient"):
        name = st.text_input("Full Name *")
        c1, c2, c3 = st.columns(3)
        age = c1.number_input("Age", min_value=0, max_value=120, step=1, value=30)
        gender = c2.selectbox("Gender", ["Female", "Male", "Other"])
        phone = c3.text_input("Phone Number")
        
        c4, c5 = st.columns(2)
        locality = c4.text_input("Locality / City", placeholder="e.g. Kovai, Tamil Nadu")
        priority = c5.selectbox("Priority Level", ["Normal", "Medium", "High", "Critical"])

        submitted = st.form_submit_button("Create Patient Record", type="primary")

    if submitted:
        if not name.strip():
            st.warning("Please enter the patient's name.")
            return

        patients = load_db(PATIENTS_FILE)
        patient_id = new_id("MP")
        
        user_chw_id = None
        user_chw_name = None
        if chw_user:
            user_chw_id = chw_user.get("user_id") or chw_user.get("employee_id") or chw_user.get("email")
            user_chw_name = chw_user.get("full_name") or chw_user.get("name") or "CHW"
        elif st.session_state.get("role", "").lower() == "chw":
            cur = current_user() or {}
            user_chw_id = cur.get("user_id") or cur.get("employee_id") or cur.get("email")
            user_chw_name = cur.get("full_name") or cur.get("name") or "CHW"

        new_record = {
            "patient_id": patient_id,
            "linked_user_id": None,
            "name": name.strip(),
            "age": int(age),
            "gender": gender,
            "bloodGroup": None,
            "phone": phone.strip(),
            "locality": locality.strip() or "Local Community",
            "priority": priority,
            "created_by_chw": user_chw_id,
            "assigned_chw_id": user_chw_id,
            "chw_name": user_chw_name,
            "symptoms": [],
            "labs": [],
            "medications": [],
            "documents": [],
            "timeline": [
                {
                    "id": new_id("EVT"),
                    "title": "Patient Registered in Field",
                    "type": "Registration",
                    "date": datetime.now().strftime("%Y-%m-%d"),
                    "details": f"Registered by CHW {user_chw_name or ''}",
                }
            ],
            "appointments": [],
            "additional": {},
            "createdAt": datetime.now().isoformat(),
        }

        patients[patient_id] = new_record
        save_db(PATIENTS_FILE, patients)
        st.session_state["selected_patient_id"] = patient_id
        st.success(f"Patient created successfully with ID {patient_id}.")
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


# ==============================================================
# CHW DASHBOARD
# ==============================================================

def chw_dashboard_page(user):
    lang = get_current_language()
    
    st.markdown(
        f'<div class="mp-logo" style="display: flex; align-items: center; gap: 8px;">{get_icon("medpath_brand_mark", size=28)} <span style="font-family: Outfit, sans-serif; font-weight: 800; font-size: 1.3rem; color: #14532D;">MedPath</span></div>',
        unsafe_allow_html=True,
    )

    chw_name = user.get('full_name') or user.get('name') or 'CHW'
    emp_id = user.get('employee_id') or user.get('user_id') or 'CHW-FLD'
    region = user.get('region') or user.get('organization') or 'Primary Health Centre'

    md_html(f"""<div style="background: white; border: 1px solid #C8E5E1; border-radius: 12px; padding: 20px 24px; margin-bottom: 24px;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                <div>
                    <div style="font-size: 22px; font-weight: 700; color: #14532D; font-family: 'Outfit', 'Noto Sans Tamil', sans-serif;">
                        {t('nav_chw_dashboard', lang, 'CHW Dashboard')}
                    </div>
                    <div style="font-size: 14px; color: #4A6B6C; margin-top: 4px;">
                        Welcome back, <b>{chw_name}</b> | Employee ID: <code>{emp_id}</code>
                    </div>
                </div>
                <div style="background: #E8F4F2; color: #14532D; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 600;">
                    Region: {region}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    scoped_patients = get_chw_scoped_patients(user)

    # -------------------------------------------------------------
    # Two Prominent Interactive Action Cards
    # -------------------------------------------------------------
    c1, c2 = st.columns(2)

    with c1:
        md_html(f"""<div style="background: white; border: 2px solid #14532D; border-radius: 12px; padding: 20px; height: 100%;">
                <div style="font-size: 18px; font-weight: 700; color: #14532D; margin-bottom: 6px;">
                    {t('action_load_patient', lang, 'Load Patient')}
                </div>
                <div style="font-size: 13px; color: #557778; margin-bottom: 16px;">
                    Select an active patient to inspect their health timeline, clinical evidence, documents, and alerts.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if scoped_patients:
            patient_opts = {
                f"{p.get('name', 'Patient')} ({pid})": pid
                for pid, p in scoped_patients.items()
            }
            curr_pid = st.session_state.get("selected_patient_id")
            default_idx = 0
            if curr_pid and curr_pid in scoped_patients:
                for idx, (lbl, p_id) in enumerate(patient_opts.items()):
                    if p_id == curr_pid:
                        default_idx = idx
                        break

            sel_label = st.selectbox(
                "Active Patient Record",
                list(patient_opts.keys()),
                index=default_idx,
                key="chw_dash_load_patient_select"
            )
            selected_pid = patient_opts[sel_label]
            st.session_state["selected_patient_id"] = selected_pid
            sel_pat = scoped_patients[selected_pid]

            md_html(
                f"""
                <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 8px; padding: 12px 14px; margin-top: 10px;">
                    <div style="font-weight: 700; color: #14532D; font-size: 14px;">{sel_pat.get('name', 'Patient')}</div>
                    <div style="font-size: 12px; color: #5A7375;">Phone: {sel_pat.get('phone') or 'N/A'} | Age: {sel_pat.get('age') or 'N/A'} | Locality: {sel_pat.get('locality') or 'Local'}</div>
                </div>
                """)

            col_btn1, col_btn2, col_btn3, col_btn4 = st.columns(4)
            with col_btn1:
                if st.button("Timeline", key="chw_quick_timeline", use_container_width=True):
                    st.session_state.page = "Timeline"
                    st.rerun()
            with col_btn2:
                if st.button("Docs", key="chw_quick_docs", use_container_width=True):
                    st.session_state.page = "Documents"
                    st.rerun()
            with col_btn3:
                if st.button("Evidence", key="chw_quick_evidence", use_container_width=True):
                    st.session_state.page = "Clinical Evidence"
                    st.rerun()
            with col_btn4:
                if st.button("Alerts", key="chw_quick_alerts", use_container_width=True):
                    st.session_state.page = "Alerts"
                    st.rerun()
        else:
            st.info("No patients assigned to your account yet. Use Case Registration or Add Patient to register your first patient.")

    with c2:
        md_html(f"""
            <div style="background: white; border: 2px solid #14532D; border-radius: 12px; padding: 20px; height: 100%;">
                <div style="font-size: 18px; font-weight: 700; color: #14532D; margin-bottom: 6px;">
                    {t('action_case_registration', lang, 'Case Registration')}
                </div>
                <div style="font-size: 13px; color: #557778; margin-bottom: 16px;">
                    Conduct comprehensive 12-section clinical intake and AYUSH assessment for a patient in the field.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.write("")
        st.write("")
        if st.button(
            f"Start New Case Registration",
            type="primary",
            use_container_width=True,
            key="chw_dash_start_case_reg_btn"
        ):
            st.session_state.page = "Case Registration"
            st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    # -------------------------------------------------------------
    # Assigned Patients & Follow-ups Summary
    # -------------------------------------------------------------
    st.markdown(f"#### {t('nav_chw_patients', lang, 'Assisted Patients & Follow-ups')}")

    if not scoped_patients:
        render_empty_state(
            title="No Patients Registered Yet",
            description="You have not registered or assisted any patients yet. Click 'Start New Case Registration' to conduct your first intake.",
            icon="user"
        )
    else:
        for pid, p in list(scoped_patients.items())[:3]:
            render_patient_card(pid, p, lang=lang)


# ==============================================================
# CHW PATIENTS PAGE
# ==============================================================

def chw_patients_page(user):
    lang = get_current_language()
    st.markdown(f"### {t('nav_chw_patients', lang, 'My Assisted Patients')}")
    st.caption("Directory of all patients registered and assisted under your community health profile.")

    scoped_patients = get_chw_scoped_patients(user)

    with st.expander("+ Register New Patient in Field", expanded=not bool(scoped_patients)):
        doctor_add_patient_form(chw_user=user)

    st.markdown("---")

    if not scoped_patients:
        render_empty_state(
            title="No Assigned Patients Found",
            description="Use the registration form above or Case Registration to enroll patients in your community.",
            icon="user"
        )
        return

    # Search / Filter
    q = st.text_input("Search Assisted Patients by Name, ID, or Phone", placeholder="Type patient name or ID...", key="chw_pat_search")
    filtered = {}
    for pid, p in scoped_patients.items():
        name = p.get("name", "").lower()
        phone = p.get("phone", "")
        if not q or (q.lower() in name or q.lower() in pid.lower() or q in phone):
            filtered[pid] = p

    st.markdown(f"**Total Assisted Patients:** {len(filtered)}")

    for pid, p in filtered.items():
        render_patient_card(pid, p, lang=lang)


# ==============================================================
# CHW MY LETTERS PAGE
# ==============================================================

def chw_letters_page(user):
    lang = get_current_language()
    st.markdown(f"### {t('nav_chw_my_letters', lang, 'My Letters & Referral Notices')}")
    st.caption("Official health coordination letters, hospital referral slips, and clinical summaries.")

    scoped_patients = get_chw_scoped_patients(user)

    if not scoped_patients:
        render_empty_state(
            title="No Referral Letters Available",
            description="Referral and coordination letters will appear here once patient cases are submitted for doctor consultation.",
            icon="document"
        )
        return

    patient_options = {f"{p.get('name', 'Patient')} ({pid})": pid for pid, p in scoped_patients.items()}
    selected_label = st.selectbox("Select Patient for Official Letter", list(patient_options.keys()), key="chw_letters_pat_select")
    sel_pid = patient_options[selected_label]
    patient = scoped_patients[sel_pid]

    chw_name = user.get("full_name") or user.get("name") or "Community Health Worker"
    p_name = patient.get("name", "Patient")
    age = patient.get("age", "N/A")
    gender = patient.get("gender", "N/A")
    today_str = datetime.now().strftime("%d %B %Y")

    md_html(f"""<div style="background: white; border: 1px solid #BEE3DB; border-radius: 10px; padding: 24px; margin-top: 16px; font-family: 'Outfit', 'Noto Sans Tamil', sans-serif;">
            <div style="display: flex; justify-content: space-between; border-bottom: 2px solid #14532D; padding-bottom: 12px; margin-bottom: 16px;">
                <div>
                    <div style="font-size: 18px; font-weight: 800; color: #14532D;">MEDPATH CLINICAL REFERRAL LETTER</div>
                    <div style="font-size: 12px; color: #4A6B6C;">ABDM & Ayushman Bharat Compliant Health Notice</div>
                </div>
                <div style="text-align: right; font-size: 12px; color: #4A6B6C;">
                    <b>Date:</b> {today_str}<br>
                    <b>Letter Ref:</b> REF-{sel_pid}-{datetime.now().strftime('%m%d')}
                </div>
            </div>
            <div style="font-size: 14px; color: #1E293B; line-height: 1.6;">
                <p><b>To:</b> Consulting Physician / Medical Officer In-Charge<br>
                <b>Primary Health Centre / District Hospital</b></p>
                <p><b>Subject:</b> Clinical Case Referral for <b>{p_name}</b> (ID: <code>{sel_pid}</code>, Age: {age}, Gender: {gender})</p>
                <p>Respected Doctor,</p>
                <p>This patient has been registered and clinically evaluated through the MedPath Community Intake Protocol by CHW <b>{chw_name}</b>. The patient's structured case questionnaire, vital signs, red-flag risk evaluation, and longitudinal symptoms have been captured and synchronized to the MedPath Clinical Evidence Graph.</p>
                <p>Kindly review the attached digital summary in the Doctor Clinical Cockpit and advise necessary interventions, diagnostic orders, or prescription care plans.</p>
                <br>
                <p>Sincerely,<br>
                <b>{chw_name}</b><br>
                Community Health Worker (ASHA / ANM)<br>
                <i>MedPath Field Healthcare Team</i></p>
            </div>
        </div>
        """)

    letter_text = f"MEDPATH CLINICAL REFERRAL LETTER\nDate: {today_str}\nPatient: {p_name} ({sel_pid})\nCHW: {chw_name}\nStatus: Active Referral"
    st.download_button(
        label="Download Official Referral Notice (TXT)",
        data=letter_text,
        file_name=f"referral_letter_{sel_pid}.txt",
        mime="text/plain",
        key=f"dl_letter_{sel_pid}"
    )


# ==============================================================
# CHW SETTINGS PAGE
# ==============================================================

def chw_settings_page(user):
    lang = get_current_language()
    st.markdown(f"### {t('nav_chw_settings', lang, 'CHW Workspace Settings')}")
    st.caption("Configure interface language, accessibility modes, and community sync settings.")

    md_html(f"""
        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <h4 style="color: #14532D; font-weight: 800; margin: 0 0 16px 0;">{t('language_preference', lang, 'Language Preference')} / மொழி / भाषा</h4>
        """)
    render_settings_language_form(key="chw_settings_lang_form")
    st.markdown("</div>", unsafe_allow_html=True)

    md_html(f"""
        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <h4 style="color: #14532D; font-weight: 800; margin: 0 0 16px 0;">{t('accessibility_controls', lang, 'Accessibility Controls')}</h4>
        """)
    c1, c2 = st.columns(2)
    large_text = c1.toggle("Large Text Mode", value=st.session_state.get("large_text_mode", False), key="chw_toggle_large_text")
    high_contrast = c2.toggle("High Contrast Mode", value=st.session_state.get("high_contrast_mode", False), key="chw_toggle_high_contrast")

    if large_text != st.session_state.get("large_text_mode", False) or high_contrast != st.session_state.get("high_contrast_mode", False):
        st.session_state["large_text_mode"] = large_text
        st.session_state["high_contrast_mode"] = high_contrast
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    


# ==============================================================
# CHATBOT
# ==============================================================

CHATBOT_SUGGESTIONS = {
    "Patient": [
        "What does my report mean?",
        "What medicines am I currently taking?",
        "Why was this test done?",
        "What should I ask my doctor?",
    ],
    "Doctor": [
        "Summarize this patient's medical history",
        "What follow-ups are pending?",
        "What information is missing?",
    ],
    "CHW": [
        "Which documents are still missing?",
        "When is the patient's next follow-up?",
        "Show pending coordination tasks",
    ],
}


def generate_role_aware_chat_reply(
    role: str,
    patient: Dict[str, Any],
    question: str,
    conversation_history: list = None,
    lang: str = "en"
) -> str:
    """
    Role-Aware OpenAI AI Chatbot for MedPath (§1, §2, §3, §4, §5, §23, §24):
    - Replaces rule-based responses with real OpenAI API completion.
    - Patient mode: simple language, short crisp answers, patient-friendly terms, safe guidance.
    - Doctor mode: clinical terminology, longitudinal history, medication regimens, labs, symptoms,
      previous consultations, clinical insights, follow-up considerations. Supports clinician without replacing judgment.
    - Sends structured context of the selected patient ONLY (no database dumps, no leaking).
    - Gracefully handles errors with safe user-friendly messages.
    """
    if not patient or not isinstance(patient, dict):
        return "I do not have access to your patient record at the moment. Please select or log in to a patient account first."

    patient = normalize_patient_record(patient)
    q_str = str(question or "").strip()
    if not q_str:
        return "Hello! How can I assist you with your health records today?"

    patient_id = patient.get("patient_id") or patient.get("id") or "PT-UNKNOWN"
    user_role = str(role or "Patient").strip()

    # 1. Attempt backend API call (preferred architecture)
    try:
        from api_client import send_patient_chat
        payload = {
            "patient_id": patient_id,
            "question": q_str,
            "role": user_role,
            "language": lang,
            "conversation_history": [
                {"role": m[0] if isinstance(m, (list, tuple)) else m.get("role", "user"),
                 "content": m[1] if isinstance(m, (list, tuple)) else m.get("content", "")}
                for m in (conversation_history or [])[-8:]
            ]
        }
        res = send_patient_chat(patient_id, payload, timeout=18.0)
        if res and hasattr(res, "status_code") and res.status_code == 200:
            data = res.json() if hasattr(res, "json") else {}
            ans = data.get("answer", "").strip()
            if ans:
                return ans
    except Exception as e:
        print(f"[CHAT_REPLY] Backend call error: {e}")

    # 2. Direct OpenAI invocation fallback
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        try:
            from voice_engine import get_openai_api_key
            api_key = get_openai_api_key()
        except Exception:
            pass

    # Assemble structured patient context
    p_name = patient.get("name", "Patient")
    dob = patient.get("date_of_birth") or patient.get("dob", "Unknown")
    gender = patient.get("gender", "Unknown")
    chief = patient.get("chief_complaint") or (patient.get("hpi_data") or {}).get("chief_complaint", "")
    vitals = patient.get("vitals") or {}
    raw_meds = normalize_list(patient.get("medications", []))
    labs = normalize_list(patient.get("labs", []))
    syms = normalize_list(patient.get("symptoms", []))
    timeline = normalize_list(patient.get("timeline", []))
    patient_inputs = normalize_list(patient.get("patient_inputs", []))
    voice_intakes = normalize_list(patient.get("voice_intakes", []))

    ctx_lines = [f"=== PATIENT: {p_name} ({patient_id}) | DOB: {dob} | Gender: {gender} ==="]
    if chief:
        ctx_lines.append(f"Reason for Consultation / Chief Complaint: {chief}")

    if patient_inputs or voice_intakes:
        ctx_lines.append("Patient-Reported Inputs & Voice Intakes:")
        for pi in patient_inputs:
            if isinstance(pi, dict):
                ctx_lines.append(f"  • [{pi.get('date', 'Recent')}] {pi.get('type', 'Input')}: {pi.get('description') or pi.get('text', '')}")
            elif isinstance(pi, str):
                ctx_lines.append(f"  • {pi}")
        for vi in voice_intakes:
            if isinstance(vi, dict):
                ctx_lines.append(f"  • [{vi.get('date', 'Recent')}] Voice Dictation: {vi.get('transcript') or vi.get('text', '')}")
            elif isinstance(vi, str):
                ctx_lines.append(f"  • Voice Dictation: {vi}")

    if syms:
        ctx_lines.append("Documented Symptoms:")
        for s in syms:
            if isinstance(s, dict):
                s_name = s.get("name") or s.get("symptom", "")
                s_sev = s.get("severity", "")
                s_dur = s.get("duration", "")
                det = f" ({s_dur}, {s_sev})" if (s_dur or s_sev) else ""
                ctx_lines.append(f"  • {s_name}{det}")
            elif isinstance(s, str):
                ctx_lines.append(f"  • {s}")

    if vitals:
        ctx_lines.append(f"Recorded Vitals: BP: {vitals.get('bp', '-')} | Pulse: {vitals.get('pulse', '-')} | Temp: {vitals.get('temp', '-')} | SpO2: {vitals.get('spo2', '-')}")

    if labs:
        ctx_lines.append("Documented Lab Results:")
        for l in labs:
            if isinstance(l, dict):
                l_name = l.get("name") or l.get("test", "")
                l_val = l.get("value", "")
                l_unit = l.get("unit", "")
                l_flag = l.get("flag", "")
                flag_str = f" [{l_flag}]" if l_flag else ""
                ctx_lines.append(f"  • {l_name}: {l_val} {l_unit}{flag_str}".strip())

    if raw_meds:
        ctx_lines.append("Medication History:")
        for m in raw_meds:
            if isinstance(m, dict):
                m_name = m.get("name", "")
                m_dose = m.get("dosage", "-")
                m_freq = m.get("frequency", "-")
                m_status = m.get("status", "Active")
                ctx_lines.append(f"  • {m_name} ({m_dose}, {m_freq}) [Status: {m_status}]")
            elif isinstance(m, str):
                ctx_lines.append(f"  • {m}")

    if timeline:
        ctx_lines.append("Longitudinal Timeline Events:")
        for ev in timeline[:6]:
            if isinstance(ev, dict):
                ctx_lines.append(f"  • [{ev.get('date', '')}] {ev.get('type') or ev.get('title', 'Event')}: {ev.get('description') or ev.get('details', '')}")

    structured_ctx = "\n".join(ctx_lines)

    is_doc = user_role.lower() in ("doctor", "clinician", "chw", "physician", "healthcare worker")
    if is_doc:
        system_prompt = f"""You are MedPath AI, an expert clinical assistant helping doctors review patient records.
ROLE: Assist the clinician with patient {p_name} ({patient_id}).
- Use professional clinical terminology.
- Provide clinical summaries, medication review, lab analysis, timeline interpretation, and follow-up considerations.
- Support inquiries such as "Summarize this patient's history", "What are the major clinical concerns?", "What medications is the patient currently taking?", "What changed compared with the previous visit?", "What follow-up information may be important?"
- Ground your answers strictly on the patient data below. Do NOT invent diagnoses, lab values, or medications. If unrecorded, state: "That information is not documented in {p_name}'s record."
- Support but do NOT replace clinical decision-making.

PATIENT RECORD:
{structured_ctx}"""
    else:
        system_prompt = f"""You are MedPath AI, a friendly, patient-centered health assistant.
ROLE: You are speaking directly with the patient, {p_name}.
- Use SIMPLE, patient-friendly language without complicated medical jargon.
- Keep answers SHORT, clear, and easy to understand.
- Example: Instead of "HbA1c demonstrates persistent dysregulation", say: "Your HbA1c shows that your blood sugar has been higher than the recommended level over the past few months."
- Help the patient understand their own symptoms, why tests were done, what their medicines are for, and what to ask their doctor.
- NEVER invent diagnoses or change medication dosages. Advise consulting their doctor before changing any medicine.
- If severe emergency symptoms are asked about, urge them to seek emergency medical care.
- If something is not in their record, say: "That is not documented in your MedPath record."

YOUR HEALTH RECORD:
{structured_ctx}"""

    if api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key.strip())
            messages = [{"role": "system", "content": system_prompt}]
            if conversation_history:
                for msg in conversation_history[-8:]:
                    r_str = "assistant" if (msg[0] if isinstance(msg, (list, tuple)) else msg.get("role")) in ("assistant", "ai") else "user"
                    c_str = msg[1] if isinstance(msg, (list, tuple)) else msg.get("content", "")
                    if c_str:
                        messages.append({"role": r_str, "content": c_str})
            messages.append({"role": "user", "content": q_str})

            resp = client.chat.completions.create(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                messages=messages,
                temperature=0.2,
                max_tokens=700
            )
            ai_ans = resp.choices[0].message.content or ""
            if ai_ans.strip():
                return ai_ans.strip()
        except Exception as e:
            print(f"[CHAT_REPLY] OpenAI API direct error: {e}")

    # 3. Grounded fallback without raw error dump (Requirement 23)
    q_low = q_str.lower()
    emergency_keywords = ["chest pain", "heart attack", "can't breathe", "breathless", "stroke", "unconscious", "bleeding"]
    if any(k in q_low for k in emergency_keywords):
        return (
            "🚨 **Urgent Notice:** If you or someone in your care is experiencing severe or life-threatening symptoms, "
            "please call emergency services or visit the nearest emergency room immediately."
        )

    q_tokens = [t for t in q_low.replace("?","").replace(".","").split()
                if len(t) > 3 and t not in ("what", "when", "where", "which", "about", "this", "that", "patient", "tell", "show", "does", "have", "with", "from")]
    matched = [l.strip() for l in ctx_lines if l.strip() and any(tok in l.lower() for tok in q_tokens)]
    if matched:
        if is_doc:
            return f"**Documented findings from {p_name}'s record:**\n" + "\n".join(f"• {l.lstrip('•  ')}" for l in matched[:8])
        else:
            return f"Here is what is currently listed in your record:\n" + "\n".join(f"• {l.lstrip('•  ')}" for l in matched[:6]) + "\n\nPlease discuss these results with your doctor during your visit."

    return "The AI assistant is temporarily unavailable. Please try again."


def generate_patient_friendly_chat_reply(
    patient: Dict[str, Any],
    question: str,
    lang: str = "en",
    conversation_history: Optional[List[Dict[str, str]]] = None,
) -> str:
    """Backward-compatible helper redirecting to OpenAI role-aware chatbot in Patient mode."""
    return generate_role_aware_chat_reply("Patient", patient, question, conversation_history, lang=lang)


def chatbot_reply(
    role,
    patient,
    question,
    conversation_history=None
):
    if patient is None:
        return (
            "I don't have a patient selected yet, "
            "so I don't have any medical records to analyze."
        )
    return generate_role_aware_chat_reply(role, patient, question, conversation_history)


def render_chatbot():

    user = current_user()

    if not user:
        return

    role = st.session_state.get(
        "role"
    )

    patient = None

    if role == "Patient":

        patient_id = user.get(
            "patient_id"
        )

        if patient_id:

            patient, _ = get_patient_record(
                patient_id
            )

    else:

        selected_patient_id = (
            st.session_state.get(
                "selected_patient_id"
            )
        )

        if selected_patient_id:

            patient, _ = get_patient_record(
                selected_patient_id
            )

    with st.sidebar:

        st.markdown("---")

        with st.expander(
            " Ask MedPath — AI Assistant",
            expanded=False,
        ):

            st.caption(
                f"MedPath AI Assistant"
            )

            st.caption(
                "Ask questions about your MedPath health information."
            )

            history_key = str(
                st.session_state.get(
                    "user_id"
                )
            )

            history = (
                st.session_state
                .chatbot_history
                .setdefault(
                    history_key,
                    [],
                )
            )

            for who, text in history[-8:]:

                if who == "user":

                    st.markdown(
                        f"**You:** {text}"
                    )

                else:

                    st.markdown(
                        f"**MedPath AI:** {text}"
                    )

            st.caption(
                "Suggested:"
            )

            for index, chip in enumerate(
                CHATBOT_SUGGESTIONS.get(
                    role,
                    [],
                )
            ):

                if st.button(
                    chip,
                    key=f"chat_chip_{index}",
                ):

                    conv_hist = [{"role": w, "content": t} for w, t in history]
                    history.append(
                        (
                            "user",
                            chip,
                        )
                    )

                    history.append(
                        (
                            "assistant",
                            chatbot_reply(
                                role,
                                patient,
                                chip,
                                conversation_history=conv_hist,
                            ),
                        )
                    )

                    st.rerun()

            with st.form("sidebar_chat_form", clear_on_submit=True):
                question = st.text_input(
                    "Type a question…",
                    key="sidebar_chat_question_field",
                    placeholder="Type your question...",
                    label_visibility="collapsed"
                )

                col_a, col_b = st.columns(2)

                with col_a:
                    send_submitted = st.form_submit_button(
                        "Send",
                        type="primary"
                    )

                with col_b:
                    clear_submitted = st.form_submit_button(
                        "Clear"
                    )

            if clear_submitted:
                st.session_state.chatbot_history[history_key] = []
                st.rerun()

            if send_submitted and question and question.strip():
                clean_q = question.strip()
                conv_hist = [{"role": w, "content": t} for w, t in history]
                history.append(
                    (
                        "user",
                        clean_q,
                    )
                )

                history.append(
                    (
                        "assistant",
                        chatbot_reply(
                            role,
                            patient,
                            clean_q,
                            conversation_history=conv_hist,
                        ),
                    )
                )

                st.rerun()


def patient_chat_page(user):
    """
    Dedicated patient-facing AI chatbot workspace.
    Allows patients to ask questions about their own medical records, labs, medications, and care plan.
    Strictly isolated to currently logged-in patient.
    """
    lang = get_current_language()
    patient_id = user.get("patient_id")
    if not patient_id:
        st.error("Patient identification missing. Please log in again.")
        return

    patient, _ = get_patient_record(patient_id)
    if not patient:
        st.error(f"Could not locate records for patient ID {patient_id}.")
        return

    p_name = patient.get("name", "Patient")

    # Header
    md_html(f"""
        <div style="background: linear-gradient(135deg, #20575B 0%, #14532D 100%); padding: 24px 28px; border-radius: 16px; color: #FFFFFF; margin-bottom: 20px; box-shadow: 0 4px 14px rgba(32,87,91,0.15);">
            <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;">
                <div>
                    <h2 style="color: #FFFFFF; font-size: 24px; font-weight: 800; margin: 0 0 6px 0;">Chat with MedPath AI Assistant</h2>
                    <p style="color: #AFD5D0; font-size: 14px; margin: 0; font-weight: 500;">Clear, reassuring, and patient-friendly explanations of your medical records and care plan.</p>
                </div>
                <div style="background: rgba(255,255,255,0.15); padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 700; color: #FFFFFF; border: 1px solid rgba(255,255,255,0.25);">
                    Patient: {p_name} ({patient_id})
                </div>
            </div>
        </div>
    """)

    # Safety Notice Card
    md_html("""
        <div style="background: #F0FDF4; border: 1px solid #86EFAC; border-left: 5px solid #16A34A; border-radius: 10px; padding: 14px 18px; margin-bottom: 20px;">
            <div style="display: flex; align-items: center; gap: 10px;">
                <span style="font-size: 18px;">🛡️</span>
                <span style="color: #14532D; font-size: 13px; line-height: 1.5; font-weight: 600;">
                    <strong>Medical Information Safety Guide:</strong> MedPath AI helps clarify and explain your existing records in simple language. It does not replace clinical judgment, provide new diagnoses, or alter prescriptions. For urgent symptoms, please consult your doctor or call emergency services.
                </span>
            </div>
        </div>
    """)

    # Quick Suggestion Chips
    st.markdown("##### Quick Questions You Can Ask:")
    quick_chips = [
        "What does my latest lab report mean?",
        "Why was this medicine prescribed?",
        "What is this formulation for?",
        "What happened during my last consultation?",
        "Can you explain my health information simply?",
        "What is my current care plan?"
    ]

    history_key = f"chat_hist_{patient_id}"
    if history_key not in st.session_state:
        st.session_state[history_key] = [
            ("assistant", generate_patient_friendly_chat_reply(patient, "hello", lang))
        ]

    cols = st.columns(3)
    for idx, chip in enumerate(quick_chips):
        with cols[idx % 3]:
            if st.button(chip, key=f"pat_quick_chip_{idx}", use_container_width=True):
                st.session_state[history_key].append(("user", chip))
                conv_hist = [{"role": w, "content": m} for w, m in st.session_state[history_key][:-1]]
                reply = generate_patient_friendly_chat_reply(patient, chip, lang, conversation_history=conv_hist)
                st.session_state[history_key].append(("assistant", reply))
                st.rerun()

    st.markdown("---")

    # Conversation History Display
    chat_container = st.container()
    with chat_container:
        for who, msg in st.session_state[history_key]:
            if who == "user":
                md_html(f"""
                    <div style="display: flex; justify-content: flex-end; margin-bottom: 14px;">
                        <div style="background: #20575B; color: #FFFFFF; padding: 12px 18px; border-radius: 16px 16px 2px 16px; max-width: 80%; box-shadow: 0 2px 6px rgba(0,0,0,0.08); font-size: 14px; font-weight: 500;">
                            {msg}
                        </div>
                    </div>
                """)
            else:
                md_html(f"""
                    <div style="display: flex; justify-content: flex-start; margin-bottom: 14px;">
                        <div style="background: #FFFFFF; color: #1E293B; border: 1.5px solid #AFD5D0; padding: 14px 20px; border-radius: 16px 16px 16px 2px; max-width: 85%; box-shadow: 0 2px 6px rgba(0,0,0,0.05); font-size: 14px; line-height: 1.6;">
                            <div style="font-weight: 700; color: #14532D; margin-bottom: 6px; display: flex; align-items: center; gap: 6px;">
                                <span>🤖 MedPath AI Assistant</span>
                            </div>
                            <div style="white-space: pre-wrap;">{msg}</div>
                        </div>
                    </div>
                """)
                # Voice Audio Narration Button
                clean_speech = re.sub(r"[*#_`•🚨🔬💊📅🥗🏃💡⚠️👋]", "", msg).strip()
                if len(clean_speech) > 20:
                    render_audio_narrator_button(clean_speech[:400], label=" Listen to Explanation", key=f"audio_{abs(hash(msg))}")

    # Input Bar — Form with clear_on_submit=True (§9)
    st.markdown("---")
    with st.form("patient_chat_input_form", clear_on_submit=True):
        col_input, col_send, col_clear = st.columns([6, 1.2, 1.2])
        with col_input:
            user_query = st.text_input(
                "Ask a question about your health information...",
                key="patient_chat_input_text_box",
                placeholder="e.g. Can you explain what my medications are for?",
                label_visibility="collapsed"
            )
        with col_send:
            send_clicked = st.form_submit_button("Send", use_container_width=True, type="primary")
        with col_clear:
            clear_clicked = st.form_submit_button("Clear", use_container_width=True)

    if clear_clicked:
        st.session_state[history_key] = [
            ("assistant", generate_patient_friendly_chat_reply(patient, "hello", lang))
        ]
        st.rerun()

    if send_clicked and user_query and user_query.strip():
        clean_user_q = user_query.strip()
        st.session_state[history_key].append(("user", clean_user_q))
        conv_hist = [{"role": w, "content": m} for w, m in st.session_state[history_key][:-1]]
        reply = generate_patient_friendly_chat_reply(patient, clean_user_q, lang, conversation_history=conv_hist)
        st.session_state[history_key].append(("assistant", reply))
        st.rerun()


# ==============================================================
# SIDEBAR
# ==============================================================

NAV = {
    "Patient": [
        "Dashboard",
        "Case Workspace",
        "Timeline",
        "Consultation",
        "Care Plan",
        "Patient Inputs",
        "Chat with AI",
        "Clinical Insights",
        "Profile",
        "Settings",
    ],
    "Doctor": [
        "Dashboard",
        "Case Workspace",
        "Patients",
        "Timeline",
        "Patient Inputs",
        "Notes",
        "Clinical Insights",
        "Alerts",
        "Profile",
    ],
    "CHW": [
        "Dashboard",
        "Case Registration",
        "Clinical Insights",
        "Patients",
        "Patient Inputs",
        "Notes",
        "Timeline",
        "Alerts",
        "Profile",
        "Settings",
    ],
}


def sidebar_nav():
    user = current_user()
    lang = get_current_language()

    role = str(st.session_state.get("role", "")).strip().lower()
    role_display = {
        "patient": "Patient",
        "doctor": "Doctor",
        "chw": "CHW"
    }.get(role, role)

    curr_page = st.session_state.get("page", "Dashboard")
    curr_page_lower = curr_page.strip().lower() if curr_page else "dashboard"

    nav_translations = {
        "Dashboard": "nav_home",
        "Case Workspace": "nav_case_workspace",
        "Start Case": "nav_my_health",
        "Start My Health Case": "nav_my_health",
        "Case Registration": "nav_chw_case_registration",
        "Assisted Case-Taking": "nav_chw_case_registration",
        "Clinical Insights": "nav_clinical_insights",
        "Clinical Evidence": "nav_clinical_insights",
        "Clinical Evidence Graph": "nav_clinical_insights",
        "Evidence Graph": "nav_clinical_insights",
        "Insights": "nav_clinical_insights",
        "Chat with AI": "nav_chat_ai",
        "Patients": "nav_doctor_patients",
        "Add Patient": "action_add_patient",
        "Search Patient": "action_search_patient",
        "Documents": "nav_patient_inputs",
        "Patient Inputs": "nav_patient_inputs",
        "Patient Input": "nav_patient_inputs",
        "Notes": "nav_chw_notes",
        "Timeline": "nav_health_timeline",
        "My Timeline": "nav_health_timeline",
        "Clinical Assessment": "nav_clinical_assessment",
        "Consultation": "nav_consultation",
        "Consultation Preparation": "nav_consultation",
        "Care Plan": "nav_care_plans",
        "Care Plans": "nav_care_plans",
        "Alerts": "nav_chw_alerts",
        "Profile": "nav_profile",
        "My Profile": "nav_profile",
        "Settings": "nav_chw_settings",
        "Accessibility Settings": "nav_accessibility",
        "Privacy & Consent": "nav_privacy",
    }

    with st.sidebar:
        render_logo()

        st.caption(f"{role_display} workspace")
        st.markdown("---")

        for item in NAV.get(role_display, []):
            is_active = (item.strip().lower() == curr_page_lower)
            t_key = nav_translations.get(item, "")
            display_label = t(t_key, lang, item) if t_key else item

            if st.button(
                display_label,
                key=f"nav_{item}",
                use_container_width=True,
                type="primary" if is_active else "secondary"
            ):
                st.session_state.page = item
                st.rerun()

        st.markdown("---")

        if st.button(t("logout", lang, "Logout"), key="sidebar_logout_btn", use_container_width=True):
            logout()
            st.rerun()


def patient_settings_page(user):
    """Patient Settings page with explicit Update Language button, accessibility modes, and consent settings."""
    lang = get_current_language()
    st.markdown(f"### {t('nav_chw_settings', lang, 'Account & Application Settings')}")
    st.caption("Manage your language preferences, accessibility features, and health data sovereignty.")

    md_html(f"""
        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <h4 style="color: #14532D; font-weight: 800; margin: 0 0 16px 0;">{t('language_preference', lang, 'Language Preference')} / மொழி / भाषा</h4>
        """)
    render_settings_language_form(key="patient_settings_lang_form")
    st.markdown("</div>", unsafe_allow_html=True)

    md_html(f"""
        <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
                {get_icon('mic', size=24, color='#14532D')}
                <h4 style="color: #14532D; font-weight: 800; margin: 0;">Voice Interaction & Dictation / குரல் தொடர்பு / ध्वनि सहभागिता</h4>
            </div>
            <div style="font-size: 0.88rem; color: #111111; margin-bottom: 16px;">
                Configure multilingual speech recognition, microphone permissions, and voice-assisted clinical intake.
            </div>
        """)
    v_col1, v_col2 = st.columns(2)
    voice_enabled = v_col1.toggle("Enable Voice Interaction", value=st.session_state.get("voice_enabled", user.get("voice_enabled", True)), key="toggle_voice_enabled")
    
    curr_v_lang = user.get("voice_language") or get_current_language(user)
    v_idx = 0 if curr_v_lang == "en" else (1 if curr_v_lang == "ta" else 2)
    v_lang_label = v_col2.selectbox("Voice Recognition Language", ["English (en-IN)", "Tamil / தமிழ் (ta-IN)", "Hindi / हिंदी (hi-IN)"], index=v_idx, key="voice_lang_selector")
    chosen_v_lang = "ta" if "தமிழ்" in v_lang_label else ("hi" if "हिंदी" in v_lang_label else "en")
    
    md_html(f"""
        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 8px; padding: 12px 16px; margin: 12px 0; display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 8px;">
                {get_icon('shield_check', size=18, color='#14532D')}
                <span style="font-size: 0.86rem; font-weight: 700; color: #14532D;">Microphone & Web Speech Status: <b>Active & Ready</b></span>
            </div>
            <span style="background: #FFFFFF; color: #14532D; border: 1px solid #4E9F63; padding: 2px 8px; border-radius: 4px; font-size: 0.78rem; font-weight: 700;">{chosen_v_lang.upper()}</span>
        </div>
        """)
    
    render_voice_input_widget(
        label="Voice Input Test / மைக்ரோஃபோன் சோதனை / ध्वनि परीक्षण",
        key="settings_voice_test",
        language=chosen_v_lang,
        placeholder="Tap Record Voice and speak in your chosen language to test..."
    )
    
    if st.button("Save Voice Settings", type="primary", key="save_voice_settings_btn"):
        user["voice_enabled"] = voice_enabled
        user["voice_language"] = chosen_v_lang
        st.session_state["voice_enabled"] = voice_enabled
        st.session_state["voice_language"] = chosen_v_lang
        st.success("Voice interaction preferences saved.")
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    md_html(f"""
        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
            <h4 style="color: #14532D; font-weight: 800; margin: 0 0 16px 0;">{t('accessibility_controls', lang, 'Accessibility Controls')}</h4>
        """)
    c1, c2 = st.columns(2)
    large_text = c1.toggle("Large Text Mode", value=st.session_state.get("large_text_mode", False), key="patient_toggle_large_text")
    high_contrast = c2.toggle("High Contrast Mode", value=st.session_state.get("high_contrast_mode", False), key="patient_toggle_high_contrast")

    if large_text != st.session_state.get("large_text_mode", False) or high_contrast != st.session_state.get("high_contrast_mode", False):
        st.session_state["large_text_mode"] = large_text
        st.session_state["high_contrast_mode"] = high_contrast
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("Privacy & Consent Settings (ABDM & Ayush Consent)", expanded=False):
        privacy_consent_page(user)



# ==============================================================
# PRIVACY & CONSENT MANAGEMENT PAGE
# ==============================================================

def privacy_consent_page(user):
    """
    Dedicated patient Privacy & Consent Center.
    Allows granular control over health data storage, AI processing, document intelligence,
    physician sharing, AYUSH processing, and voice dictation.
    """
    patient_id = user.get("patient_id")
    if not patient_id:
        st.error("Patient record missing.")
        return

    lang = get_current_language()
    st.markdown(f"###  {t('privacy_title', lang, 'Privacy & Consent Management')}")
    st.caption("You have full ownership of your health records under MedPath and ABDM standards.")

    # Fetch consent records from backend
    c_resp = get_patient_consent(patient_id)
    consent_data = c_resp.json() if (c_resp and c_resp.status_code == 200) else {}
    records = {}
    if isinstance(consent_data, list):
        for r in consent_data:
            if isinstance(r, dict):
                cat = str(r.get("consent_category", "")).lower().replace(" ", "_")
                records[cat] = r
    elif isinstance(consent_data, dict):
        records = consent_data.get("records", consent_data)
    else:
        records = {}

    md_html("""
        <div style="background: #FFFFFF; border: 1px solid #CCFBF1; border-radius: 8px; padding: 14px 18px; margin-bottom: 18px;">
            <div style="color: #14532D; font-weight: 700; font-size: 0.95rem; margin-bottom: 4px;">Active Consent Framework</div>
            <div style="color: #134E4A; font-size: 0.88rem; line-height: 1.5;">
                MedPath strictly adheres to clinical privacy guidelines. Your health data is encrypted, never sold, and only used to coordinate clinical care with your chosen physicians.
            </div>
        </div>
        """)

    categories = [
        ("storage", "Secure Health Record Storage", "Encrypted local storage of medical profile, timeline events, and allergies.", True),
        ("ai_processing", "AI-Assisted Intake Synthesis", "AI structuring of pre-consultation notes for doctor review (non-diagnostic).", True),
        ("document_parsing", "Automated Clinical Document Parsing", "Extraction of laboratory values and biomarkers from uploaded medical documents.", True),
        ("doctor_sharing", "Pre-Consultation Sharing with Doctor", "Transmits intake summary to the attending physician prior to your appointment.", True),
        ("ayush_data", "Traditional AYUSH Assessment Processing", "Allows constitutional Prakriti, Agni, and Ayurvedic dietary analysis.", True),
        ("voice_processing", "Voice Intake Audio Processing", "Enables multilingual voice dictation and speech-to-text transcription.", True)
    ]

    updated_consents = {}
    for cat_key, cat_title, cat_desc, default_val in categories:
        rec = records.get(cat_key, {})
        if not rec:
            for k, v in records.items():
                if cat_key in k.lower() or (isinstance(v, dict) and cat_key in str(v.get("consent_category", "")).lower()):
                    rec = v
                    break
        curr_status = rec.get("status", "Granted") == "Granted" if isinstance(rec, dict) else True
        last_updated = str(rec.get("timestamp", "Default active") if isinstance(rec, dict) else "Default active")[:16]

        col_chk, col_info = st.columns([3, 1])
        with col_chk:
            val = st.checkbox(f"**{cat_title}**", value=curr_status, key=f"toggle_consent_{cat_key}")
            st.caption(cat_desc)
            updated_consents[f"{cat_key}_consent" if not cat_key.endswith("_consent") else cat_key] = val
        with col_info:
            status_color = "#14532D" if curr_status else "#000000"
            st.markdown(f"<span style='color: {status_color}; font-weight: 700; font-size: 0.82rem;'>● {rec.get('status', 'Granted')}</span>", unsafe_allow_html=True)
            st.caption(f"v{rec.get('version', '1.0')} • {last_updated}")
        st.markdown("<hr style='margin: 8px 0; border: 0; border-top: 1px solid #F1F5F9;'/>", unsafe_allow_html=True)

    col_save, col_withdraw = st.columns([1.5, 1.5])
    with col_save:
        if st.button(" Save Consent Preferences", type="primary", key="save_consent_prefs_btn"):
            updated_consents["patient_id"] = patient_id
            resp = update_patient_consent(patient_id, updated_consents)
            if resp.status_code == 200:
                st.success("Consent preferences updated successfully!")
                st.rerun()
            else:
                st.error("Failed to update consent preferences.")

    with col_withdraw:
        if st.button(" Withdraw All Optional Consents", key="withdraw_all_consents_btn"):
            withdrawn_payload = {
                "patient_id": patient_id,
                "storage_consent": True,
                "ai_processing_consent": False,
                "document_parsing_consent": False,
                "doctor_sharing_consent": False,
                "ayush_data_consent": False,
                "voice_processing_consent": False
            }
            update_patient_consent(patient_id, withdrawn_payload)
            st.warning("All optional consents withdrawn. Only essential storage remains active.")
            st.rerun()


# ==============================================================
# ACCESSIBILITY SETTINGS PAGE
# ==============================================================

def accessibility_settings_page(user):
    """
    Dedicated Accessibility and Display Settings.
    Supports Large Text Mode, High Contrast Mode, Audio Guided Mode, and Multilingual Selector.
    """
    patient_id = user.get("patient_id")
    lang = get_current_language()

    st.markdown(f"###  {t('accessibility_title', lang, 'Accessibility & Display Settings')}")
    st.caption("Customize display size, contrast, and voice-assisted interaction.")

    pref_resp = get_patient_preferences(patient_id) if patient_id else None
    prefs = pref_resp.json() if (pref_resp and pref_resp.status_code == 200) else {}

    large_text = st.toggle(
        "Large Text Mode (बड़ा टेक्स्ट मोड / பெரிய உரை முறை)",
        value=st.session_state.get("large_text_mode", prefs.get("large_text", False)),
        key="acc_large_text"
    )

    high_contrast = st.toggle(
        "High Contrast Mode (उच्च कंट्रास्ट मोड / அதிக மாறுபட்ட முறை)",
        value=st.session_state.get("high_contrast_mode", prefs.get("high_contrast", False)),
        key="acc_high_contrast"
    )

    audio_guided = st.toggle(
        "Audio Guided Mode (ऑडियो गाइडेड मोड / ஆடியோ வழிகாட்டல் முறை)",
        value=st.session_state.get("audio_guided_mode", prefs.get("audio_guided", True)),
        key="acc_audio_guided"
    )

    st.markdown("---")
    st.markdown("#### Preferred Application Language")
    render_language_selector(key="accessibility_language_selector")

    if st.button("Apply & Save Accessibility Settings", type="primary", key="save_acc_settings_btn"):
        st.session_state["large_text_mode"] = large_text
        st.session_state["high_contrast_mode"] = high_contrast
        st.session_state["audio_guided_mode"] = audio_guided

        if patient_id:
            pref_payload = {
                "patient_id": patient_id,
                "large_text": large_text,
                "high_contrast": high_contrast,
                "audio_guided": audio_guided,
                "language": get_current_language()
            }
            update_patient_preferences(patient_id, pref_payload)

        st.success("Accessibility settings saved!")
        st.rerun()


# ==============================================================
# PATIENT CARE PLANS PAGE
# ==============================================================

def patient_care_plans_page(user):
    """
    Renders active and historical Care Plans issued by doctors.
    Includes medications prescribed (scoped Allopathy & AYUSH), investigation orders, and scheduled follow-ups.
    Only visible post-consultation when the attending doctor has issued a care plan.
    """
    patient_id = user.get("patient_id")
    if not patient_id:
        st.error("Patient record missing.")
        return

    lang = get_current_language()
    st.markdown("### My Clinical Care Plans")
    st.caption("Personalized care plans and prescriptions issued by your attending physician.")

    plans_resp = get_care_plans(patient_id)
    plans = plans_resp.json() if (plans_resp and hasattr(plans_resp, "status_code") and plans_resp.status_code == 200) else []

    patients = load_db(PATIENTS_FILE)
    patient = patients.get(patient_id, {}) if isinstance(patients, dict) else {}

    # Merge with local patient care plans
    local_plans = patient.get("care_plans", [])
    if isinstance(local_plans, list):
        for lp in local_plans:
            if not any(p.get("id") == lp.get("id") for p in plans):
                plans.append(lp)

    if not plans:
        render_empty_state(
            title="No care plans yet",
            description="Once your consultation is complete, your doctor will generate a personalized care plan for you.",
            icon="document"
        )
        return

    for idx, p in enumerate(plans):
        render_prescribed_care_plan_card(p)

        # Audio narrator button with ElevenLabs TTS
        doc_name = p.get("doctor_name", "Physician")
        f_date = p.get("follow_up_date", "To be scheduled")
        meds = p.get("medications_prescribed", [])
        plan_speech = f"Care plan issued by Doctor {doc_name}. Scheduled follow-up on {f_date}. Prescribed medications include: {', '.join([str(m).replace('[ALLOPATHY]', '').replace('[AYUSH]', '') for m in meds[:3]])}."
        render_audio_narrator_button(plan_speech, label=" Listen to Care Plan Aloud")


def route_patient(page, user):
    patient_id = user.get("patient_id")
    page_clean = str(page).strip().lower()

    if page_clean in ("post auth choice", "post_auth_choice", "choice"):
        render_post_auth_choice(user)
        return

    if page_clean in ("dashboard", "home"):
        patient_dashboard_page(user)

    elif page_clean in ("case workspace", "case_workspace", "workspace"):
        case_workspace_page(user, role="Patient")

    elif page_clean in ("start case", "start my health case", "health case", "start health case", "case"):
        case_workspace_page(user, role="Patient")

    elif page_clean in ("record voice report", "voice report", "record report", "clinical assistant"):
        record_voice_report_page(user)

    elif page_clean in ("timeline", "my timeline"):
        if patient_id:
            timeline_page(patient_id)
        else:
            st.error("Patient ID is missing.")

    elif page_clean in ("clinical assessment", "assessment", "symptoms"):
        if patient_id:
            symptoms_medications_appointments_page(patient_id)
        else:
            st.error("Patient ID is missing.")

    elif page_clean in ("consultation", "consultations", "consultation preparation", "preparation", "prep"):
        consultation_page(user)

    elif page_clean in ("care plan", "care plans", "my care plan"):
        patient_care_plans_page(user)

    elif page_clean in ("patient inputs", "patient input", "inputs", "documents", "my documents", "document summary"):
        if patient_id:
            patient_inputs_page(patient_id)
        else:
            st.error("Patient ID is missing.")

    elif page_clean in ("chat with ai", "chat", "ai chat", "chatbot", "ask ai", "chat with medpath ai"):
        patient_chat_page(user)

    elif page_clean in ("clinical insights", "insights", "evidence graph", "clinical evidence graph", "clinical evidence", "evidence_graph", "graph"):
        if patient_id:
            patient, _ = get_patient_record(patient_id)
            render_clinical_insights_page(patient_id, patient, role="Patient")
        else:
            st.error("Patient ID is missing.")

    elif page_clean in ("profile", "my profile"):
        patient_profile_page(user)

    elif page_clean in ("settings", "account settings", "preferences"):
        patient_settings_page(user)

    elif page_clean in ("privacy & consent", "consent", "privacy"):
        privacy_consent_page(user)

    elif page_clean in ("accessibility settings", "accessibility"):
        accessibility_settings_page(user)

    elif page_clean == "alerts":
        if patient_id:
            alerts_page(patient_id)
        else:
            st.error("Patient ID is missing.")

    else:
        patient_dashboard_page(user)


# ==============================================================
# DOCTOR NOTES PAGE
# ==============================================================

def doctor_notes_page(user):
    st.markdown("## Doctor Notes")
    st.caption("Record and review clinical notes for the selected patient.")

    patients = load_db(PATIENTS_FILE)
    if not patients:
        empty_state("No patients available in the system.")
        return

    patient_options = {}
    for pid, p in patients.items():
        pname = p.get("name", "Unknown Patient")
        label = f"{pname} ({pid})"
        patient_options[label] = pid

    curr_pid = st.session_state.get("selected_patient_id")
    curr_index = 0
    if curr_pid and curr_pid in patients:
        for idx, (lbl, pid) in enumerate(patient_options.items()):
            if pid == curr_pid:
                curr_index = idx
                break

    selected_label = st.selectbox(
        "Select Patient",
        options=list(patient_options.keys()),
        index=curr_index,
        key="doctor_notes_patient_selector"
    )

    selected_patient_id = patient_options[selected_label]
    st.session_state["selected_patient_id"] = selected_patient_id
    patient = patients.get(selected_patient_id, {})

    st.markdown(f"###  {patient.get('name', 'Patient')}")
    st.caption(f"Patient ID: {selected_patient_id}")

    st.markdown("#### Clinical Note")
    note_input_key = f"doctor_clinical_note_input_{selected_patient_id}"
    clinical_note_text = st.text_area(
        label="Clinical Note",
        label_visibility="collapsed",
        placeholder="Enter clinical observations, assessment, follow-up plan, treatment notes, or other relevant information...",
        height=140,
        key=note_input_key
    )

    if st.button(" Save Notes", key=f"btn_save_doctor_notes_{selected_patient_id}"):
        if clinical_note_text.strip():
            author_name = user.get("full_name") or user.get("name") or user.get("email") or "Doctor"
            now_iso = datetime.now().isoformat()

            new_note = {
                "id": str(uuid.uuid4())[:8],
                "text": clinical_note_text.strip(),
                "author": author_name,
                "created_at": now_iso
            }

            if "doctor_notes_history" not in patient or not isinstance(patient["doctor_notes_history"], list):
                patient["doctor_notes_history"] = []

            # Migrate any legacy single doctor_notes string
            if patient.get("doctor_notes") and not patient["doctor_notes_history"]:
                patient["doctor_notes_history"].append({
                    "id": "legacy_note",
                    "text": patient["doctor_notes"],
                    "author": author_name,
                    "created_at": patient.get("createdAt", now_iso)
                })

            patient["doctor_notes_history"].insert(0, new_note)
            patient["doctor_notes"] = clinical_note_text.strip()
            patients[selected_patient_id] = patient
            save_db(PATIENTS_FILE, patients)

            st.success("Doctor note saved successfully!")
            st.rerun()
        else:
            st.warning("Please enter some clinical notes before saving.")

    st.markdown("---")
    st.markdown("#### Saved Notes")

    notes_history = patient.get("doctor_notes_history", [])
    if not notes_history and patient.get("doctor_notes"):
        notes_history = [{
            "id": "legacy_note",
            "text": patient.get("doctor_notes"),
            "author": "Doctor",
            "created_at": patient.get("createdAt", datetime.now().isoformat())
        }]

    if notes_history:
        for note in notes_history:
            text_content = note.get("text", "")
            author = note.get("author", "Doctor")
            created_at = note.get("created_at", "")

            md_html(f"""
                <div style="
                    background: #F8FAFC;
                    border: 1px solid #E2E8F0;
                    border-radius: 8px;
                    padding: 16px 18px;
                    margin-bottom: 12px;
                ">
                    <div style="font-size: 14px; color: #1E293B; margin-bottom: 10px; line-height: 1.5; white-space: pre-wrap;">{text_content}</div>
                    <div style="display: flex; justify-content: space-between; font-size: 12px; color: #64748B; border-top: 1px solid #EDF2F7; padding-top: 8px;">
                        <span> <b>Saved by:</b> {author}</span>
                        <span> <b>Last updated:</b> {created_at}</span>
                    </div>
                </div>
                """)
    else:
        st.info("No saved notes for this patient yet.")

    # ==========================================================
    # PATIENT-AWARE AI CHAT ASSISTANT SECTION
    # ==========================================================
    st.markdown("---")
    st.markdown(f"###  Chat with MedPath AI — Patient: {patient.get('name', 'Patient')} ({selected_patient_id})")
    st.caption("Ask questions, request summaries, or verify clinical evidence grounded strictly in this patient's record.")

    # Initialize per-patient chat history
    if "doctor_patient_chat_history" not in st.session_state:
        st.session_state["doctor_patient_chat_history"] = {}

    patient_chat_history = st.session_state["doctor_patient_chat_history"].setdefault(selected_patient_id, [])

    # Header action: Clear Chat
    c_chat_header, c_clear_btn = st.columns([4, 1])
    with c_clear_btn:
        if st.button(" Clear Chat", key=f"clear_chat_{selected_patient_id}"):
            st.session_state["doctor_patient_chat_history"][selected_patient_id] = []
            st.rerun()

    # Chat history display container
    chat_container = st.container()
    with chat_container:
        if not patient_chat_history:
            md_html(f"""
                <div style="
                    background: #F1F5F9;
                    border: 1px dashed #CBD5E1;
                    border-radius: 8px;
                    padding: 20px;
                    text-align: center;
                    color: #64748B;
                    margin-bottom: 16px;
                ">
                     No messages yet for {patient.get('name', 'this patient')}. Try asking:
                    <br><br>
                    <i>• "hemoglobin" or "Hb" — exact lab value</i><br>
                    <i>• "CBC" — full blood count panel</i><br>
                    <i>• "platelet count" — shows all documented values &amp; sources</i><br>
                    <i>• "symptoms" — all documented symptoms</i><br>
                    <i>• "medications"</i><br>
                    <i>• "Does this patient have anemia?" — clinical interpretation</i><br>
                    <i>• "What is anemia?" — medical knowledge</i><br>
                    <i>• "summary" — clinical overview</i>
                </div>
                """)
        else:
            for msg in patient_chat_history:
                role = msg.get("role")
                content = msg.get("content", "")
                ts = msg.get("timestamp", "")
                
                if role == "user":
                    with st.chat_message("user"):
                        st.markdown(content)
                        if ts:
                            st.caption(f"Sent at {ts}")
                else:
                    with st.chat_message("assistant"):
                        if content and content.strip():
                            st.markdown(content)
                        else:
                            st.warning("No answer text returned.")
                        if ts:
                            st.caption(f"MedPath AI • {ts}")

    # Chat Input Box
    st.markdown("#### Ask MedPath AI")
    
    # Store draft question in session state
    draft_key = f"chat_draft_input_{selected_patient_id}"
    if draft_key not in st.session_state:
        st.session_state[draft_key] = ""

    # Check for retry trigger
    retry_key = f"chat_retry_trigger_{selected_patient_id}"
    if st.session_state.get(retry_key):
        st.session_state[draft_key] = st.session_state.pop(retry_key)

    with st.form(key=f"patient_chat_form_{selected_patient_id}", clear_on_submit=True):
        user_question = st.text_input(
            label="Type your question about this patient",
            value=st.session_state[draft_key],
            placeholder=f"e.g. 'hemoglobin', 'platelet count', 'CBC', 'symptoms', 'Does this patient have anemia?', 'summary'...",
            key=f"input_field_{selected_patient_id}"
        )
        
        c_send, c_dummy = st.columns([1, 4])
        with c_send:
            submitted = st.form_submit_button(" Send", type="primary")

    if submitted and user_question.strip():
        now_time = datetime.now().strftime("%H:%M:%S")
        question_text = user_question.strip()
        
        # Add user message to history
        patient_chat_history.append({
            "role": "user",
            "content": question_text,
            "timestamp": now_time
        })
        st.session_state[draft_key] = ""
        st.session_state.pop(f"input_field_{selected_patient_id}", None)

        # Call backend API
        with st.spinner(" MedPath AI is analyzing patient record..."):
            payload = {
                "patient_id": selected_patient_id,
                "question": question_text,
                "role": "Doctor",
                "conversation_history": [
                    {"role": m["role"], "content": m["content"]}
                    for m in patient_chat_history[:-1]
                ]
            }
            res = send_patient_chat(selected_patient_id, payload)
            
            if res and hasattr(res, "status_code") and res.status_code == 200:
                answer = res.json().get("answer", "").strip() if hasattr(res, "json") else ""
                if not answer:
                    answer = "That information is not documented in this patient's record."
                
                patient_chat_history.append({
                    "role": "assistant",
                    "content": answer,
                    "timestamp": datetime.now().strftime("%H:%M:%S")
                })
                st.session_state["doctor_patient_chat_history"][selected_patient_id] = patient_chat_history
                st.rerun()
            else:
                err_detail = "Unknown connection error"
                if res and hasattr(res, "json"):
                    try:
                        err_detail = res.json().get("detail", res.text)
                    except Exception:
                        err_detail = getattr(res, "text", str(res))
                elif res and hasattr(res, "text"):
                    err_detail = res.text

                # Pop user message so it isn't orphaned
                patient_chat_history.pop()
                st.session_state[draft_key] = question_text
                
                st.error(f"AI analysis failed: {err_detail}")
                if st.button(" Retry Question", key=f"retry_btn_{selected_patient_id}"):
                    st.session_state[retry_key] = question_text
                    st.rerun()


# ==============================================================
# DOCTOR ROUTER
# ==============================================================

def route_doctor(page, user):
    page_clean = str(page).strip().lower()

    if page_clean in ("dashboard", "home", "clinical review", "clinical cockpit", "case cockpit"):
        doctor_dashboard_page(user)

    elif page_clean in ("case workspace", "case_workspace", "workspace"):
        case_workspace_page(user, role="Doctor")

    elif page_clean in ("patients", "search patient", "patient directory"):
        doctor_patients_page(user)

    elif page_clean in ("clinical insights", "insights", "clinical evidence graph", "evidence graph", "clinical evidence"):
        patient_id = st.session_state.get("selected_patient_id")
        if patient_id:
            patient, _ = get_patient_record(patient_id)
            render_clinical_insights_page(patient_id, patient, role="Doctor")
        else:
            render_empty_state("No Patient Selected", "Select a patient from the Dashboard or Patients directory to inspect their Clinical Insights.", icon="chart")

    elif page_clean == "timeline":
        patient_id = st.session_state.get("selected_patient_id")
        if patient_id:
            timeline_page(patient_id, editable=False)
        else:
            render_empty_state("No Patient Selected", "Select a patient from the Dashboard first to view their health timeline.", icon="time")

    elif page_clean in ("patient inputs", "patient input", "inputs", "documents"):
        patient_id = st.session_state.get("selected_patient_id")
        if patient_id:
            patient_inputs_page(patient_id, editable=True)
        else:
            render_empty_state("No Patient Selected", "Select a patient from the Dashboard first to view patient inputs.", icon="document")

    elif page_clean == "notes":
        doctor_notes_page(user)

    elif page_clean == "alerts":
        patient_id = st.session_state.get("selected_patient_id")
        if patient_id:
            alerts_page(patient_id)
        else:
            render_empty_state("No Patient Selected", "Select a patient from the Dashboard first to inspect clinical alerts.", icon="alert")

    elif page_clean in ("profile", "my profile"):
        doctor_profile_page(user)

    else:
        doctor_dashboard_page(user)



# ==============================================================
# CHW NOTES PAGE
# ==============================================================

def chw_notes_page(user):
    st.markdown("## CHW Notes")
    st.caption("Record and review clinical notes for the selected patient.")

    patients = load_db(PATIENTS_FILE)
    if not patients:
        empty_state("No patients available in the system.")
        return

    patient_options = {}
    for pid, p in patients.items():
        pname = p.get("name", "Unknown Patient")
        label = f"{pname} ({pid})"
        patient_options[label] = pid

    curr_pid = st.session_state.get("selected_patient_id")
    curr_index = 0
    if curr_pid and curr_pid in patients:
        for idx, (lbl, pid) in enumerate(patient_options.items()):
            if pid == curr_pid:
                curr_index = idx
                break

    selected_label = st.selectbox(
        "Select Patient",
        options=list(patient_options.keys()),
        index=curr_index,
        key="chw_notes_patient_selector"
    )

    selected_patient_id = patient_options[selected_label]
    st.session_state["selected_patient_id"] = selected_patient_id
    patient = patients.get(selected_patient_id, {})

    st.markdown(f"###  {patient.get('name', 'Patient')}")
    st.caption(f"Patient ID: {selected_patient_id}")

    st.markdown("#### Clinical Note")
    note_input_key = f"chw_clinical_note_input_{selected_patient_id}"
    clinical_note_text = st.text_area(
        label="Clinical Note",
        label_visibility="collapsed",
        placeholder="Enter clinical observations, assessment, follow-up plan, treatment notes, or other relevant information...",
        height=140,
        key=note_input_key
    )

    if st.button(" Save Notes", key=f"btn_save_chw_notes_{selected_patient_id}"):
        if clinical_note_text.strip():
            author_name = user.get("full_name") or user.get("name") or user.get("email") or "CHW"
            now_iso = datetime.now().isoformat()

            new_note = {
                "id": str(uuid.uuid4())[:8],
                "text": clinical_note_text.strip(),
                "author": author_name,
                "created_at": now_iso
            }

            if "doctor_notes_history" not in patient or not isinstance(patient["doctor_notes_history"], list):
                patient["doctor_notes_history"] = []

            # Migrate any legacy single doctor_notes string
            if patient.get("doctor_notes") and not patient["doctor_notes_history"]:
                patient["doctor_notes_history"].append({
                    "id": "legacy_note",
                    "text": patient["doctor_notes"],
                    "author": author_name,
                    "created_at": patient.get("createdAt", now_iso)
                })

            patient["doctor_notes_history"].insert(0, new_note)
            patient["doctor_notes"] = clinical_note_text.strip()
            patients[selected_patient_id] = patient
            save_db(PATIENTS_FILE, patients)

            st.success("Clinical note saved successfully!")
            st.rerun()
        else:
            st.warning("Please enter some clinical notes before saving.")

    st.markdown("---")
    st.markdown("#### Saved Notes")

    notes_history = patient.get("doctor_notes_history", [])
    if not notes_history and patient.get("doctor_notes"):
        notes_history = [{
            "id": "legacy_note",
            "text": patient.get("doctor_notes"),
            "author": "Clinical Staff",
            "created_at": patient.get("createdAt", datetime.now().isoformat())
        }]

    if notes_history:
        for note in notes_history:
            text_content = note.get("text", "")
            author = note.get("author", "Clinical Staff")
            created_at = note.get("created_at", "")

            md_html(f"""
                <div style="
                    background: #F8FAFC;
                    border: 1px solid #E2E8F0;
                    border-radius: 8px;
                    padding: 16px 18px;
                    margin-bottom: 12px;
                ">
                    <div style="font-size: 14px; color: #1E293B; margin-bottom: 10px; line-height: 1.5; white-space: pre-wrap;">{text_content}</div>
                    <div style="display: flex; justify-content: space-between; font-size: 12px; color: #64748B; border-top: 1px solid #EDF2F7; padding-top: 8px;">
                        <span> <b>Saved by:</b> {author}</span>
                        <span> <b>Last updated:</b> {created_at}</span>
                    </div>
                </div>
                """)
    else:
        st.info("No saved notes for this patient yet.")


# ==============================================================
# CHW ROUTER
# ==============================================================

def route_chw(
    page,
    user,
):
    lang = get_current_language()
    scoped_patients = get_chw_scoped_patients(user)
    
    # Normalize page name
    page_clean = str(page).strip().lower()

    if page_clean in ("dashboard", "home"):
        chw_dashboard_page(user)

    elif page_clean in ("case registration", "case-taking", "assisted case-taking", "assisted case taking"):
        chw_case_registration_page(user, lang=lang)

    elif page_clean in ("clinical insights", "clinical evidence", "clinical evidence graph", "evidence", "evidence graph"):
        if scoped_patients:
            curr_pid = st.session_state.get("selected_patient_id")
            curr_idx = 0
            patient_opts = {f"{p.get('name', 'Unknown')} ({p_id})": p_id for p_id, p in scoped_patients.items()}
            if curr_pid and curr_pid in scoped_patients:
                for idx, (lbl, pid) in enumerate(patient_opts.items()):
                    if pid == curr_pid:
                        curr_idx = idx
                        break

            choice = st.selectbox(
                "Select Assisted Patient for Clinical Insights",
                list(patient_opts.keys()),
                index=curr_idx,
                key="chw_insights_patient_selector"
            )
            sel_pid = patient_opts[choice]
            st.session_state["selected_patient_id"] = sel_pid
            render_clinical_insights_page(sel_pid, scoped_patients[sel_pid], role="CHW")
        else:
            render_empty_state("No Patients Registered", "Register a patient first to view their Clinical Insights.", icon="chart")

    elif page_clean in ("patients", "search patient"):
        chw_patients_page(user)

    elif page_clean == "add patient":
        doctor_add_patient_form(chw_user=user)

    elif page_clean in ("patient inputs", "patient input", "inputs", "documents"):
        if scoped_patients:
            curr_pid = st.session_state.get("selected_patient_id")
            curr_idx = 0
            patient_opts = {f"{p.get('name', 'Unknown')} ({p_id})": p_id for p_id, p in scoped_patients.items()}
            if curr_pid and curr_pid in scoped_patients:
                for idx, (lbl, pid) in enumerate(patient_opts.items()):
                    if pid == curr_pid:
                        curr_idx = idx
                        break

            choice = st.selectbox(
                "Select Patient for Patient Inputs",
                list(patient_opts.keys()),
                index=curr_idx,
                key="chw_docs_patient_selector"
            )
            sel_pid = patient_opts[choice]
            st.session_state["selected_patient_id"] = sel_pid
            patient_inputs_page(sel_pid)
        else:
            render_empty_state("No Patients Registered", "Register a patient first to manage patient inputs.", icon="document")

    elif page_clean == "notes":
        chw_notes_page(user)

    elif page_clean == "timeline":
        if scoped_patients:
            curr_pid = st.session_state.get("selected_patient_id")
            curr_idx = 0
            patient_opts = {f"{p.get('name', 'Unknown')} ({p_id})": p_id for p_id, p in scoped_patients.items()}
            if curr_pid and curr_pid in scoped_patients:
                for idx, (lbl, pid) in enumerate(patient_opts.items()):
                    if pid == curr_pid:
                        curr_idx = idx
                        break

            choice = st.selectbox(
                "Select Patient for Timeline",
                list(patient_opts.keys()),
                index=curr_idx,
                key="chw_timeline_patient_selector"
            )
            sel_pid = patient_opts[choice]
            st.session_state["selected_patient_id"] = sel_pid
            timeline_page(sel_pid)
        else:
            render_empty_state("No Patients Registered", "Register a patient first to view their health timeline.", icon="time")

    elif page_clean == "alerts":
        if scoped_patients:
            curr_pid = st.session_state.get("selected_patient_id")
            curr_idx = 0
            patient_opts = {f"{p.get('name', 'Unknown')} ({p_id})": p_id for p_id, p in scoped_patients.items()}
            if curr_pid and curr_pid in scoped_patients:
                for idx, (lbl, pid) in enumerate(patient_opts.items()):
                    if pid == curr_pid:
                        curr_idx = idx
                        break

            choice = st.selectbox(
                "Select Patient for Alerts",
                list(patient_opts.keys()),
                index=curr_idx,
                key="chw_alerts_patient_selector"
            )
            sel_pid = patient_opts[choice]
            st.session_state["selected_patient_id"] = sel_pid
            alerts_page(sel_pid)
        else:
            render_empty_state("No Patients Registered", "Register a patient first to monitor clinical alerts.", icon="alert")

    elif page_clean in ("profile", "my profile"):
        st.markdown(
            '<div class="mp-card"><h4>CHW Profile</h4>',
            unsafe_allow_html=True,
        )
        st.write(f"**Name:** {user.get('full_name', '-')}")
        st.write(f"**Email:** {user.get('email', '-')}")
        st.write(f"**Employee ID:** {user.get('employee_id', '-')}")
        st.write(f"**Organization:** {user.get('organization', '-')}")
        st.write(f"**Region:** {user.get('region', '-')}")
        st.markdown("</div>", unsafe_allow_html=True)

    elif page_clean in ("my letters", "letters", "referral letters"):
        chw_letters_page(user)

    elif page_clean in ("settings", "workspace settings"):
        chw_settings_page(user)

    else:
        chw_dashboard_page(user)


# ==============================================================
# MAIN
# ==============================================================

def render_global_voice_assist():
    lang_map = {"en": "en-IN", "ta": "ta-IN", "hi": "hi-IN"}
    lang = get_current_language()
    tts_lang = lang_map.get(lang, "en-IN")
    enabled = st.session_state.get("audio_guided_mode", True)

    st.markdown(
        f"""<script>
(function() {{
    window.__medpathVoiceLang = "{tts_lang}";
    window.__medpathVoiceEnabled = {"true" if enabled else "false"};
    function medpathSpeak(text) {{
        if (!window.__medpathVoiceEnabled || !text) return;
        try {{
            window.speechSynthesis.cancel();
            var msg = new SpeechSynthesisUtterance(text.trim().slice(0, 180));
            msg.lang = window.__medpathVoiceLang; msg.rate = 0.95;
            window.speechSynthesis.speak(msg);
        }} catch (e) {{}}
    }}
    if (!window.__medpathVoiceBound) {{
        window.__medpathVoiceBound = true;
        document.addEventListener("click", function(ev) {{
            var el = ev.target.closest('button, [role="button"], [role="checkbox"], [role="radio"], [role="option"], label, .stCheckbox, [data-baseweb="tag"], [data-baseweb="radio"], [data-baseweb="checkbox"]');
            if (!el) return;
            var text = (el.innerText || el.textContent || "").trim();
            if (text) medpathSpeak(text);
        }}, true);
    }}
}})();
</script>""",
        unsafe_allow_html=True,
    )


def main():

    init_session_state()

    inject_clinical_design_system()

    # ----------------------------------------------------------
    # NOT LOGGED IN
    # ----------------------------------------------------------

    if not st.session_state.auth:

        login_page()

        return

    # ----------------------------------------------------------
    # LOAD USER FROM FASTAPI
    # ----------------------------------------------------------

    user = current_user()

    if user is None:

        st.session_state.auth = False
        st.session_state.user_id = None
        st.session_state.user = None
        st.session_state.role = None
        st.session_state.page = "login"

        st.warning(
            "Your session has expired. Please sign in again."
        )

        st.rerun()

        return

    # ----------------------------------------------------------
    # KEEP PATIENT RECORD AVAILABLE
    # ----------------------------------------------------------

    if str(user.get("role", "")).strip().lower() == "patient":

        ensure_patient_record(user)

    # ----------------------------------------------------------
    # GET ROLE SAFELY
    # ----------------------------------------------------------

    role = str(user.get("role", "")).strip().lower()

    # Keep session state consistent
    st.session_state.role = role

    # ----------------------------------------------------------
    # SIDEBAR
    # ----------------------------------------------------------

    sidebar_nav()

    page = st.session_state.get(
        "page",
        "dashboard",
    )

    # ----------------------------------------------------------
    # ROUTING
    # ----------------------------------------------------------

    if role == "patient":

        route_patient(
            page,
            user,
        )

    elif role == "doctor":

        route_doctor(
            page,
            user,
        )

    elif role == "chw":

        route_chw(
            page,
            user,
        )

    else:

        st.error(
            f"Unknown user role: {user.get('role')}"
        )


# ==============================================================
# START APPLICATION
# ==============================================================

if __name__ == "__main__":
    main()