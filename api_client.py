import requests

# ============================================================
# MEDPATH API CLIENT
# ============================================================

API_BASE_URL = "http://127.0.0.1:8000"


# ============================================================
# ERROR RESPONSE
# ============================================================

class _ErrorResponse:
    def __init__(self, message: str, status_code: int = 503):
        self.status_code = status_code
        self._message = message

    def json(self):
        return {"detail": self._message}

    @property
    def text(self):
        return self._message


def _error_response(message: str, status_code: int = 503):
    return _ErrorResponse(message, status_code)


# ============================================================
# HTTP HELPERS
# ============================================================

def _post(endpoint: str, data: dict, timeout: float = 5.0):
    try:
        return requests.post(
            f"{API_BASE_URL}{endpoint}",
            json=data,
            timeout=timeout
        )

    except requests.exceptions.ConnectionError:
        return _error_response(
            "Cannot connect to MedPath backend. "
            "Make sure FastAPI/Uvicorn is running on port 8000."
        )

    except requests.exceptions.Timeout:
        return _error_response(
            "The MedPath backend took too long to respond."
        )

    except requests.exceptions.RequestException as e:
        return _error_response(str(e))


def _get(endpoint: str, params=None, timeout: float = 5.0):
    try:
        return requests.get(
            f"{API_BASE_URL}{endpoint}",
            params=params,
            timeout=timeout
        )

    except requests.exceptions.ConnectionError:
        return _error_response(
            "Cannot connect to MedPath backend. "
            "Make sure FastAPI/Uvicorn is running on port 8000."
        )

    except requests.exceptions.Timeout:
        return _error_response(
            "The MedPath backend took too long to respond."
        )

    except requests.exceptions.RequestException as e:
        return _error_response(str(e))


def _put(endpoint: str, data: dict):
    try:
        return requests.put(
            f"{API_BASE_URL}{endpoint}",
            json=data,
            timeout=0.5
        )
    except requests.exceptions.ConnectionError:
        return _error_response(
            "Cannot connect to MedPath backend. "
            "Make sure FastAPI/Uvicorn is running on port 8000."
        )
    except requests.exceptions.Timeout:
        return _error_response(
            "The MedPath backend took too long to respond."
        )
    except requests.exceptions.RequestException as e:
        return _error_response(str(e))


# ============================================================
# REGISTER
# ============================================================

def register_user(user_data: dict):
    """
    Register a new Patient, Doctor, or CHW.
    """

    return _post(
        "/register",
        user_data
    )


# ============================================================
# LOGIN
# ============================================================

def login_user(login_data: dict):
    """
    Login using email, password and role.

    Example:
        {
            "email": "test@example.com",
            "password": "Test@12345",
            "role": "patient"
        }
    """

    return _post(
        "/login",
        login_data
    )


# ============================================================
# CURRENT USER
# ============================================================

def get_current_user(user_id):
    """
    Get the currently logged-in user's information
    from FastAPI.

    The user ID is sent as a query parameter.
    """

    return _get(
        "/me",
        params={"user_id": user_id}
    )


# ============================================================
# UPDATE USER PROFILE
# ============================================================

def update_user_profile(user_id, data: dict):
    """
    Update user profile fields (name, mobile, dob, gender, doctor fields) in FastAPI / SQLite.
    """
    if not user_id:
        return _error_response("User ID is required.", status_code=400)
    return _put(
        f"/users/{user_id}",
        data=data
    )


# ============================================================
# GET PATIENT
# ============================================================

def get_patient(patient_id):
    """
    Get a patient's complete record from FastAPI.
    """

    if not patient_id:
        return _error_response(
            "Patient ID is required.",
            status_code=400
        )

    return _get(
        f"/patients/{patient_id}"
    )


# ============================================================
# GET PATIENT TIMELINE
# ============================================================

def get_patient_timeline(patient_id):
    """
    Get the healthcare timeline for a patient.

    This will be used later by:
        Patient dashboard
        Doctor dashboard
        CHW dashboard
        AI analysis
        AI chatbot
    """

    if not patient_id:
        return _error_response(
            "Patient ID is required.",
            status_code=400
        )

    return _get(
        f"/patients/{patient_id}/timeline"
    )


