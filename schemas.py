from pydantic import BaseModel
from typing import Optional, List, Dict, Any, Union


# ============================================================
# USER CREATE / REGISTRATION
# ============================================================

class UserCreate(BaseModel):

    # Common fields
    role: str
    full_name: str
    email: str
    mobile: str
    date_of_birth: str
    password: str

    # --------------------------------------------------------
    # Patient fields
    # --------------------------------------------------------

    gender: Optional[str] = None

    # --------------------------------------------------------
    # Doctor fields
    # --------------------------------------------------------

    specialization: Optional[str] = None
    license_number: Optional[str] = None
    hospital: Optional[str] = None

    # --------------------------------------------------------
    # CHW fields
    # --------------------------------------------------------

    employee_id: Optional[str] = None
    organization: Optional[str] = None
    region: Optional[str] = None


# ============================================================
# USER PROFILE UPDATE
# ============================================================

class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    mobile: Optional[str] = None
    date_of_birth: Optional[str] = None
    gender: Optional[str] = None
    specialization: Optional[str] = None
    license_number: Optional[str] = None
    hospital: Optional[str] = None
    employee_id: Optional[str] = None
    organization: Optional[str] = None
    region: Optional[str] = None


# ============================================================
# USER RESPONSE
# ============================================================

class UserResponse(BaseModel):

    # User ID
    user_id: str

    # Common user information
    role: str
    full_name: str
    email: str
    mobile: str
    date_of_birth: str

    # --------------------------------------------------------
    # Patient
    # --------------------------------------------------------

    gender: Optional[str] = None
    patient_id: Optional[str] = None

    # --------------------------------------------------------
    # Doctor
    # --------------------------------------------------------

    specialization: Optional[str] = None
    license_number: Optional[str] = None
    hospital: Optional[str] = None

    # --------------------------------------------------------
    # CHW
    # --------------------------------------------------------

    employee_id: Optional[str] = None
    organization: Optional[str] = None
    region: Optional[str] = None


# ============================================================
# USER LOGIN
# ============================================================

class UserLogin(BaseModel):

    email: str
    password: str
    role: str


# ============================================================
# EVIDENCE SCHEMAS
# ============================================================

VALID_EVIDENCE_STATES = {"PRESENT", "TESTED_NEGATIVE", "NOT_YET_TESTED"}

VALID_RELATIONSHIP_TYPES = {
    "SUPPORTS",
    "CONTRADICTS",
    "TEMPORAL",
    "ASSOCIATED_WITH",
    "DERIVED_FROM",
    "CORROBORATES",
    # Legacy relationship types preserved:
    "INDICATES",
    "CAUSES",
    "TREATED_BY",
    "CONFIRMS",
}


class EvidenceNodeCreate(BaseModel):
    evidence_type: str
    name: str
    value: Optional[str] = None
    unit: Optional[str] = None
    date: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_type: Optional[str] = "N8N_AI_ANALYSIS"
    confidence: Optional[str] = "High"
    verification_status: Optional[str] = "Confirmed"
    evidence_state: Optional[str] = "PRESENT"


class EvidenceNodeResponse(BaseModel):
    id: int
    patient_id: str
    evidence_type: str
    name: str
    value: Optional[str] = None
    unit: Optional[str] = None
    date: Optional[str] = None
    source_document_id: Optional[str] = None
    source_document_name: Optional[str] = None
    source_type: str
    confidence: str
    verification_status: str
    evidence_state: str
    created_at: str


class EvidenceEdgeCreate(BaseModel):
    source_node_id: int
    target_node_id: int
    relationship_type: str
    confidence: Optional[str] = "High"


class EvidenceEdgeResponse(BaseModel):
    id: int
    patient_id: str
    source_node_id: int
    target_node_id: int
    relationship_type: str
    confidence: Optional[str] = "High"
    created_at: str


class EvidenceGraphResponse(BaseModel):
    nodes: list[EvidenceNodeResponse]
    edges: list[EvidenceEdgeResponse]


# ============================================================
# CHAT & AI SUMMARIZATION SCHEMAS
# ============================================================

class PatientChatRequest(BaseModel):
    patient_id: Optional[str] = None
    question: str
    conversation_history: Optional[List[Dict[str, Any]]] = []
    role: Optional[str] = "Patient"
    language: Optional[str] = "en"


