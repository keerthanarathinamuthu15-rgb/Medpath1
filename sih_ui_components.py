"""
MedPath — SIH26047 UI Components & Pathway-First Intake System
Ministry of Ayush / All India Institute of Ayurveda (AIIA)
Strict 4-Color Palette: #DADFDC, #14532D, #000000, #FFFFFF
Zero raw dict/JSON output. Zero emojis in strings.
"""

import json
import os
import re
import uuid
from datetime import datetime, date
from typing import Dict, List, Any, Optional
import streamlit as st

from i18n_system import t, get_current_language
from data_normalization import display_value, normalize_response, normalize_list, extract_symptoms, extract_medications, extract_timeline, extract_care_plans, extract_documents
from clinical_ui_system import (
    map_transcript_to_symptoms,
    md_html,
    get_icon,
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
    render_voice_input_widget,
    render_audio_narrator_button,
    render_loading_state,
    render_longitudinal_what_changed,
    inject_clinical_design_system,
    inject_accessibility_styles,
)
from api_client import (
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
    get_patient_longitudinal_patterns,
    get_patient_evidence_graph,
    get_patient_care_gaps,
    get_patient_triage,
    create_hospital_referral,
    get_hospital_referrals,
    save_ayush_assessment,
    get_latest_ayush_assessment,
    get_registered_doctors,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PATIENTS_FILE = os.path.join(DATA_DIR, "patients.json")


def load_db(path):
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_patient_record(patient_id, record, patients=None):
    if not patient_id:
        return
    if patients is None:
        patients = load_db(PATIENTS_FILE)
    patients[patient_id] = record
    try:
        os.makedirs(os.path.dirname(PATIENTS_FILE), exist_ok=True)
        with open(PATIENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(patients, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ============================================================
# PATHWAY SELECTION SCREEN (§4.6, §5.3)
# ============================================================

def render_pathway_selection_card(active_pathway: Optional[str] = None, lang: str = "en", key_prefix: str = "pathway"):
    """
    Renders two large interactive cards for explicit pathway selection:
    [ Allopathic Medicine ] and [ Ayurvedic / AYUSH Holistic ]
    """
    md_html(f"""
        <div style="text-align: center; margin: 10px 0 24px 0;">
            <h3 style="color: #14532D; font-weight: 800; margin-bottom: 6px;">
                {t('select_pathway', lang, 'Select Treatment Pathway')}
            </h3>
            <div style="font-size: 0.92rem; color: #000000;">
                Choose the clinical pathway for this case registration. Questionnaire and doctor routing will adjust accordingly.
            </div>
        </div>
        """)

    c1, c2 = st.columns(2)
    chosen_pathway = active_pathway

    with c1:
        is_allo = (active_pathway == "allopathy")
        border_allo = "3px solid #14532D" if is_allo else "1.5px solid #14532D"
        bg_allo = "#FFFFFF"
        md_html(f"""
            <div style="background: {bg_allo}; border: {border_allo}; border-radius: 12px; padding: 22px; height: 180px; display: flex; flex-direction: column; justify-content: space-between; box-shadow: 0 2px 4px rgba(32, 87, 91, 0.08);">
                <div>
                    <div style="font-size: 1.2rem; font-weight: 800; color: #14532D; margin-bottom: 6px; display: flex; align-items: center; gap: 8px;">
                        {get_icon('microscope', size=22, color='#14532D')}
                        <span>{t('pathway_allopathy', lang, 'Allopathic Medicine')}</span>
                    </div>
                    <div style="font-size: 0.86rem; color: #000000; line-height: 1.45;">
                        {t('pathway_allopathy_desc', lang, 'Standard clinical diagnosis, pharmaceuticals, and modern medical review.')}
                    </div>
                </div>
            </div>
            """)
        st.write("")
        if st.button(
            f"Select Allopathic Pathway",
            type="primary" if is_allo else "secondary",
            key=f"{key_prefix}_btn_allopathy",
            use_container_width=True
        ):
            chosen_pathway = "allopathy"

    with c2:
        is_ayush = (active_pathway == "ayush")
        border_ayush = "3px solid #14532D" if is_ayush else "1.5px solid #14532D"
        bg_ayush = "#FFFFFF"
        md_html(f"""
            <div style="background: {bg_ayush}; border: {border_ayush}; border-radius: 12px; padding: 22px; height: 180px; display: flex; flex-direction: column; justify-content: space-between; box-shadow: 0 2px 4px rgba(32, 87, 91, 0.08);">
                <div>
                    <div style="font-size: 1.2rem; font-weight: 800; color: #14532D; margin-bottom: 6px; display: flex; align-items: center; gap: 8px;">
                        {get_icon('ayush_leaf', size=22, color='#14532D')}
                        <span>{t('pathway_ayush', lang, 'Ayurvedic / AYUSH Holistic')}</span>
                    </div>
                    <div style="font-size: 0.86rem; color: #000000; line-height: 1.45;">
                        {t('pathway_ayush_desc', lang, 'Traditional constitution analysis (Prakriti/Agni), herbal formulations, and holistic regimen.')}
                    </div>
                </div>
            </div>
            """)
        st.write("")
        if st.button(
            f"Select AYUSH Pathway",
            type="primary" if is_ayush else "secondary",
            key=f"{key_prefix}_btn_ayush",
            use_container_width=True
        ):
            chosen_pathway = "ayush"

    return chosen_pathway


# ============================================================
# 1. "START CASE" / CASE REGISTRATION (PATIENT SIDE §5.3–5.6)
# ============================================================


def render_case_registration_brief_report(summary: Dict[str, Any], lang: str = "en"):
    """Renders formatted Case Registration Brief Report with Token Number."""
    token = summary.get("token_number", "TK-2026-0001")
    pname = summary.get("patient_name", "Patient")
    pid = summary.get("patient_id", "")
    pathway = summary.get("pathway", "Allopathy")
    chief = summary.get("chief_complaint", "-")
    symptoms = summary.get("symptoms", [])
    sym_str = ", ".join(symptoms) if isinstance(symptoms, list) else str(symptoms)
    doc = summary.get("assigned_doctor", "Attending Physician")
    reg_at = summary.get("registered_at", datetime.now().strftime("%Y-%m-%d %H:%M"))
    status = summary.get("status", "Registered & Queued")

    md_html(f"""
    <div class="clinical-card" style="border: 2px solid #14532D; border-top: 6px solid #14532D; background: #FFFFFF; padding: 22px; border-radius: 12px; margin: 16px 0;">
        <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1.5px solid #DADFDC; padding-bottom: 12px; margin-bottom: 16px;">
            <div>
                <h3 style="color: #14532D; margin: 0; font-size: 1.25rem; font-weight: 800;">Case Registration Brief Report</h3>
                <span style="font-size: 0.85rem; color: #5A7375;">Clinical Intake Confirmation • {pathway} Pathway</span>
            </div>
            <div style="background: #14532D; color: #FFFFFF; padding: 6px 14px; border-radius: 8px; font-weight: 800; font-size: 0.95rem; letter-spacing: 0.5px;">
                Token #{token}
            </div>
        </div>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px;">
            <div style="background: #F8FAFC; border: 1px solid #DADFDC; border-radius: 8px; padding: 12px;">
                <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Patient Information</div>
                <div style="font-size: 1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{pname}</div>
                <div style="font-size: 0.84rem; color: #333333; margin-top: 2px;">ID: <b>{pid}</b> • Registered: {reg_at}</div>
            </div>
            <div style="background: #F8FAFC; border: 1px solid #DADFDC; border-radius: 8px; padding: 12px;">
                <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Attending Clinical Team</div>
                <div style="font-size: 1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{doc}</div>
                <div style="font-size: 0.84rem; color: #333333; margin-top: 2px;">Status: <span style="background: #DCFCE7; color: #15803D; font-weight: 700; padding: 2px 6px; border-radius: 4px;">{status}</span></div>
            </div>
        </div>

        <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 8px; padding: 14px; margin-bottom: 12px;">
            <div style="font-size: 0.82rem; font-weight: 700; color: #14532D; margin-bottom: 4px;">PRIMARY CHIEF COMPLAINT</div>
            <div style="font-size: 0.94rem; color: #111111; font-weight: 600;">{chief}</div>
            {f'<div style="font-size: 0.86rem; color: #5A7375; margin-top: 6px;"><b>Associated Symptoms:</b> {sym_str}</div>' if sym_str else ''}
        </div>
    </div>
    """)


def start_health_case_page(user: dict, is_chw_assisted: bool = False, target_patient_id: str = None):
    """
    Pathway-First Case Intake System for Patients (§5.3–5.6):
    - Pathway Selection: Allopathic vs. AYUSH (explicit cards)
    - Pathway-specific intake forms (no cross-contamination)
    - Doctor routing filtered by pathway
    - Case type persistence across navigation
    """
    patient_id = target_patient_id or user.get("patient_id")
    if not patient_id:
        st.error("Patient record is missing. Please register or sign in first.")
        return

    patients = load_db(PATIENTS_FILE)
    patient_record = patients.get(patient_id, {})
    lang = get_current_language()

    # Check if a case was recently registered and display brief report
    summary_key = f"case_registered_summary_{patient_id}"
    if st.session_state.get(summary_key):
        render_case_registration_brief_report(st.session_state[summary_key], lang=lang)
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            if st.button("Go to My Dashboard", type="primary", use_container_width=True, key=f"btn_go_dash_{patient_id}"):
                st.session_state.page = "Dashboard"
                st.rerun()
        with col_c2:
            if st.button("Register Another Case / Update", key=f"btn_reg_another_{patient_id}", use_container_width=True):
                del st.session_state[summary_key]
                st.rerun()
        return

    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.5rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('medpath_brand_mark', size=28)}
                    <span>{t('nav_start_case', lang, 'Start Case')}</span>
                </h2>
                <div style="color: #000000; font-size: 0.88rem; margin-top: 2px;">Structured clinical intake & consultation registration</div>
            </div>
            <div style="text-align: right;">
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 4px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                    Patient ID: {patient_id}
                </span>
            </div>
        </div>
        """)

    # 1. Determine Pathway
    current_pathway = patient_record.get("case_type") or st.session_state.get(f"case_type_{patient_id}")
    
    if not current_pathway:
        selected_pathway = render_pathway_selection_card(active_pathway=None, lang=lang, key_prefix=f"pat_path_{patient_id}")
        if selected_pathway:
            st.session_state[f"case_type_{patient_id}"] = selected_pathway
            patient_record["case_type"] = selected_pathway
            save_patient_record(patient_id, patient_record, patients)
            st.rerun()
        return

    # Pathway Header Banner with change option
    pathway_title = t("pathway_allopathy", lang, "Allopathic Medicine") if current_pathway == "allopathy" else t("pathway_ayush", lang, "Ayurvedic / AYUSH Holistic")
    icon_name = "microscope" if current_pathway == "allopathy" else "ayush_leaf"

    md_html(f"""
        <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 10px; padding: 12px 18px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 10px;">
                {get_icon(icon_name, size=22, color='#14532D')}
                <div>
                    <span style="font-size: 0.78rem; font-weight: 700; color: #14532D; text-transform: uppercase;">{t('active_treatment_path', lang, 'Active Treatment Path')}</span>
                    <div style="font-size: 1.05rem; font-weight: 800; color: #14532D;">{pathway_title}</div>
                </div>
            </div>
        </div>
        """)

    if st.button("Change Treatment Pathway", key=f"btn_change_path_{patient_id}"):
        patient_record["case_type"] = None
        st.session_state[f"case_type_{patient_id}"] = None
        save_patient_record(patient_id, patient_record, patients)
        st.rerun()

    # -------------------------------------------------------------
    # 2. ALLOPATHIC INTAKE FORM (§5.4)
    # -------------------------------------------------------------
    if current_pathway == "allopathy":
                # Fix 5: Voice-first intake section pre-filling form
        with st.expander(t("voice_guided_intake", lang, "Answer by Voice Instead (recommended for visually impaired patients)"), expanded=False):
            chief_q = t("q_chief_complaint", lang, "What is the main problem or reason for your visit today?")
            render_audio_narrator_button(chief_q, lang=lang)
            voice_chief = render_voice_input_widget(
                label=t("section_chief_complaint", lang, "Presenting Complaint"),
                key=f"voice_chief_{patient_id}",
                default_text=patient_record.get("chief_complaint", ""),
                language=lang,
            )
            symptoms_q = t("q_associated_symptoms", lang, "Which symptoms are you experiencing? You can just say a word like 'fever' or 'cough'.")
            render_audio_narrator_button(symptoms_q, lang=lang)
            voice_symptoms = render_voice_input_widget(
                label=t("section_associated_symptoms", lang, "Associated Symptoms"),
                key=f"voice_symptoms_{patient_id}",
                language=lang,
                symptom_matching=True,
            )

        voice_matched_symptoms = st.session_state.get(f"voice_symptoms_{patient_id}_matched_symptoms", [])

        with st.form("patient_allopathy_intake_form"):
            # Section 1: Presenting Complaint
            st.markdown(f"#### 1. {t('section_chief_complaint', lang, 'Presenting Complaint')}")
            default_chief = voice_chief.strip() if voice_chief else patient_record.get("chief_complaint", "")
            c_chief = st.text_input(t("lbl_primary_chief_complaint", lang, "Primary Chief Complaint / Reason for Case"), value=default_chief)
            c_syms = st.text_area(t("lbl_main_symptoms", lang, "Main Symptoms & Body Location"), placeholder="Describe exact symptoms, location, and pain characteristics...")
            
            c_d1, c_d2 = st.columns(2)
            with c_d1:
                render_audio_narrator_button(t("q_duration", lang, "How long have you been experiencing these symptoms?"), lang=lang)
                c_dur = st.selectbox("Onset Duration", ["< 24 hours", "1-3 days", "4-7 days", "1-4 weeks", "1-6 months", "> 6 months"])
            with c_d2:
                render_audio_narrator_button(t("q_severity", lang, "What is the severity of your discomfort?"), lang=lang)
                c_sev = st.selectbox("Severity Level", ["Mild — Minimal discomfort", "Moderate — Affects daily routines", "Severe — Acute distress / incapacitating"])
            
            # Auto-detect symptoms from voice input
            auto_detected = map_transcript_to_symptoms(voice_chief, lang=lang) if voice_chief else []
            if auto_detected:
                st.info(f"🎤 {t('auto_detected_symptoms', lang, 'Auto-detected Associated Symptoms from Speech')}: {', '.join(auto_detected)}")
            
            all_symptom_choices = ["Fever", "Cough", "Shortness of breath", "Chest tightness", "Headache", "Nausea", "Dizziness", "Fatigue", "Loss of appetite", "Cold / Runny nose", "Body pain / Myalgia", "Sore throat"]
            default_assoc = [s for s in auto_detected if s in all_symptom_choices]
            render_audio_narrator_button(t("q_assoc_symptoms", lang, "Select or speak any associated symptoms you have."), lang=lang)
            c_assoc = st.multiselect("Associated Symptoms", all_symptom_choices, default=default_assoc)

            st.markdown("---")

            # Section 2: Medical History
            render_audio_narrator_button(t("q_med_history", lang, "Do you have any previous medical conditions or surgical history?"), label="Listen", lang=lang)
            st.markdown(f"#### 2. {t('section_prev_history', lang, 'Medical History')}")
            c_prev_diag = st.text_area(t("lbl_previous_diagnoses", lang, "Previous Diagnoses & Surgical History"), placeholder="e.g. Type 2 Diabetes (2020), Appendectomy (2018)...")
            c_fam = st.text_area(t("lbl_family_history", lang, "Family Medical History"), placeholder="e.g. Hypertension, Cardiac disease, Asthma...")
            render_audio_narrator_button(t("q_allergies", lang, "Do you have any known drug or food allergies?"), lang=lang)
            c_allergies = st.text_input("Known Drug / Food Allergies (or NKDA)", value="No Known Drug Allergies (NKDA)")

            st.markdown("---")

            # Section 3: Current Treatment
            render_audio_narrator_button(t("q_current_meds", lang, "List any medications and dosages you are currently taking."), label="Listen", lang=lang)
            st.markdown(f"#### 3. {t('section_med_history', lang, 'Current Treatment & Medications')}")
            c_meds = st.text_area(t("lbl_current_meds", lang, "Current Medications & Dosages"), placeholder="e.g. Metformin 500mg BD, Telmisartan 40mg OD...")
            c_prev_tx = st.text_input(t("lbl_prev_treatments", lang, "Previous Treatments / Consultations Attempted"), placeholder="e.g. Consulted local clinic 2 weeks ago...")

            st.markdown("---")

            # Section 4: Diagnostic Investigations
            st.markdown("#### 4. Diagnostic Investigations & Labs")
            c_labs = st.text_area(t("lbl_recent_labs", lang, "Recent Lab Reports, Imaging, or Vital Checks"), placeholder="e.g. Fasting Glucose 130 mg/dL, BP 130/85 mmHg, ECG Normal...")

            st.markdown("---")

            # Section 5: Lifestyle & Daily Routine
            render_audio_narrator_button(t("q_lifestyle", lang, "Describe your daily diet, sleep pattern, and physical activity."), label="Listen", lang=lang)
            st.markdown(f"#### 5. {t('section_lifestyle', lang, 'Lifestyle & Daily Habits')}")
            c_life = st.text_area(t("lbl_lifestyle_habits", lang, "Diet, Sleep Pattern, Physical Activity, Smoking/Alcohol"), placeholder="e.g. Mixed diet, 6 hours sleep, moderate walking...")

            st.markdown("---")

            # Doctor Assignment
            st.markdown(f"#### 6. {t('assigned_doctor', lang, 'Select Consulting Physician')}")
            doc_resp = get_registered_doctors(pathway="allopathy")
            doc_list = doc_resp.json() if (doc_resp and hasattr(doc_resp, "status_code") and doc_resp.status_code == 200) else []
            doc_opts = {f"Dr. {d.get('full_name')} — {d.get('specialization', 'Physician')} ({d.get('hospital', 'District Hospital')})": d.get('full_name') for d in doc_list} if doc_list else {"Dr. Sharma — General Medicine (City Medical Centre)": "Dr. Sharma"}
            sel_doc_label = st.selectbox("Consulting Doctor", list(doc_opts.keys()), key="pat_allo_doc_select")
            chosen_doc = doc_opts[sel_doc_label]

            st.write("")
            submitted = st.form_submit_button(t("btn_submit", lang, "Submit Allopathic Case Registration"), type="primary", use_container_width=True)

        if submitted:
            if not c_chief.strip():
                st.warning("Please enter your primary chief complaint.")
                return

            patient_record["case_type"] = "allopathy"
            patient_record["chief_complaint"] = c_chief.strip()
            patient_record["symptoms"] = c_assoc if c_assoc else [c_chief]
            patient_record["medical_history"] = c_prev_diag
            patient_record["family_history"] = c_fam
            patient_record["allergies"] = c_allergies
            patient_record["medications_summary"] = c_meds
            patient_record["investigations_summary"] = c_labs
            patient_record["lifestyle_summary"] = c_life
            patient_record["assigned_doctor_name"] = chosen_doc
            patient_record["case_registration_completed"] = True
            patient_record["case_registered_at"] = datetime.now().isoformat()

            # Add event to timeline
            if "timeline" not in patient_record or not isinstance(patient_record["timeline"], list):
                patient_record["timeline"] = []
            patient_record["timeline"].insert(0, {
                "id": f"EVT{uuid.uuid4().hex[:6].upper()}",
                "title": f"Allopathic Case Registered: {c_chief}",
                "type": "Case Registration",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "description": f"Registered for review by {chosen_doc}. Duration: {c_dur}, Severity: {c_sev}.",
                "source": "Patient Intake Portal"
            })

            token_num = f"TK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
            patient_record["case_token_number"] = token_num
            save_patient_record(patient_id, patient_record, patients)
            st.session_state[f"case_registered_summary_{patient_id}"] = {
                "token_number": token_num,
                "patient_name": patient_record.get("name", "Patient"),
                "patient_id": patient_id,
                "pathway": "Allopathy",
                "chief_complaint": c_chief.strip(),
                "symptoms": c_assoc if c_assoc else [c_chief.strip()],
                "assigned_doctor": chosen_doc,
                "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "status": "Registered & In Queue"
            }
            st.success("Case Registration submitted successfully! Your token number is generated below.")
            st.rerun()

    # -------------------------------------------------------------
    # 3. AYUSH HOLISTIC INTAKE FORM (§5.5)
    # -------------------------------------------------------------
    elif current_pathway == "ayush":
        # Voice input & audio narration
        v_ay1, v_ay2 = st.columns([1, 4])
        with v_ay1:
            render_audio_narrator_button("Please describe your primary health concern and symptoms.", label="Listen", lang=lang)
        
        voice_ay_chief = render_voice_input_widget(
            label="Dictate AYUSH Health Goal / ஆயுஷ் குறிகளைப் பேசுங்கள்",
            key=f"voice_ayush_chief_{patient_id}",
            language=lang,
            placeholder="e.g. Acid regurgitation and discomfort after meals..."
        )

        with st.form("patient_ayush_intake_form"):
            # Section 1: General Clinical Information
            st.markdown(f"#### 1. {t('section_chief_complaint', lang, 'Primary Clinical Concern')}")
            default_ay_chief = voice_ay_chief.strip() if voice_ay_chief else patient_record.get("chief_complaint", "")
            ay_chief = st.text_input("Primary Chief Complaint / Health Goal", value=default_ay_chief)
            ay_syms = st.text_area("Detailed Present Symptoms & Onset", placeholder="e.g. Acid regurgitation, burning chest after meals, irregular morning elimination...")
            
            col_ad1, col_ad2 = st.columns(2)
            with col_ad1:
                ay_dur = st.selectbox("Duration", ["< 1 week", "1-4 weeks", "1-6 months", "> 6 months (Chronic)"])
            with col_ad2:
                ay_sev = st.selectbox("Severity", ["Mild — Intermittent", "Moderate — Daily discomfort", "Severe — Acute imbalance"])
            
            ay_curr_meds = st.text_input("Current Medications or Herbs", placeholder="e.g. Antacids, Triphala, Ashwagandha...")

            st.markdown("---")

            # Section 2: Holistic AYUSH Assessment Parameters
            st.markdown(f"#### 2. {t('section_ayush_info', lang, 'Holistic AYUSH Assessment')}")
            col_p1, col_p2 = st.columns(2)
            with col_p1:
                ay_prakriti = st.selectbox(
                    "Prakriti (Constitutional Archetype)",
                    [
                        "Vata-Pitta (Active, quick, sensitive digestion, heat sensitive)",
                        "Pitta-Kapha (Medium build, strong appetite, calm endurance)",
                        "Vata-Kapha (Variable appetite, cold intolerance, creative/steady)",
                        "Sama Tri-Dosha (Balanced Vata-Pitta-Kapha equilibrium)"
                    ]
                )
                ay_agni = st.selectbox(
                    "Agni (Digestive Fire Capacity)",
                    [
                        "Sama Agni (Balanced, comfortable digestion without gas or acidity)",
                        "Vishama Agni (Variable hunger, bloating, gas, dry constipation — Vata)",
                        "Tikshna Agni (Intense hunger, acid reflux, heartburn, burning — Pitta)",
                        "Manda Agni (Sluggish digestion, heaviness after meals, low appetite — Kapha)"
                    ]
                )
                ay_koshtha = st.selectbox(
                    "Koshtha (Bowel Tendency)",
                    [
                        "Madhyama Koshtha (Regular once-daily formed bowel movement)",
                        "Krura Koshtha (Hard, dry stools requiring effort — Vata)",
                        "Mrudu Koshtha (Frequent, loose stools triggered easily — Pitta)"
                    ]
                )
            with col_p2:
                ay_diet = st.selectbox(
                    "Ahara (Primary Dietary Pattern)",
                    [
                        "Sattvic / Pure Vegetarian (Fresh vegetables, grains, pulses, dairy)",
                        "Mixed / Rajasic (Spicy, seasoned, tea/coffee, occasional non-veg)",
                        "Heavy / Tamasic (Deep fried, processed, red meat, late meals)"
                    ]
                )
                ay_vihara = st.text_input("Vihara (Daily Regimen, Sleep & Stress)", value="6-7 hours sleep, moderate work stress")
                ay_nidana = st.text_input("Nidana (Etiological Factors / Triggers)", placeholder="e.g. Excessive tea, irregular meal timings, late night work...")

            st.markdown("---")

            # Section 3: Pariksha (Clinical Examination Indicators)
            st.markdown("#### 3. Pariksha & Observational Indicators")
            col_pk1, col_pk2 = st.columns(2)
            with col_pk1:
                ay_jihva = st.selectbox("Jihva (Tongue Coating)", ["Niram (Clean, pink, uncoated)", "Samam (White/thick coating indicating Ama)", "Pitta (Yellowish/reddish coating)", "Vata (Dry, cracked, dark coating)"])
                ay_mutra = st.selectbox("Mutra & Mala (Elimination Frequency)", ["Normal / Formed / Once daily", "Constipated / Incomplete evacuation", "Frequent / Burning sensation"])
            with col_pk2:
                ay_sparsha = st.selectbox("Sparsha & Twak (Skin Texture & Temperature)", ["Normal / Warm", "Dry / Rough / Cool", "Oily / Prone to rashes", "Cool / Clammy"])
                ay_nidra = st.selectbox("Nidra (Sleep Quality)", ["Sound / Restful 7-8 hrs", "Disturbed / Broken sleep / Waking early", "Excessive sleepiness / Heaviness"])

            st.markdown("---")

            # Doctor Assignment
            st.markdown(f"#### 4. {t('assigned_doctor', lang, 'Select Registered AYUSH Physician')}")
            doc_resp = get_registered_doctors(pathway="ayush")
            doc_list = doc_resp.json() if (doc_resp and hasattr(doc_resp, "status_code") and doc_resp.status_code == 200) else []
            doc_opts = {f"Dr. {d.get('full_name')} — {d.get('specialization', 'Ayurveda Specialist')} ({d.get('hospital', 'All India Institute of Ayurveda')})": d.get('full_name') for d in doc_list} if doc_list else {"Dr. Mehta — All India Institute of Ayurveda (AIIA)": "Dr. Mehta"}
            sel_doc_label = st.selectbox("Consulting AYUSH Physician", list(doc_opts.keys()), key="pat_ayush_doc_select")
            chosen_doc = doc_opts[sel_doc_label]

            st.write("")
            submitted = st.form_submit_button(t("btn_submit", lang, "Submit AYUSH Case Registration"), type="primary", use_container_width=True)

        if submitted:
            if not ay_chief.strip():
                st.warning("Please enter your primary chief complaint.")
                return

            patient_record["case_type"] = "ayush"
            patient_record["chief_complaint"] = ay_chief.strip()
            patient_record["symptoms"] = [ay_chief.strip()]
            patient_record["assigned_doctor_name"] = chosen_doc
            patient_record["ayush_profile"] = {
                "prakriti": ay_prakriti,
                "agni": ay_agni,
                "koshtha": ay_koshtha,
                "diet": ay_diet,
                "vihara": ay_vihara,
                "nidana": ay_nidana,
                "pariksha": {
                    "jihva": ay_jihva,
                    "mutra_mala": ay_mutra,
                    "sparsha": ay_sparsha,
                    "nidra": ay_nidra
                },
                "summary": f"Constitutional assessment: {ay_prakriti}. Digestive capacity: {ay_agni}. Duration: {ay_dur}."
            }
            token_num = f"TK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
            patient_record["case_token_number"] = token_num
            patient_record["case_registration_completed"] = True
            patient_record["case_registered_at"] = datetime.now().isoformat()

            # Add event to timeline
            if "timeline" not in patient_record or not isinstance(patient_record["timeline"], list):
                patient_record["timeline"] = []
            patient_record["timeline"].insert(0, {
                "id": f"EVT{uuid.uuid4().hex[:6].upper()}",
                "title": f"AYUSH Case Registered: {ay_chief}",
                "type": "Case Registration",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "description": f"Holistic AYUSH intake completed. Assigned to {chosen_doc}.",
                "source": "AYUSH Clinical Intake"
            })

            save_patient_record(patient_id, patient_record, patients)
            st.session_state[f"case_registered_summary_{patient_id}"] = {
                "token_number": token_num,
                "patient_name": patient_record.get("name", "Patient"),
                "patient_id": patient_id,
                "pathway": "AYUSH",
                "chief_complaint": ay_chief.strip(),
                "symptoms": [ay_chief.strip()],
                "assigned_doctor": chosen_doc,
                "registered_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "status": "Registered & In Queue"
            }
            st.success("AYUSH Case Registration submitted successfully! Your token number is generated below.")
            st.rerun()


# ============================================================
# 2. CHW CASE REGISTRATION PAGE (§4.6–4.7)
# ============================================================

def chw_case_registration_page(user_or_chw_id="chw_sunita", lang: str = "en"):
    """
    Pathway-First Case Registration Form for Community Health Workers (§4.6–4.7):
    - Select Patient from CHW-scoped directory
    - Select Treatment Pathway (Allopathic vs. AYUSH)
    - Pathway-specific structured questionnaires in grouped cards
    - Doctor routing filtered by pathway
    - Case type persistence & CHW attribution
    """
    if isinstance(user_or_chw_id, dict):
        chw_dict = user_or_chw_id
        chw_name = chw_dict.get("full_name") or chw_dict.get("name") or "CHW"
        chw_id = str(chw_dict.get("employee_id") or chw_dict.get("user_id") or "chw_field")
    else:
        chw_name = "CHW"
        chw_id = str(user_or_chw_id)

    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.55rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('clipboard_check', size=26, color='#14532D')}
                    <span>{t('nav_chw_case_registration', lang, 'Case Registration')}</span>
                </h2>
                <div style="color: #000000; font-size: 0.88rem; margin-top: 2px;">Pathway-specific clinical intake & physician coordination</div>
            </div>
            <div>
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 4px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                    CHW: {chw_name}
                </span>
            </div>
        </div>
        """)

    patients = load_db(PATIENTS_FILE)
    
    # Scoped patients for this CHW
    valid_ids = {str(x).lower() for x in [chw_id, chw_name] if x}
    scoped_patients = {}
    for pid, p in patients.items():
        p_c = [str(p.get("created_by_chw") or "").lower(), str(p.get("assigned_chw_id") or "").lower(), str(p.get("chw_name") or "").lower()]
        if any(c in valid_ids for c in p_c if c) or not p.get("created_by_chw"):
            scoped_patients[pid] = p

    if not scoped_patients:
        scoped_patients = patients

    p_opts = {f"{p.get('name', 'Unknown')} ({pid})": pid for pid, p in scoped_patients.items()}
    
    if not p_opts:
        render_empty_state("No Patients Available", "Register a patient first to proceed with Case Registration.")
        return

    curr_pid = st.session_state.get("selected_patient_id")
    def_idx = 0
    if curr_pid and curr_pid in scoped_patients:
        for idx, (lbl, pid) in enumerate(p_opts.items()):
            if pid == curr_pid:
                def_idx = idx
                break

    sel_p_label = st.selectbox("Select Assisted Patient", list(p_opts.keys()), index=def_idx, key="chw_case_reg_p_select")
    target_pid = p_opts[sel_p_label]
    st.session_state["selected_patient_id"] = target_pid
    patient_record = scoped_patients[target_pid]

    # 1. Choose Pathway
    curr_path = patient_record.get("case_type") or st.session_state.get(f"chw_case_path_{target_pid}")
    if not curr_path:
        chosen = render_pathway_selection_card(active_pathway=None, lang=lang, key_prefix=f"chw_path_{target_pid}")
        if chosen:
            st.session_state[f"chw_case_path_{target_pid}"] = chosen
            patient_record["case_type"] = chosen
            save_patient_record(target_pid, patient_record, patients)
            st.rerun()
        return

    path_label = t("pathway_allopathy", lang, "Allopathic Medicine") if curr_path == "allopathy" else t("pathway_ayush", lang, "Ayurvedic / AYUSH Holistic")
    md_html(f"""
        <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 10px; padding: 12px 18px; margin-bottom: 20px; display: flex; justify-content: space-between; align-items: center;">
            <div style="display: flex; align-items: center; gap: 10px;">
                {get_icon('clipboard_check', size=22, color='#14532D')}
                <div>
                    <span style="font-size: 0.78rem; font-weight: 700; color: #14532D; text-transform: uppercase;">{t('active_treatment_path', lang, 'Active Treatment Path')}</span>
                    <div style="font-size: 1.05rem; font-weight: 800; color: #14532D;">{path_label} — {patient_record.get('name', 'Patient')}</div>
                </div>
            </div>
        </div>
        """)

    if st.button("Change Pathway for Patient", key=f"chw_change_path_{target_pid}"):
        patient_record["case_type"] = None
        st.session_state[f"chw_case_path_{target_pid}"] = None
        save_patient_record(target_pid, patient_record, patients)
        st.rerun()

    # -------------------------------------------------------------
    # VOICE CASE INTAKE (ACCESSIBLE TO ELDERLY & SPOKEN PREFERENCE)
    # -------------------------------------------------------------
    from clinical_ui_system import (
        render_voice_case_intake,
        calculate_consultation_slot,
        generate_consultation_token,
        render_doctor_selection_component
    )
    from api_client import get_doctor_catalog, start_case

    st.markdown("---")
    with st.expander("🎙️ Voice Case Intake (Accessible Spoken Recording)", expanded=False):
        voice_data = render_voice_case_intake(target_pid, key_prefix=f"chw_voice_{target_pid}", lang=lang)
        if voice_data:
            if voice_data.get("chief_complaint"):
                patient_record["chief_complaint"] = voice_data["chief_complaint"]
            if voice_data.get("symptoms"):
                patient_record["symptoms"] = extract_symptoms(voice_data["symptoms"])
            st.info("Voice intake details active. Continue to review or edit below.")

    # -------------------------------------------------------------
    # ALLOPATHIC FORM (CHW)
    # -------------------------------------------------------------
    if curr_path == "allopathy":
        with st.form(f"chw_allopathy_form_{target_pid}"):
            st.markdown(f"#### 1. {t('section_chief_complaint', lang, 'Chief Complaint & Present Symptoms')}")
            c_chief = st.text_input("Primary Complaint", value=patient_record.get("chief_complaint", ""))
            c_syms = st.text_area("Present Symptoms & Location", placeholder="Describe presenting symptoms in detail...")
            
            c_dur_col, c_sev_col = st.columns(2)
            with c_dur_col:
                render_audio_narrator_button(t("q_duration", lang, "How long have you been experiencing these symptoms?"), lang=lang)
                c_dur = st.selectbox("Onset Duration", ["< 24 hours", "1-3 days", "4-7 days", "1-4 weeks", "1-6 months", "> 6 months"])
            with c_sev_col:
                render_audio_narrator_button(t("q_severity", lang, "What is the severity of your discomfort?"), lang=lang)
                c_sev = st.selectbox("Severity Level", ["Mild", "Moderate", "Severe"])
            render_audio_narrator_button(t("q_assoc_symptoms", lang, "Select or speak any associated symptoms you have."), lang=lang)
            c_assoc = st.multiselect("Associated Symptoms", ["Fever", "Cough", "Chest pain", "Headache", "Nausea", "Dizziness", "Fatigue", "Breathlessness"])

            st.markdown("---")

            st.markdown(f"#### 2. {t('section_basic_clinical', lang, 'Vitals & Clinical Measurements')}")
            v1, v2, v3, v4 = st.columns(4)
            v_bp = v1.text_input("Blood Pressure (mmHg)", value="120/80")
            v_pulse = v2.text_input("Pulse Rate (bpm)", value="72")
            v_temp = v3.text_input("Temperature (°F)", value="98.6")
            v_spo2 = v4.text_input("SpO2 (%)", value="99")

            st.markdown("---")

            st.markdown(f"#### 3. {t('section_prev_history', lang, 'Medical History & Current Medications')}")
            c_pmh = st.text_area("Previous Medical & Surgical History", placeholder="e.g. Hypertension, Diabetes, Asthma...")
            c_meds = st.text_area("Current Medications", placeholder="e.g. Amlodipine 5mg OD...")

            st.markdown("---")

            # Doctor Selection by Doctor ID (Requirement 1)
            st.markdown(f"#### 4. {t('assigned_doctor', lang, 'Doctor Selection (by Doctor ID)')}")
            doc_catalog = get_doctor_catalog(pathway="allopathy")
            doc_map = {d["doctor_id"]: d for d in doc_catalog}
            doc_id_opts = list(doc_map.keys())

            def format_chw_allo_doc(d_id):
                d = doc_map.get(d_id, {})
                nm = d.get('full_name') or 'Doctor'
                if not nm.lower().startswith('dr.'):
                    nm = f"Dr. {nm}"
                return f"{d_id} — {nm} | {d.get('department', 'General Medicine')} [{d.get('ward', 'Ward A')}]"

            sel_doc_id = st.selectbox("Select Consulting Doctor ID", doc_id_opts, format_func=format_chw_allo_doc, key=f"chw_allo_doc_id_{target_pid}")
            chosen_doc = doc_map.get(sel_doc_id, doc_catalog[0])
            assigned_doc_id = chosen_doc["doctor_id"]
            assigned_doc = chosen_doc.get("full_name") or "Doctor"
            if not assigned_doc.lower().startswith("dr."):
                assigned_doc = f"Dr. {assigned_doc}"
            assigned_ward = chosen_doc.get("ward") or "Ward A — General Outpatient Wing"
            assigned_ward_info = chosen_doc.get("ward_info") or "OPD Block 1, Floor 1 • Comprehensive Clinical Consultation, Triage & Preventive Care"

            st.write("")
            submitted = st.form_submit_button(t("btn_submit", lang, "Save Case & Register 30-Minute Consultation"), type="primary", use_container_width=True)

        if submitted:
            if not c_chief.strip():
                st.warning("Please enter the chief complaint.")
                return

            # Generate real token and 30-minute slot
            token_num = generate_consultation_token(assigned_doc_id, target_pid)
            slot_info = calculate_consultation_slot(queue_position=1)
            slot_str = slot_info["slot"]

            patient_record["token"] = token_num
            patient_record["case_token_number"] = token_num
            patient_record["case_type"] = "allopathy"
            patient_record["chief_complaint"] = c_chief.strip()
            patient_record["symptoms"] = extract_symptoms(c_assoc if c_assoc else [c_chief])
            patient_record["medical_history"] = c_pmh
            patient_record["medications_summary"] = c_meds
            patient_record["vitals"] = {"bp": v_bp, "pulse": v_pulse, "temp": v_temp, "spo2": v_spo2}
            patient_record["doctor_id"] = assigned_doc_id
            patient_record["assigned_doctor_id"] = assigned_doc_id
            patient_record["assigned_doctor_name"] = assigned_doc
            patient_record["assigned_doctor"] = assigned_doc
            patient_record["ward"] = assigned_ward
            patient_record["ward_info"] = assigned_ward_info
            patient_record["consultation_slot"] = slot_str
            patient_record["visit_time_slot"] = slot_str
            patient_record["estimated_wait"] = slot_info["estimated_wait_info"]
            patient_record["case_registered_by_chw"] = chw_name
            patient_record["case_registered_at"] = datetime.now().isoformat()
            patient_record["case_registration_completed"] = True
            patient_record["consultation_completed"] = False

            patient_record["consultation"] = {
                "token": token_num,
                "case_token_number": token_num,
                "registered_at": patient_record["case_registered_at"],
                "date": datetime.now().strftime("%Y-%m-%d"),
                "status": "Waiting",
                "purpose": c_chief.strip(),
                "doctor_id": assigned_doc_id,
                "assigned_doctor_name": assigned_doc,
                "ward": assigned_ward,
                "ward_info": assigned_ward_info,
                "consultation_slot": slot_str,
                "visit_time_slot": slot_str,
                "estimated_wait": slot_info["estimated_wait_info"],
                "hospital_name": chosen_doc.get("hospital", "District General Hospital"),
                "pathway": "allopathy"
            }

            if "timeline" not in patient_record or not isinstance(patient_record["timeline"], list):
                patient_record["timeline"] = []
            
            patient_record["timeline"] = [ev for ev in patient_record["timeline"] if ev.get("type") != "Case Registration" or ev.get("date") != datetime.now().strftime("%Y-%m-%d")]
            patient_record["timeline"].insert(0, {
                "id": f"EVT{uuid.uuid4().hex[:6].upper()}",
                "title": "Case Registered",
                "type": "Case Registration",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "details": f"Token: {token_num} • Doctor: {assigned_doc} ({assigned_doc_id}) • Ward: {assigned_ward} • Slot: {slot_str}",
                "description": f"Case registered with Token #{token_num}.",
                "source": f"CHW Coordination ({chw_name})"
            })

            # Save in JSON and sync to backend SQLite database
            save_patient_record(target_pid, patient_record, patients)
            try:
                start_case(
                    patient_id=target_pid,
                    language=lang,
                    doctor_id=assigned_doc_id,
                    doctor_name=assigned_doc,
                    ward=assigned_ward,
                    ward_info=assigned_ward_info,
                    chief_complaint=c_chief.strip(),
                    token_number=token_num,
                    consultation_slot=slot_str
                )
            except Exception:
                pass

            st.success(f"Case Registration for {patient_record.get('name')} saved with Token #{token_num} ({assigned_doc}, {assigned_ward})!")
            st.rerun()

    # -------------------------------------------------------------
    # AYUSH FORM (CHW)
    # -------------------------------------------------------------
    elif curr_path == "ayush":
        with st.form(f"chw_ayush_form_{target_pid}"):
            st.markdown(f"#### 1. {t('section_chief_complaint', lang, 'Primary Complaint & Vitals')}")
            ay_chief = st.text_input("Chief Complaint", value=patient_record.get("chief_complaint", ""))
            ay_dur = st.selectbox("Duration", ["< 1 week", "1-4 weeks", "1-6 months", "> 6 months"])
            
            v1, v2, v3, v4 = st.columns(4)
            v_bp = v1.text_input("BP (mmHg)", value="120/80")
            v_pulse = v2.text_input("Pulse (Nadi)", value="72")
            v_temp = v3.text_input("Temp (°F)", value="98.6")
            v_spo2 = v4.text_input("SpO2 (%)", value="99")

            st.markdown("---")

            st.markdown(f"#### 2. {t('section_ayush_info', lang, 'AYUSH Constitution & Pariksha')}")
            c_ay1, c_ay2 = st.columns(2)
            with c_ay1:
                ay_prakriti = st.selectbox("Observed Prakriti", ["Vata-Pitta (Active, light, heat-sensitive)", "Pitta-Kapha (Moderate build, strong appetite)", "Vata-Kapha (Variable appetite, cold-sensitive)", "Sama Tri-Dosha (Balanced)"])
                ay_agni = st.selectbox("Agni (Digestive Fire)", ["Sama Agni (Balanced)", "Vishama Agni (Variable / Bloating)", "Tikshna Agni (Hyperacidic / Reflux)", "Manda Agni (Sluggish / Low appetite)"])
                ay_koshtha = st.selectbox("Koshtha (Bowel Tendency)", ["Madhyama (Normal)", "Krura (Hard / Constipated)", "Mrudu (Soft / Loose)"])
            with c_ay2:
                ay_diet = st.selectbox("Ahara (Diet Type)", ["Sattvic / Vegetarian", "Mixed / Rajasic", "Heavy / Tamasic"])
                ay_vihara = st.text_input("Vihara (Daily Regimen)", value="Normal physical activity, regular routine")
                ay_jihva = st.selectbox("Jihva (Tongue)", ["Niram (Clean)", "Samam (Coated / Ama)", "Pitta (Yellowish)", "Vata (Dry)"])

            st.markdown("---")

            # Doctor Selection by Doctor ID (AYUSH)
            st.markdown(f"#### 3. {t('assigned_doctor', lang, 'Doctor Selection (AYUSH by Doctor ID)')}")
            doc_catalog = get_doctor_catalog(pathway="ayush")
            doc_map = {d["doctor_id"]: d for d in doc_catalog}
            doc_id_opts = list(doc_map.keys())

            def format_chw_ayush_doc(d_id):
                d = doc_map.get(d_id, {})
                nm = d.get('full_name') or 'Doctor'
                if not nm.lower().startswith('dr.'):
                    nm = f"Dr. {nm}"
                return f"{d_id} — {nm} | {d.get('department', 'AYUSH Medicine')} [{d.get('ward', 'Ward B')}]"

            sel_doc_id = st.selectbox("Select AYUSH Doctor ID", doc_id_opts, format_func=format_chw_ayush_doc, key=f"chw_ayush_doc_id_{target_pid}")
            chosen_doc = doc_map.get(sel_doc_id, doc_catalog[0])
            assigned_doc_id = chosen_doc["doctor_id"]
            assigned_doc = chosen_doc.get("full_name") or "Doctor"
            if not assigned_doc.lower().startswith("dr."):
                assigned_doc = f"Dr. {assigned_doc}"
            assigned_ward = chosen_doc.get("ward") or "Ward B — AYUSH Holistic Wing"
            assigned_ward_info = chosen_doc.get("ward_info") or "Block 3, Ground Floor • Constitutional Prakriti Assessment, Nadi Pariksha & Panchakarma"

            st.write("")
            submitted = st.form_submit_button(t("btn_submit", lang, "Save Case & Register 30-Minute AYUSH Consultation"), type="primary", use_container_width=True)

        if submitted:
            if not ay_chief.strip():
                st.warning("Please enter the chief complaint.")
                return

            # Generate real token and 30-minute slot
            token_num = generate_consultation_token(assigned_doc_id, target_pid)
            slot_info = calculate_consultation_slot(queue_position=1)
            slot_str = slot_info["slot"]

            patient_record["token"] = token_num
            patient_record["case_token_number"] = token_num
            patient_record["case_type"] = "ayush"
            patient_record["chief_complaint"] = ay_chief.strip()
            patient_record["symptoms"] = extract_symptoms([ay_chief.strip()])
            patient_record["vitals"] = {"bp": v_bp, "pulse": v_pulse, "temp": v_temp, "spo2": v_spo2}
            patient_record["doctor_id"] = assigned_doc_id
            patient_record["assigned_doctor_id"] = assigned_doc_id
            patient_record["assigned_doctor_name"] = assigned_doc
            patient_record["assigned_doctor"] = assigned_doc
            patient_record["ward"] = assigned_ward
            patient_record["ward_info"] = assigned_ward_info
            patient_record["consultation_slot"] = slot_str
            patient_record["visit_time_slot"] = slot_str
            patient_record["estimated_wait"] = slot_info["estimated_wait_info"]
            patient_record["ayush_profile"] = {
                "prakriti": ay_prakriti,
                "agni": ay_agni,
                "koshtha": ay_koshtha,
                "diet": ay_diet,
                "vihara": ay_vihara,
                "jihva": ay_jihva,
                "summary": f"Observed Prakriti: {ay_prakriti}. Agni: {ay_agni}."
            }
            patient_record["case_registered_by_chw"] = chw_name
            patient_record["case_registered_at"] = datetime.now().isoformat()
            patient_record["case_registration_completed"] = True
            patient_record["consultation_completed"] = False

            patient_record["consultation"] = {
                "token": token_num,
                "case_token_number": token_num,
                "registered_at": patient_record["case_registered_at"],
                "date": datetime.now().strftime("%Y-%m-%d"),
                "status": "Waiting",
                "purpose": ay_chief.strip(),
                "doctor_id": assigned_doc_id,
                "assigned_doctor_name": assigned_doc,
                "ward": assigned_ward,
                "ward_info": assigned_ward_info,
                "consultation_slot": slot_str,
                "visit_time_slot": slot_str,
                "estimated_wait": slot_info["estimated_wait_info"],
                "hospital_name": chosen_doc.get("hospital", "All India Institute of Ayurveda (AIIA)"),
                "pathway": "ayush"
            }

            if "timeline" not in patient_record or not isinstance(patient_record["timeline"], list):
                patient_record["timeline"] = []

            patient_record["timeline"] = [ev for ev in patient_record["timeline"] if ev.get("type") != "Case Registration" or ev.get("date") != datetime.now().strftime("%Y-%m-%d")]
            patient_record["timeline"].insert(0, {
                "id": f"EVT{uuid.uuid4().hex[:6].upper()}",
                "title": "Case Registered",
                "type": "Case Registration",
                "date": datetime.now().strftime("%Y-%m-%d"),
                "details": f"Token: {token_num} • Doctor: {assigned_doc} ({assigned_doc_id}) • Ward: {assigned_ward} • Slot: {slot_str}",
                "description": f"AYUSH intake registered with Token #{token_num}.",
                "source": f"CHW Coordination ({chw_name})"
            })

            # Save in JSON and sync to backend SQLite database
            save_patient_record(target_pid, patient_record, patients)
            try:
                start_case(
                    patient_id=target_pid,
                    language=lang,
                    doctor_id=assigned_doc_id,
                    doctor_name=assigned_doc,
                    ward=assigned_ward,
                    ward_info=assigned_ward_info,
                    chief_complaint=ay_chief.strip(),
                    token_number=token_num,
                    consultation_slot=slot_str
                )
            except Exception:
                pass

            st.success(f"AYUSH Case Registration for {patient_record.get('name')} saved with Token #{token_num} ({assigned_doc}, {assigned_ward})!")
            st.rerun()


def chw_assisted_case_taking_page(chw_id="chw_sunita", lang: str = "en"):
    """Compatibility alias pointing to chw_case_registration_page."""
    chw_case_registration_page(user_or_chw_id=chw_id, lang=lang)


# ============================================================
# 3. CONSULTATION PAGE (FUTURE & PAST)
# ============================================================

def consultation_page(user: dict, target_patient_id: str = None):
    """
    Unified Consultation page:
    - Future Consultations tab: verified token card, doctor, time slot, hospital contact, and clinical overview.
    - Past Consultations tab: history of completed doctor visits with signed care plan status and summaries.
    - Clean empty states when no records exist.
    """
    patient_id = target_patient_id or user.get("patient_id")
    if not patient_id:
        st.error("Patient record is missing.")
        return

    patients = load_db(PATIENTS_FILE)
    patient_record = patients.get(patient_id, {})
    lang = get_current_language()

    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h2 style="color: #14532D; margin: 0; font-size: 1.5rem; font-weight: 800; display: flex; align-items: center; gap: 10px;">
                    {get_icon('clipboard_check', size=26, color='#14532D')}
                    <span>Doctor Consultations</span>
                </h2>
                <div style="color: #000000; font-size: 0.88rem; margin-top: 2px;">Verified clinical appointments, token queue numbers, and consultation history</div>
            </div>
            <div>
                <span style="background: #DADFDC; color: #14532D; border: 1.5px solid #14532D; padding: 4px 12px; border-radius: 6px; font-size: 0.82rem; font-weight: 700;">
                    Patient: {patient_record.get('name', patient_id)}
                </span>
            </div>
        </div>
        """)

    tab_future, tab_past = st.tabs(["📅 Future Consultations", "📜 Past Consultations"])

    # ---------------------------------------------------------
    # TAB 1: FUTURE CONSULTATIONS
    # ---------------------------------------------------------
    with tab_future:
        # Check backend latest case to ensure 100% data persistence
        try:
            from api_client import get_latest_case
            case_resp = get_latest_case(patient_id)
            if case_resp and hasattr(case_resp, "status_code") and case_resp.status_code == 200:
                c_data = case_resp.json().get("case") or {}
                if c_data:
                    if c_data.get("token_number") and not patient_record.get("case_token_number"):
                        patient_record["case_token_number"] = c_data["token_number"]
                        patient_record["token"] = c_data["token_number"]
                    if c_data.get("doctor_id") and not patient_record.get("doctor_id"):
                        patient_record["doctor_id"] = c_data["doctor_id"]
                    if c_data.get("doctor_name") and not patient_record.get("assigned_doctor_name"):
                        patient_record["assigned_doctor_name"] = c_data["doctor_name"]
                    if c_data.get("ward") and not patient_record.get("ward"):
                        patient_record["ward"] = c_data["ward"]
                    if c_data.get("ward_info") and not patient_record.get("ward_info"):
                        patient_record["ward_info"] = c_data["ward_info"]
                    if c_data.get("consultation_slot") and not patient_record.get("visit_time_slot"):
                        patient_record["visit_time_slot"] = c_data["consultation_slot"]
        except Exception:
            pass

        token = patient_record.get("case_token_number") or patient_record.get("token")
        is_completed = bool(patient_record.get("consultation_completed"))
        is_booked = bool((token or patient_record.get("case_registration_completed") or patient_record.get("assigned_doctor_name") or patient_record.get("doctor_id")) and not is_completed)

        if not is_booked:
            render_empty_state(
                title="No upcoming consultations scheduled",
                description="You have no active appointments in the queue. Complete your case intake to schedule your 30-minute visit with a clinician.",
                icon="calendar"
            )
            col_b1, col_b2 = st.columns([1, 2])
            with col_b1:
                if st.button("Start Case Intake & Register", key="btn_start_case_from_consult", type="primary", use_container_width=True):
                    st.session_state.page = "Case Workspace"
                    st.rerun()
        else:
            token_str = token or f"TK-DOC-{patient_id[-3:] if len(patient_id) >= 3 else '001'}"
            reg_time_raw = patient_record.get("case_registered_at") or patient_record.get("createdAt") or datetime.now().isoformat()
            try:
                dt_obj = datetime.fromisoformat(reg_time_raw.replace("Z", ""))
                reg_time_display = dt_obj.strftime("%d %b %Y, %I:%M %p")
                consult_date = dt_obj.strftime("%d %b %Y")
            except Exception:
                reg_time_display = str(reg_time_raw)[:16]
                consult_date = datetime.now().strftime("%d %b %Y")

            # 30-minute consultation slot calculation
            from clinical_ui_system import calculate_consultation_slot
            slot_info = calculate_consultation_slot(queue_position=1)
            visit_slot = patient_record.get("consultation_slot") or patient_record.get("visit_time_slot") or slot_info["slot"]
            wait_info = patient_record.get("estimated_wait") or slot_info["estimated_wait_info"]

            doc_id = patient_record.get("doctor_id") or patient_record.get("assigned_doctor_id") or "DOC-016"
            doc_name = patient_record.get("assigned_doctor_name") or patient_record.get("doctor_name") or "Dr. Rameshwaran"
            if not doc_name.lower().startswith("dr."):
                doc_name = f"Dr. {doc_name}"

            pathway = patient_record.get("case_type", "allopathy").capitalize()
            specialization = patient_record.get("specialization") or ("Ayurvedic & Holistic Medicine" if pathway.lower() == "ayush" else "General Medicine")
            ward_name = patient_record.get("ward") or ("Ward B — AYUSH Holistic Wing" if pathway.lower() == "ayush" else "Ward A — General Outpatient Wing")
            ward_info = patient_record.get("ward_info") or ("Block 3, Ground Floor • Constitutional Assessment & Panchakarma" if pathway.lower() == "ayush" else "OPD Block 1, Floor 1 • Comprehensive Triage & Clinical Consultation")
            hospital_name = patient_record.get("hospital_name") or ("All India Institute of Ayurveda (AIIA)" if pathway.lower() == "ayush" else "MedPath General Hospital")
            hospital_contact = patient_record.get("hospital_contact") or "+91 11 2695 0401"
            purpose = patient_record.get("chief_complaint") or "Clinical assessment and 30-minute consultation"

            # 3D Consultation Token & Appointment Card
            md_html(f"""
                <div class="mp-3d-card" style="border: 2px solid #14532D; border-radius: 16px; padding: 24px; margin-bottom: 20px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1.5px solid #E2E8F0; padding-bottom: 14px; margin-bottom: 18px; flex-wrap: wrap; gap: 10px;">
                        <div>
                            <span style="font-size: 0.78rem; font-weight: 800; color: #14532D; text-transform: uppercase; letter-spacing: 0.05em;">Verified Clinical Consultation</span>
                            <h3 style="color: #14532D; margin: 2px 0 0 0; font-size: 1.4rem; font-weight: 800;">Consultation Registration Confirmed</h3>
                        </div>
                        <div class="mp-3d-token">
                            {token_str}
                        </div>
                    </div>

                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 18px;">
                        <div class="mp-3d-panel">
                            <div style="font-size: 0.76rem; font-weight: 700; color: #64748B; text-transform: uppercase;">Attending Clinician</div>
                            <div style="font-size: 1rem; font-weight: 800; color: #14532D; margin-top: 3px;">{doc_name}</div>
                            <div style="font-size: 0.8rem; color: #475569; margin-top: 2px;"><b>Doctor ID:</b> <span style="background: #E2E8F0; padding: 2px 6px; border-radius: 4px; font-weight: 700;">{doc_id}</span> &bull; {specialization}</div>
                        </div>

                        <div class="mp-3d-panel">
                            <div style="font-size: 0.76rem; font-weight: 700; color: #64748B; text-transform: uppercase;">Assigned Ward & Location</div>
                            <div style="font-size: 0.98rem; font-weight: 800; color: #14532D; margin-top: 3px;">{ward_name}</div>
                            <div style="font-size: 0.78rem; color: #64748B; margin-top: 2px;">{ward_info}</div>
                        </div>

                        <div class="mp-3d-panel">
                            <div style="font-size: 0.76rem; font-weight: 700; color: #64748B; text-transform: uppercase;">Consultation Slot (30 mins)</div>
                            <div style="font-size: 1rem; font-weight: 800; color: #14532D; margin-top: 3px;">{visit_slot}</div>
                            <div style="font-size: 0.8rem; color: #475569; margin-top: 2px;"><b>Date:</b> {consult_date} &bull; 30 Minutes Duration</div>
                        </div>

                        <div class="mp-3d-panel">
                            <div style="font-size: 0.76rem; font-weight: 700; color: #64748B; text-transform: uppercase;">Queue & Waiting Status</div>
                            <div style="font-size: 0.96rem; font-weight: 800; color: #16A34A; margin-top: 3px;">{wait_info}</div>
                            <div style="font-size: 0.78rem; color: #64748B; margin-top: 2px;">Registration: {reg_time_display}</div>
                        </div>
                    </div>

                    <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 14px 18px;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #14532D; text-transform: uppercase; margin-bottom: 4px;">Primary Consultation Purpose</div>
                        <div style="font-size: 0.94rem; color: #111111; font-weight: 600;">{purpose}</div>
                    </div>
                </div>
            """)

    # ---------------------------------------------------------
    # TAB 2: PAST CONSULTATIONS
    # ---------------------------------------------------------
    with tab_past:
        past_list = []
        if isinstance(patient_record.get("past_consultations"), list):
            past_list.extend(patient_record["past_consultations"])
        if isinstance(patient_record.get("consultations"), list):
            for c in patient_record["consultations"]:
                if c not in past_list:
                    past_list.append(c)
        if patient_record.get("consultation_completed") and not past_list:
            doc_n = patient_record.get("assigned_doctor_name") or patient_record.get("doctor_name") or "Physician"
            c_date = str(patient_record.get("consultation_completed_at") or patient_record.get("updatedAt") or "Recent")[:10]
            past_list.append({
                "doctor_name": doc_n,
                "date": c_date,
                "diagnosis": patient_record.get("clinical_notes") or patient_record.get("chief_complaint") or "Clinical assessment complete",
                "care_plan_status": "Care Plan Signed" if patient_record.get("care_plans") else "Completed"
            })

        if not past_list:
            render_empty_state(
                title="No past consultations found",
                description="Once you complete a consultation with your doctor, records and summaries will appear here.",
                icon="time"
            )
        else:
            for idx, pc in enumerate(past_list, start=1):
                p_doc = pc.get("doctor_name", "Doctor")
                p_date = pc.get("date", "Past Date")
                p_diag = pc.get("diagnosis", "Clinical evaluation conducted.")
                p_stat = pc.get("care_plan_status", "Completed")
                md_html(f"""
                    <div style="background: #FFFFFF; border: 1.5px solid #E2E8F0; border-radius: 12px; padding: 18px 22px; margin-bottom: 14px; box-shadow: 0 2px 4px rgba(0,0,0,0.03);">
                        <div style="display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #E2E8F0; padding-bottom: 10px; margin-bottom: 12px; flex-wrap: wrap; gap: 8px;">
                            <div>
                                <span style="font-size: 0.76rem; font-weight: 700; color: #64748B; text-transform: uppercase;">Completed Visit #{idx}</span>
                                <h4 style="color: #14532D; margin: 2px 0 0 0; font-size: 1.15rem; font-weight: 800;">Consultation with Dr. {p_doc}</h4>
                            </div>
                            <span style="background: #DCFCE7; color: #166534; font-weight: 700; padding: 3px 10px; border-radius: 6px; font-size: 0.8rem;">
                                {p_stat}
                            </span>
                        </div>
                        <div style="font-size: 0.88rem; color: #334155; line-height: 1.6;">
                            <b>Date of Visit:</b> {p_date}<br/>
                            <b>Clinical Findings / Summary:</b> {p_diag}
                        </div>
                    </div>
                """)
            
            c_p1, _ = st.columns([1.5, 3])
            with c_p1:
                if st.button("📋 View Prescribed Care Plans", key="btn_view_cp_from_past_consult", type="secondary", use_container_width=True):
                    st.session_state.page = "Care Plan"
                    st.rerun()


# Backwards compatibility alias
consultation_preparation_page = consultation_page


# ============================================================
# 4. DOCTOR CLINICAL REVIEW
# ============================================================

def doctor_clinical_review_page(user_or_id="doc_mehta", default_patient_id: Optional[str] = None):
    """Doctor Clinical Review Screen with real patient records."""
    patients = load_db(PATIENTS_FILE)
    if not patients:
        render_empty_state("No Patients In Review Queue", "Registered patients awaiting clinical consultation will appear here.")
        return

    patient_options = {f"{p.get('name', 'Unknown')} ({pid})": pid for pid, p in patients.items()}
    sel_label = st.selectbox("Select Patient to Review", list(patient_options.keys()), index=0)
    selected_patient_id = patient_options[sel_label]
    st.session_state["selected_patient_id"] = selected_patient_id
    patient_record = patients.get(selected_patient_id, {})

    render_clinical_patient_header(patient_record)
    render_care_journey_report(patient_record, active_stage="Doctor Consultation", lang=get_current_language())
    if patient_record.get("case_type") == "ayush" or patient_record.get("ayush_profile"):
        render_ayush_assessment_report(patient_record)


def doctor_clinical_cockpit_page(doctor_id: str = "doc_mehta", default_patient_id: Optional[str] = None):
    """Compatibility wrapper."""
    doctor_clinical_review_page(doctor_id, default_patient_id)