# ============================================================
# GET PATIENT MEDICAL DATA
# ============================================================

def get_patient_medical_data(patient_id):
    """
    Get medical information belonging to a patient.

    This will eventually provide the common data source for:
        - Analysis
        - Insights
        - Chatbot
        - Doctor view
        - CHW coordination
    """

    if not patient_id:
        return _error_response(
            "Patient ID is required.",
            status_code=400
        )

    return _get(
        f"/patients/{patient_id}/medical-data"
    )


# ============================================================
# HEALTH CHECK
# ============================================================

def check_backend():
    """
    Check whether the FastAPI backend is running.
    """

    return _get("/")


# ============================================================
# DEBUG USERS
# ============================================================

def get_debug_users():
    """
    Development-only helper.

    Used to verify that users are being stored
    correctly in SQLite.

    Remove this later before the final production version.
    """

    return _get("/debug/users")


# ============================================================
# CLINICAL EVIDENCE GRAPH
# ============================================================

def get_patient_evidence(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/evidence")


def get_patient_evidence_graph(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    res = _get(f"/patients/{patient_id}/evidence/graph")
    if getattr(res, "status_code", 500) == 200:
        return res
    # Fallback to local SQLite database directly
    try:
        from backend.database import SessionLocal, engine, Base
        from backend.models import EvidenceNode, EvidenceEdge
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
        edges = db.query(EvidenceEdge).filter(EvidenceEdge.patient_id == patient_id).all()
        data = {
            "nodes": [
                {
                    "id": n.id,
                    "patient_id": n.patient_id,
                    "evidence_type": n.evidence_type,
                    "name": n.name,
                    "value": n.value,
                    "unit": n.unit,
                    "date": n.date,
                    "source_document_id": n.source_document_id,
                    "source_document_name": n.source_document_name,
                    "source_type": n.source_type,
                    "confidence": n.confidence,
                    "verification_status": n.verification_status,
                    "evidence_state": n.evidence_state,
                    "created_at": n.created_at
                }
                for n in nodes
            ],
            "edges": [
                {
                    "id": e.id,
                    "patient_id": e.patient_id,
                    "source_node_id": e.source_node_id,
                    "target_node_id": e.target_node_id,
                    "relationship_type": e.relationship_type,
                    "confidence": e.confidence,
                    "created_at": e.created_at
                }
                for e in edges
            ]
        }
        db.close()
        class _LocalSuccessResponse:
            status_code = 200
            def json(self):
                return data
        return _LocalSuccessResponse()
    except Exception:
        return res


def get_evidence_details(patient_id: str, evidence_id: int):
    if not patient_id or not evidence_id:
        return _error_response("Patient ID and Evidence ID are required.", status_code=400)
    return _get(f"/patients/{patient_id}/evidence/{evidence_id}")


def ingest_patient_evidence(patient_id: str, payload: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    res = _post(f"/patients/{patient_id}/evidence/ingest", payload)
    if getattr(res, "status_code", 500) == 200:
        return res
    # Fallback to direct SQLite ingestion
    try:
        from backend.database import SessionLocal, engine, Base
        from backend.models import EvidenceNode, EvidenceEdge
        from datetime import datetime
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        created_nodes = {}
        for n_data in payload.get("nodes", []):
            ext_id = str(n_data.get("id"))
            existing = db.query(EvidenceNode).filter(
                EvidenceNode.patient_id == patient_id,
                EvidenceNode.name == n_data.get("name"),
                EvidenceNode.evidence_type == n_data.get("evidence_type")
            ).first()
            if existing:
                created_nodes[ext_id] = existing.id
            else:
                new_node = EvidenceNode(
                    patient_id=patient_id,
                    evidence_type=n_data.get("evidence_type", "CLINICAL_FINDING"),
                    name=n_data.get("name", "Unknown Finding"),
                    value=n_data.get("value"),
                    unit=n_data.get("unit"),
                    date=n_data.get("date"),
                    source_document_id=n_data.get("source_document_id"),
                    source_document_name=n_data.get("source_document_name"),
                    source_type=str(n_data.get("source_type", "MANUAL_ENTRY")),
                    confidence=str(n_data.get("confidence", "High")),
                    verification_status=n_data.get("verification_status", "Unconfirmed"),
                    evidence_state=n_data.get("evidence_state", "PRESENT"),
                    created_at=datetime.now().isoformat()
                )
                db.add(new_node)
                db.flush()
                created_nodes[ext_id] = new_node.id
        
        for e_data in payload.get("edges", []):
            src_ext = str(e_data.get("source_node_id"))
            tgt_ext = str(e_data.get("target_node_id"))
            s_id = created_nodes.get(src_ext, src_ext)
            t_id = created_nodes.get(tgt_ext, tgt_ext)
            try:
                s_int = int(s_id)
                t_int = int(t_id)
                edge = EvidenceEdge(
                    patient_id=patient_id,
                    source_node_id=s_int,
                    target_node_id=t_int,
                    relationship_type=e_data.get("relationship_type", "ASSOCIATED_WITH"),
                    confidence=e_data.get("confidence", "High"),
                    created_at=datetime.now().isoformat()
                )
                db.add(edge)
            except (ValueError, TypeError):
                pass
        db.commit()
        db.close()
        class _LocalIngestSuccess:
            status_code = 200
            def json(self):
                return {"status": "success", "message": "Ingested locally into SQLite"}
        return _LocalIngestSuccess()
    except Exception:
        return res


# ============================================================
# PATIENT-AWARE AI CHAT
# ============================================================

def send_patient_chat(patient_id: str, chat_data: dict, timeout: float = 18.0):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    if isinstance(chat_data, dict) and "patient_id" not in chat_data:
        chat_data["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/chat", chat_data, timeout=timeout)


def get_patient_ai_summary(patient_id: str, summary_data: dict = None, timeout: float = 25.0):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    data = summary_data or {}
    return _post(f"/patients/{patient_id}/ai-summary", data, timeout=timeout)


# ============================================================
# SIH26047 — CASE-TAKING CLIENT FUNCTIONS
# ============================================================

def start_case(
    patient_id: str,
    language: str = "en",
    consent_given: bool = True,
    doctor_id: str = None,
    doctor_name: str = None,
    ward: str = None,
    ward_info: str = None,
    chief_complaint: str = None,
    token_number: str = None,
    consultation_slot: str = None
):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    payload = {
        "language": language,
        "consent_given": consent_given,
        "doctor_id": doctor_id,
        "doctor_name": doctor_name,
        "ward": ward,
        "ward_info": ward_info,
        "chief_complaint": chief_complaint,
        "token_number": token_number,
        "consultation_slot": consultation_slot
    }
    # Clean out None values
    payload = {k: v for k, v in payload.items() if v is not None}
    return _post(f"/patients/{patient_id}/case/start", payload)


def submit_case_answer(
    patient_id: str,
    case_id: str,
    question_id: str,
    question_text: str,
    answer_text: str,
    input_method: str = "TEXT",
    category: str = "GENERAL"
):
    if not patient_id or not case_id:
        return _error_response("Patient ID and Case ID are required.", status_code=400)
    return _post(
        f"/patients/{patient_id}/case/{case_id}/answer",
        {
            "question_id": question_id,
            "question_text": question_text,
            "answer_text": answer_text,
            "input_method": input_method,
            "category": category
        }
    )


def get_latest_case(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/case/latest")


def submit_case_for_review(patient_id: str, case_id: str):
    if not patient_id or not case_id:
        return _error_response("Patient ID and Case ID are required.", status_code=400)
    return _post(f"/patients/{patient_id}/case/{case_id}/submit", {})


def confirm_case(
    patient_id: str,
    case_id: str,
    doctor_name: str,
    doctor_notes: str = None,
    confirmed_summary: str = None
):
    if not patient_id or not case_id:
        return _error_response("Patient ID and Case ID are required.", status_code=400)
    return _post(
        f"/patients/{patient_id}/case/{case_id}/confirm",
        {
            "doctor_name": doctor_name,
            "doctor_notes": doctor_notes,
            "confirmed_summary": confirmed_summary
        }
    )


def get_case_queue():
    return _get("/cases/queue")


def get_patient_fhir(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/fhir")


def get_patient_abha(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/abha")


# ============================================================
# CAREBRIDGE CONTINUUM CLIENT FUNCTIONS
# ============================================================

def get_patient_triage(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/triage")


def get_patient_care_gaps(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/care-gaps")


def create_hospital_referral(referral_data: dict):
    if not isinstance(referral_data, dict) or "patient_id" not in referral_data or "receiving_facility" not in referral_data:
        return _error_response("patient_id and receiving_facility are required.", status_code=400)
    return _post("/referrals", referral_data)


def get_hospital_referrals(patient_id: str = None):
    endpoint = f"/referrals?patient_id={patient_id}" if patient_id else "/referrals"
    return _get(endpoint)


# ============================================================
# CLINICAL NOTES CLIENT FUNCTIONS
# ============================================================

def create_clinical_note(patient_id: str, note_data: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    note_payload = dict(note_data)
    note_payload["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/notes", note_payload)


def get_clinical_notes(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/notes")


# ============================================================
# CARE PLANS CLIENT FUNCTIONS
# ============================================================

def create_care_plan(patient_id: str, plan_data: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    payload = dict(plan_data)
    payload["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/care-plans", payload)


def get_care_plans(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/care-plans")


# ============================================================
# CONSENT LEDGER CLIENT FUNCTIONS
# ============================================================

def update_patient_consent(patient_id: str, consent_data: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    payload = dict(consent_data)
    payload["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/consent", payload)


def get_patient_consent(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/consent")


# ============================================================
# AYUSH ASSESSMENT CLIENT FUNCTIONS
# ============================================================

def save_ayush_assessment(patient_id: str, ayush_data: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    payload = dict(ayush_data)
    payload["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/ayush-assessment", payload)


def get_latest_ayush_assessment(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/ayush-assessment")


# ============================================================
# PATIENT PREFERENCES CLIENT FUNCTIONS
# ============================================================

def update_patient_preferences(patient_id: str, pref_data: dict):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    payload = dict(pref_data)
    payload["patient_id"] = patient_id
    return _post(f"/patients/{patient_id}/preferences", payload)


def get_patient_preferences(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/preferences")


# ============================================================
# LONGITUDINAL PATTERN CLIENT FUNCTIONS
# ============================================================

def get_patient_longitudinal_patterns(patient_id: str):
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    return _get(f"/patients/{patient_id}/longitudinal-patterns")


# ============================================================
# DOCTORS CLIENT FUNCTIONS
# ============================================================

def get_registered_doctors(pathway: str = None):
    """Fetches list of all registered doctors from backend, optionally filtered by pathway."""
    params = {"pathway": pathway} if pathway else None
    return _get("/doctors", params=params)


FALLBACK_DOCTORS = [
    {
        "doctor_id": "DOC-016",
        "user_id": 16,
        "full_name": "Dr. Rameshwaran",
        "email": "rameshwaran07@gmail.com",
        "specialization": "General Medicine",
        "department": "General Medicine",
        "ward": "Ward A — General Outpatient Wing",
        "ward_info": "OPD Block 1, Floor 1 • Comprehensive Clinical Consultation, Triage & Preventive Care",
        "hospital": "Winterfell Hospital",
        "license_number": "MPD-1016",
        "pathway": "allopathy"
    },
    {
        "doctor_id": "DOC-010",
        "user_id": 10,
        "full_name": "Dr. Arvind Mehta",
        "email": "dr.mehta@aiia.gov.in",
        "specialization": "Ayurvedic & Holistic Medicine",
        "department": "AYUSH & Integrative Medicine",
        "ward": "Ward B — AYUSH Holistic Wing",
        "ward_info": "Block 3, Ground Floor • Constitutional Prakriti Assessment, Nadi Pariksha & Panchakarma",
        "hospital": "National Institute of Ayurveda (AIIA)",
        "license_number": "AYU-1010",
        "pathway": "ayush"
    },
    {
        "doctor_id": "DOC-018",
        "user_id": 18,
        "full_name": "Dr. Rohan Mehta",
        "email": "rohanmeta17@gmail.com",
        "specialization": "Cardiology",
        "department": "Cardiology",
        "ward": "Ward C — Cardiology Care Wing",
        "ward_info": "Cardiac Center, Floor 2 • Advanced Cardiac Evaluation, ECG & Echo Diagnostic Services",
        "hospital": "Kingsland Hospital",
        "license_number": "MPD-1018",
        "pathway": "allopathy"
    },
    {
        "doctor_id": "DOC-004",
        "user_id": 4,
        "full_name": "Dr. Jeenath",
        "email": "jeenatha@medpath.com",
        "specialization": "Cardiovascular Medicine",
        "department": "Cardiology",
        "ward": "Ward C — Cardiology Care Wing",
        "ward_info": "Cardiac Center, Floor 2 • Preventive Cardiology & Outpatient Diagnostics",
        "hospital": "MedPath General Hospital",
        "license_number": "MPD-1004",
        "pathway": "allopathy"
    }
]


def get_doctor_catalog(pathway: str = None) -> list:
    """Returns list of all available doctors with Doctor ID, Ward, Department, and Ward Info."""
    try:
        resp = get_registered_doctors(pathway=pathway)
        if resp and hasattr(resp, "status_code") and resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list) and len(data) > 0:
                for d in data:
                    if "doctor_id" not in d or not d["doctor_id"]:
                        d["doctor_id"] = f"DOC-{d.get('user_id', 1):03d}"
                    if "ward" not in d or not d["ward"]:
                        spec = (d.get("specialization") or "").lower()
                        if "cardio" in spec:
                            d["ward"] = "Ward C — Cardiology Care Wing"
                            d["ward_info"] = "Cardiac Center, Floor 2 • Advanced Cardiac Evaluation"
                        elif "ayush" in spec or "ayurved" in spec or d.get("pathway") == "ayush":
                            d["ward"] = "Ward B — AYUSH Holistic Wing"
                            d["ward_info"] = "Block 3, Ground Floor • Constitutional Assessment & Panchakarma"
                        else:
                            d["ward"] = "Ward A — General Outpatient Wing"
                            d["ward_info"] = "OPD Block 1, Floor 1 • Comprehensive Triage & Clinical Consultation"
                return data
    except Exception:
        pass

    if pathway:
        p_clean = pathway.strip().lower()
        if p_clean in ("ayush", "ayurveda"):
            return [d for d in FALLBACK_DOCTORS if d["pathway"] == "ayush"]
        elif p_clean in ("allopathy", "allopathic", "modern"):
            return [d for d in FALLBACK_DOCTORS if d["pathway"] == "allopathy"]
    return list(FALLBACK_DOCTORS)


# ============================================================
# DOCUMENT ANALYSIS PIPELINE CLIENT FUNCTIONS
# ============================================================

def upload_patient_document(patient_id: str, file_bytes: bytes, filename: str, content_type: str = "application/pdf"):
    """
    Uploads a document to the native FastAPI backend processing pipeline.
    """
    if not patient_id:
        return _error_response("Patient ID is required.", status_code=400)
    try:
        files = {
            "file": (filename, file_bytes, content_type)
        }
        return requests.post(
            f"{API_BASE_URL}/patients/{patient_id}/documents/upload",
            files=files,
            timeout=30
        )
    except requests.exceptions.ConnectionError:
        return _error_response("Cannot connect to MedPath backend. Make sure FastAPI is running on port 8000.")
    except Exception as e:
        return _error_response(str(e))


def get_document_status(document_id: str, patient_id: str = None):
    """
    Polls real-time document processing status from FastAPI.
    """
    if not document_id:
        return _error_response("Document ID is required.", status_code=400)
    endpoint = f"/patients/{patient_id}/documents/{document_id}/status" if patient_id else f"/documents/{document_id}/status"
    return _get(endpoint)


def get_document_details(patient_id: str, document_id: str):
    """
    Retrieves full document record with HTML review and structured clinical findings.
    """
    if not patient_id or not document_id:
        return _error_response("Patient ID and Document ID are required.", status_code=400)
    return _get(f"/patients/{patient_id}/documents/{document_id}")


def retry_document_analysis(patient_id: str, document_id: str):
    """
    Retries document analysis for a failed or interrupted document.
    """
    if not patient_id or not document_id:
        return _error_response("Patient ID and Document ID are required.", status_code=400)
    return _post(f"/patients/{patient_id}/documents/{document_id}/retry", {})