class PatientChatResponse(BaseModel):
    answer: str
    role: Optional[str] = "Patient"


class PatientAISummaryRequest(BaseModel):
    role: Optional[str] = "Patient"
    language: Optional[str] = "en"


class PatientAISummaryResponse(BaseModel):
    patient_journey_summary: str
    clinical_insights_summary: str
    role: Optional[str] = "Patient"
    journey_summary: Optional[str] = None
    clinical_insights: Optional[str] = None


# ============================================================
# SIH26047 CASE-TAKING SCHEMAS
# ============================================================

class CaseCreateRequest(BaseModel):
    language: Optional[str] = "en"
    consent_given: Optional[bool] = True
    doctor_id: Optional[str] = None
    doctor_name: Optional[str] = None
    ward: Optional[str] = None
    ward_info: Optional[str] = None
    chief_complaint: Optional[str] = None
    token_number: Optional[str] = None
    consultation_slot: Optional[str] = None


class CaseAnswerSubmitRequest(BaseModel):
    question_id: str
    question_text: str
    answer_text: str
    input_method: Optional[str] = "TEXT"  # VOICE, TEXT, TOUCH
    category: Optional[str] = "GENERAL"


class CaseAnswerResponse(BaseModel):
    id: int
    case_id: str
    patient_id: str
    question_id: str
    question_text: str
    answer_text: str
    input_method: str
    category: str
    timestamp: str


class CaseResponse(BaseModel):
    id: int
    case_id: str
    patient_id: str
    status: str
    language: str
    consent_given: bool
    consent_timestamp: Optional[str] = None
    chief_complaint: Optional[str] = None
    hpi_data: Optional[str] = None
    past_history: Optional[str] = None
    medications: Optional[str] = None
    allergies: Optional[str] = None
    lifestyle: Optional[str] = None
    ayush_data: Optional[str] = None
    red_flags: Optional[str] = None
    ai_summary: Optional[str] = None
    doctor_notes: Optional[str] = None
    doctor_confirmed: bool = False
    doctor_confirmed_by: Optional[str] = None
    doctor_confirmed_at: Optional[str] = None
    doctor_id: Optional[str] = None
    doctor_name: Optional[str] = None
    ward: Optional[str] = None
    ward_info: Optional[str] = None
    token_number: Optional[str] = None
    consultation_slot: Optional[str] = None
    created_at: str
    updated_at: str


class DoctorConfirmRequest(BaseModel):
    doctor_name: str
    doctor_notes: Optional[str] = None
    confirmed_summary: Optional[str] = None


class CaseQueueItem(BaseModel):
    case_id: str
    patient_id: str
    patient_name: str
    age: Optional[int] = None
    gender: Optional[str] = None
    chief_complaint: Optional[str] = None
    status: str
    has_red_flags: bool = False
    red_flag_count: int = 0
    triage_acuity: Optional[str] = "P4"
    triage_label: Optional[str] = "P4 — Routine"
    created_at: str
    updated_at: str


# ============================================================
# HOSPITAL REFERRAL SCHEMAS (CareBridge Continuum)
# ============================================================

class ReferralCreateRequest(BaseModel):
    patient_id: str
    case_id: Optional[str] = None
    priority: Optional[str] = "P2 - High Priority"
    receiving_facility: str
    reason: str
    clinical_notes: Optional[str] = None
    referred_by: Optional[str] = "Attending Physician"


class ReferralResponse(BaseModel):
    id: int
    referral_id: str
    patient_id: str
    case_id: Optional[str] = None
    priority: str
    receiving_facility: str
    reason: str
    clinical_notes: Optional[str] = None
    referred_by: str
    status: str
    created_at: str
    updated_at: str


# ============================================================
# CLINICAL NOTE SCHEMAS
# ============================================================

class ClinicalNoteCreate(BaseModel):
    patient_id: str
    author_id: Optional[str] = None
    author_name: Optional[str] = "Clinical Staff"
    author_role: Optional[str] = "Doctor"
    note_text: str
    category: Optional[str] = "General"


class ClinicalNoteResponse(BaseModel):
    id: int
    patient_id: str
    author_id: Optional[str] = None
    author_name: str
    author_role: str
    note_text: str
    category: str
    created_at: str
    updated_at: str


