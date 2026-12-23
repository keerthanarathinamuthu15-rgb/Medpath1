from sqlalchemy import Column, Integer, String, Text, Boolean
try:
    from .database import Base
except ImportError:
    from database import Base




# ============================================================
# USER TABLE
# ============================================================

class User(Base):

    __tablename__ = "users"

    # --------------------------------------------------------
    # Primary Key
    # --------------------------------------------------------

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # --------------------------------------------------------
    # Common User Information
    # --------------------------------------------------------

    role = Column(
        String,
        nullable=False
    )

    full_name = Column(
        String,
        nullable=False
    )

    email = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    mobile = Column(
        String,
        nullable=False
    )

    date_of_birth = Column(
        String,
        nullable=False
    )

    gender = Column(
        String,
        nullable=True
    )

    password = Column(
        String,
        nullable=False
    )

    # --------------------------------------------------------
    # Doctor Information
    # --------------------------------------------------------

    specialization = Column(
        String,
        nullable=True
    )

    license_number = Column(
        String,
        nullable=True
    )

    hospital = Column(
        String,
        nullable=True
    )

    # --------------------------------------------------------
    # CHW Information
    # --------------------------------------------------------

    employee_id = Column(
        String,
        nullable=True
    )

    organization = Column(
        String,
        nullable=True
    )

    region = Column(
        String,
        nullable=True
    )


# ============================================================
# PATIENT TABLE
# ============================================================

class Patient(Base):

    __tablename__ = "patients"

    # --------------------------------------------------------
    # Internal Patient Database ID
    # --------------------------------------------------------

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # --------------------------------------------------------
    # MedPath Patient ID
    # Example: MP00001
    # --------------------------------------------------------

    patient_id = Column(
        String,
        unique=True,
        nullable=False,
        index=True
    )

    # --------------------------------------------------------
    # Link Patient to User
    # Patient.linked_user_id → User.id
    # --------------------------------------------------------

    linked_user_id = Column(
        Integer,
        nullable=False,
        index=True
    )

    # --------------------------------------------------------
    # Patient Information
    # --------------------------------------------------------

    name = Column(
        String,
        nullable=False
    )

    date_of_birth = Column(
        String,
        nullable=False
    )

    gender = Column(
        String,
        nullable=True
    )

    phone = Column(
        String,
        nullable=True
    )


# ============================================================
# EVIDENCE NODE TABLE
# ============================================================

class EvidenceNode(Base):
    """
    Stores individual evidence nodes in the MedPath Clinical Evidence Graph.
    
    Supported evidence_state values:
    - PRESENT: Clinical finding/symptom present or lab test result abnormal/positive.
    - TESTED_NEGATIVE: Test performed and result was normal/negative or symptom explicitly absent.
    - NOT_YET_TESTED: Test recommended/ordered but not yet performed or no result available.
    """

    __tablename__ = "evidence_nodes"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        nullable=False,
        index=True
    )

    evidence_type = Column(
        String,
        nullable=False
    )

    name = Column(
        String,
        nullable=False
    )

    value = Column(
        String,
        nullable=True
    )

    unit = Column(
        String,
        nullable=True
    )

    date = Column(
        String,
        nullable=True
    )

    source_document_id = Column(
        String,
        nullable=True
    )

    source_document_name = Column(
        String,
        nullable=True
    )

    source_type = Column(
        String,
        nullable=False,
        default="N8N_AI_ANALYSIS"
    )

    confidence = Column(
        String,
        nullable=False,
        default="High"
    )

    verification_status = Column(
        String,
        nullable=False,
        default="Confirmed"
    )

    evidence_state = Column(
        String,
        nullable=False,
        default="PRESENT"
    )

    created_at = Column(
        String,
        nullable=False
    )


# ============================================================
# EVIDENCE EDGE TABLE
# ============================================================

class EvidenceEdge(Base):
    """
    Stores directed relationships/edges between evidence nodes and hypotheses.
    
    Supported relationship_type values:
    - SUPPORTS: Evidence supports hypothesis/pattern.
    - CONTRADICTS: Evidence refutes or contradicts hypothesis/pattern.
    - TEMPORAL: Time-sequence relation between events/findings.
    - ASSOCIATED_WITH: Clinical association between findings.
    - DERIVED_FROM: Evidence derived from document/note.
    - CORROBORATES: Finding corroborates another finding.
    - Legacy types: INDICATES, CAUSES, TREATED_BY, CONFIRMS.
    """

    __tablename__ = "evidence_edges"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        nullable=False,
        index=True
    )

    source_node_id = Column(
        Integer,
        nullable=False,
        index=True
    )

    target_node_id = Column(
        Integer,
        nullable=False,
        index=True
    )

    relationship_type = Column(
        String,
        nullable=False
    )

    confidence = Column(
        String,
        nullable=True,
        default="High"
    )

    created_at = Column(
        String,
        nullable=False
    )