# ============================================================
# CARE PLAN SCHEMAS
# ============================================================

class CarePlanCreate(BaseModel):
    patient_id: str
    doctor_name: Optional[str] = "Attending Physician"
    title: Optional[str] = "Longitudinal Care Plan"
    diagnosis_summary: Optional[str] = None
    medications_prescribed: Optional[Union[str, List[str]]] = None
    investigations_ordered: Optional[Union[str, List[str]]] = None
    lifestyle_recommendations: Optional[Union[str, List[str]]] = None
    patient_tasks: Optional[Union[str, List[str]]] = None
    follow_up_date: Optional[str] = None
    status: Optional[str] = "ACTIVE"



class CarePlanResponse(BaseModel):
    id: int
    plan_id: str
    patient_id: str
    doctor_name: str
    title: str
    diagnosis_summary: Optional[str] = None
    medications_prescribed: Optional[str] = None
    investigations_ordered: Optional[str] = None
    lifestyle_recommendations: Optional[str] = None
    patient_tasks: Optional[str] = None
    follow_up_date: Optional[str] = None
    status: str
    created_at: str
    updated_at: str


# ============================================================
# CONSENT RECORD SCHEMAS
# ============================================================

class ConsentRecordCreate(BaseModel):
    patient_id: str
    consent_category: Optional[str] = None
    status: Optional[str] = "GRANTED"
    version: Optional[str] = "v1.0"
    storage_consent: Optional[bool] = None
    ai_processing_consent: Optional[bool] = None
    document_parsing_consent: Optional[bool] = None
    doctor_sharing_consent: Optional[bool] = None
    ayush_data_consent: Optional[bool] = None
    voice_processing_consent: Optional[bool] = None


class ConsentRecordResponse(BaseModel):
    id: int
    patient_id: str
    consent_category: str
    status: str
    version: str
    timestamp: str
    updated_at: str


# ============================================================
# AYUSH ASSESSMENT SCHEMAS
# ============================================================

class AYUSHAssessmentCreate(BaseModel):
    patient_id: str
    assessed_by: Optional[str] = "AYUSH Clinician"
    prakriti_vata: Optional[Union[str, float, int]] = None
    prakriti_pitta: Optional[Union[str, float, int]] = None
    prakriti_kapha: Optional[Union[str, float, int]] = None
    prakriti_notes: Optional[str] = None
    vikriti_state: Optional[str] = None
    agni_state: Optional[str] = None
    koshtha_state: Optional[str] = None
    ahara_vihara_data: Optional[Union[str, Dict[str, Any], List[Any]]] = None
    nidana_factors: Optional[Union[str, Dict[str, Any], List[Any]]] = None
    samprapti_narrative: Optional[str] = None
    dashavidha_data: Optional[Union[str, Dict[str, Any], List[Any]]] = None
    trividha_data: Optional[Union[str, Dict[str, Any], List[Any]]] = None
    ashtavidha_data: Optional[Union[str, Dict[str, Any], List[Any]]] = None



class AYUSHAssessmentResponse(BaseModel):
    id: int
    patient_id: str
    assessed_by: str
    prakriti_vata: Optional[str] = None
    prakriti_pitta: Optional[str] = None
    prakriti_kapha: Optional[str] = None
    prakriti_notes: Optional[str] = None
    vikriti_state: Optional[str] = None
    agni_state: Optional[str] = None
    koshtha_state: Optional[str] = None
    ahara_vihara_data: Optional[str] = None
    nidana_factors: Optional[str] = None
    samprapti_narrative: Optional[str] = None
    dashavidha_data: Optional[str] = None
    trividha_data: Optional[str] = None
    ashtavidha_data: Optional[str] = None
    assessed_at: str
    updated_at: str


# ============================================================
# PATIENT PREFERENCE SCHEMAS
# ============================================================

class PatientPreferenceUpdate(BaseModel):
    patient_id: str
    large_text: Optional[bool] = False
    high_contrast: Optional[bool] = False
    audio_guided: Optional[bool] = False
    language: Optional[str] = "en"


class PatientPreferenceResponse(BaseModel):
    id: int
    patient_id: str
    large_text: bool
    high_contrast: bool
    audio_guided: bool
    language: str
    updated_at: str