# ============================================================
# CLINICAL CASE TABLE (SIH26047)
# ============================================================

class ClinicalCase(Base):
    """
    Stores comprehensive pre-consultation health intake cases.
    Supported status values:
    - IN_PROGRESS: Patient is answering intake questions
    - SUBMITTED: Patient has reviewed and submitted for physician review
    - REVIEWED: Physician has opened and reviewed the case
    - CONFIRMED: Physician has verified, edited, and signed off the case
    """

    __tablename__ = "clinical_cases"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    case_id = Column(
        String,
        unique=True,
        index=True,
        nullable=False
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    status = Column(
        String,
        default="IN_PROGRESS",
        nullable=False
    )

    language = Column(
        String,
        default="en",
        nullable=False
    )

    consent_given = Column(
        Boolean,
        default=True,
        nullable=False
    )

    consent_timestamp = Column(
        String,
        nullable=True
    )

    chief_complaint = Column(
        String,
        nullable=True
    )

    hpi_data = Column(
        Text,
        nullable=True
    )

    past_history = Column(
        Text,
        nullable=True
    )

    medications = Column(
        Text,
        nullable=True
    )

    allergies = Column(
        Text,
        nullable=True
    )

    lifestyle = Column(
        Text,
        nullable=True
    )

    ayush_data = Column(
        Text,
        nullable=True
    )

    red_flags = Column(
        Text,
        nullable=True
    )

    ai_summary = Column(
        Text,
        nullable=True
    )

    doctor_notes = Column(
        Text,
        nullable=True
    )

    doctor_confirmed = Column(
        Boolean,
        default=False,
        nullable=False
    )

    doctor_confirmed_by = Column(
        String,
        nullable=True
    )

    doctor_confirmed_at = Column(
        String,
        nullable=True
    )

    doctor_id = Column(
        String,
        nullable=True,
        index=True
    )

    doctor_name = Column(
        String,
        nullable=True
    )

    ward = Column(
        String,
        nullable=True
    )

    ward_info = Column(
        String,
        nullable=True
    )

    token_number = Column(
        String,
        nullable=True,
        index=True
    )

    consultation_slot = Column(
        String,
        nullable=True
    )

    created_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# CASE ANSWER TABLE (SIH26047)
# ============================================================

class CaseAnswer(Base):
    """
    Stores individual answers provided during the conversational case-taking interview.
    Tracks input method (VOICE, TEXT, TOUCH) and clinical category.
    """

    __tablename__ = "case_answers"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    case_id = Column(
        String,
        index=True,
        nullable=False
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    question_id = Column(
        String,
        nullable=False
    )

    question_text = Column(
        String,
        nullable=False
    )

    answer_text = Column(
        Text,
        nullable=False
    )

    input_method = Column(
        String,
        default="TEXT",
        nullable=False
    )

    category = Column(
        String,
        default="GENERAL",
        nullable=False
    )

    timestamp = Column(
        String,
        nullable=False
    )


# ============================================================
# HOSPITAL REFERRAL TABLE (CareBridge Clinical Continuum)
# ============================================================

class HospitalReferral(Base):
    """
    Stores tertiary care referrals initiated during clinical consultation or triage.
    Tracks receiving facility, urgency, reason, and transit status.
    """
    __tablename__ = "hospital_referrals"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    referral_id = Column(
        String,
        unique=True,
        index=True,
        nullable=False
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    case_id = Column(
        String,
        nullable=True
    )

    priority = Column(
        String,
        default="P2 - High Priority",
        nullable=False
    )

    receiving_facility = Column(
        String,
        nullable=False
    )

    reason = Column(
        String,
        nullable=False
    )

    clinical_notes = Column(
        Text,
        nullable=True
    )

    referred_by = Column(
        String,
        default="Attending Physician",
        nullable=False
    )

    status = Column(
        String,
        default="INITIATED",
        nullable=False
    )

    created_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# CLINICAL NOTE TABLE
# ============================================================

class ClinicalNote(Base):
    """
    Stores persistent clinical consultation notes, AYUSH practitioner notes,
    and care coordination observations with author attribution and audit dates.
    """
    __tablename__ = "clinical_notes"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    author_id = Column(
        String,
        nullable=True
    )

    author_name = Column(
        String,
        nullable=False,
        default="Clinical Staff"
    )

    author_role = Column(
        String,
        nullable=False,
        default="Doctor"
    )

    note_text = Column(
        Text,
        nullable=False
    )

    category = Column(
        String,
        default="General",
        nullable=False
    )

    created_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# CARE PLAN TABLE
# ============================================================

class CarePlan(Base):
    """
    Stores active and historical patient care plans, including prescribed regimens,
    lifestyle modifications, investigative orders, patient tasks, and follow-up milestones.
    """
    __tablename__ = "care_plans"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    plan_id = Column(
        String,
        unique=True,
        index=True,
        nullable=False
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    doctor_name = Column(
        String,
        nullable=False,
        default="Attending Physician"
    )

    title = Column(
        String,
        nullable=False,
        default="Longitudinal Care Plan"
    )

    diagnosis_summary = Column(
        Text,
        nullable=True
    )

    medications_prescribed = Column(
        Text,
        nullable=True
    )

    investigations_ordered = Column(
        Text,
        nullable=True
    )

    lifestyle_recommendations = Column(
        Text,
        nullable=True
    )

    patient_tasks = Column(
        Text,
        nullable=True
    )

    follow_up_date = Column(
        String,
        nullable=True
    )

    status = Column(
        String,
        default="ACTIVE",
        nullable=False
    )

    created_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# CONSENT RECORD TABLE
# ============================================================

class ConsentRecord(Base):
    """
    Granular, timestamped patient consent ledger for data storage,
    AI processing, document parsing, doctor sharing, and speech transcription.
    """
    __tablename__ = "consent_records"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    consent_category = Column(
        String,
        nullable=False
    )

    status = Column(
        String,
        default="GRANTED",
        nullable=False
    )

    version = Column(
        String,
        default="v1.0",
        nullable=False
    )

    timestamp = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# AYUSH ASSESSMENT TABLE
# ============================================================

class AYUSHAssessment(Base):
    """
    Comprehensive Ayurvedic clinical assessment capturing Prakriti, Vikriti,
    Agni, Koshtha, Ahara-Vihara, Nidana, Samprapti, Dashavidha, Trividha, and Ashtavidha Pariksha.
    """
    __tablename__ = "ayush_assessments"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    assessed_by = Column(
        String,
        default="AYUSH Clinician",
        nullable=False
    )

    prakriti_vata = Column(
        String,
        nullable=True
    )

    prakriti_pitta = Column(
        String,
        nullable=True
    )

    prakriti_kapha = Column(
        String,
        nullable=True
    )

    prakriti_notes = Column(
        Text,
        nullable=True
    )

    vikriti_state = Column(
        Text,
        nullable=True
    )

    agni_state = Column(
        String,
        nullable=True
    )

    koshtha_state = Column(
        String,
        nullable=True
    )

    ahara_vihara_data = Column(
        Text,
        nullable=True
    )

    nidana_factors = Column(
        Text,
        nullable=True
    )

    samprapti_narrative = Column(
        Text,
        nullable=True
    )

    dashavidha_data = Column(
        Text,
        nullable=True
    )

    trividha_data = Column(
        Text,
        nullable=True
    )

    ashtavidha_data = Column(
        Text,
        nullable=True
    )

    assessed_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# PATIENT PREFERENCES TABLE
# ============================================================

class PatientPreference(Base):
    """
    Stores patient accessibility configurations (Large Text, High Contrast,
    Audio Guided Mode) and preferred localization language.
    """
    __tablename__ = "patient_preferences"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    patient_id = Column(
        String,
        unique=True,
        index=True,
        nullable=False
    )

    large_text = Column(
        Boolean,
        default=False,
        nullable=False
    )

    high_contrast = Column(
        Boolean,
        default=False,
        nullable=False
    )

    audio_guided = Column(
        Boolean,
        default=False,
        nullable=False
    )

    language = Column(
        String,
        default="en",
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )


# ============================================================
# DOCUMENT RECORD TABLE
# ============================================================

class DocumentRecord(Base):
    """
    Stores uploaded medical documents, native analysis pipeline states,
    extracted clinical content, and structured findings.
    
    Status states:
    - UPLOADED: File saved to disk, queued for processing.
    - PROCESSING: Text extraction and document classification in progress.
    - ANALYZING: LLM clinical reasoning and pattern extraction in progress.
    - COMPLETED: Analysis successfully completed and persisted.
    - FAILED: Processing failed with error_message recorded.
    """
    __tablename__ = "document_records"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    document_id = Column(
        String,
        unique=True,
        index=True,
        nullable=False
    )

    patient_id = Column(
        String,
        index=True,
        nullable=False
    )

    filename = Column(
        String,
        nullable=False
    )

    file_type = Column(
        String,
        nullable=False,
        default="application/pdf"
    )

    file_size_kb = Column(
        String,
        nullable=True
    )

    file_path = Column(
        String,
        nullable=False
    )

    status = Column(
        String,
        nullable=False,
        default="UPLOADED",
        index=True
    )

    document_type = Column(
        String,
        nullable=True,
        default="Medical Document"
    )

    error_message = Column(
        Text,
        nullable=True
    )

    raw_text = Column(
        Text,
        nullable=True
    )

    analysis_summary = Column(
        Text,
        nullable=True
    )

    analysis_html = Column(
        Text,
        nullable=True
    )

    analysis_json = Column(
        Text,
        nullable=True
    )

    created_at = Column(
        String,
        nullable=False
    )

    updated_at = Column(
        String,
        nullable=False
    )




