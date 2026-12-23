from typing import Optional, List, Dict, Any
import os
import uuid
import json
import logging
from datetime import datetime
from dotenv import load_dotenv

# Load environment configuration from .env file
load_dotenv()

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

try:
    from .database import Base, engine, get_db, SessionLocal
    from .models import (
        User, Patient, EvidenceNode, EvidenceEdge, ClinicalCase, CaseAnswer, HospitalReferral,
        ClinicalNote, CarePlan, ConsentRecord, AYUSHAssessment, PatientPreference, DocumentRecord
    )
    from .schemas import (
        UserCreate, UserResponse, UserLogin, UserProfileUpdate,
        EvidenceNodeCreate, EvidenceEdgeCreate,
        PatientChatRequest, PatientChatResponse,
        PatientAISummaryRequest, PatientAISummaryResponse,
        CaseCreateRequest, CaseAnswerSubmitRequest,
        CaseAnswerResponse, CaseResponse,
        DoctorConfirmRequest, CaseQueueItem,
        ReferralCreateRequest, ReferralResponse,
        ClinicalNoteCreate, ClinicalNoteResponse,
        CarePlanCreate, CarePlanResponse,
        ConsentRecordCreate, ConsentRecordResponse,
        AYUSHAssessmentCreate, AYUSHAssessmentResponse,
        PatientPreferenceUpdate, PatientPreferenceResponse
    )
    from .case_engine import (
        QUESTION_CATALOG, evaluate_red_flags,
        extract_clinical_dimensions, determine_next_question,
        parse_ayush_profile, generate_physician_summary,
        calculate_triage_acuity, detect_clinical_care_gaps,
        generate_referral_recommendation
    )
    from .fhir_service import generate_mock_abha, export_fhir_r4_bundle
    from .document_engine import process_document_pipeline, extract_text_from_pdf, build_html_review
except ImportError:
    from database import Base, engine, get_db, SessionLocal
    from models import (
        User, Patient, EvidenceNode, EvidenceEdge, ClinicalCase, CaseAnswer, HospitalReferral,
        ClinicalNote, CarePlan, ConsentRecord, AYUSHAssessment, PatientPreference, DocumentRecord
    )
    from schemas import (
        UserCreate, UserResponse, UserLogin, UserProfileUpdate,
        EvidenceNodeCreate, EvidenceEdgeCreate,
        PatientChatRequest, PatientChatResponse,
        PatientAISummaryRequest, PatientAISummaryResponse,
        CaseCreateRequest, CaseAnswerSubmitRequest,
        CaseAnswerResponse, CaseResponse,
        DoctorConfirmRequest, CaseQueueItem,
        ReferralCreateRequest, ReferralResponse,
        ClinicalNoteCreate, ClinicalNoteResponse,
        CarePlanCreate, CarePlanResponse,
        ConsentRecordCreate, ConsentRecordResponse,
        AYUSHAssessmentCreate, AYUSHAssessmentResponse,
        PatientPreferenceUpdate, PatientPreferenceResponse
    )
    from case_engine import (
        QUESTION_CATALOG, evaluate_red_flags,
        extract_clinical_dimensions, determine_next_question,
        parse_ayush_profile, generate_physician_summary,
        calculate_triage_acuity, detect_clinical_care_gaps,
        generate_referral_recommendation
    )
    from fhir_service import generate_mock_abha, export_fhir_r4_bundle
    from document_engine import process_document_pipeline, extract_text_from_pdf, build_html_review



# ============================================================
# DATABASE INITIALIZATION
# ============================================================

Base.metadata.create_all(bind=engine)


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="MedPath API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# ============================================================
# ROOT & HEALTH
# ============================================================

@app.get("/")
def root():
    return {
        "message": "MedPath backend is running",
        "service": "MedPath FastAPI Core",
        "status": "online"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "MedPath FastAPI Core",
        "timestamp": datetime.now().isoformat()
    }


# ============================================================
# STARTUP LIFECYCLE: CLEANUP STUCK DOCUMENTS
# ============================================================

@app.on_event("startup")
def cleanup_interrupted_documents():
    """
    Marks any documents stuck in PROCESSING or ANALYZING as FAILED on startup
    so old hung uploads can be retried immediately.
    """
    db = SessionLocal()
    try:
        stuck_docs = db.query(DocumentRecord).filter(
            DocumentRecord.status.in_(["PROCESSING", "ANALYZING", "UPLOADED"])
        ).all()
        for doc in stuck_docs:
            doc.status = "FAILED"
            doc.error_message = "Analysis was interrupted when the server restarted. Please click Retry to re-process."
            doc.updated_at = datetime.now().isoformat()
        if stuck_docs:
            db.commit()
    except Exception as e:
        pass
    finally:
        db.close()


# ============================================================
# DOCUMENT ANALYSIS PIPELINE ENDPOINTS
# ============================================================

UPLOADS_BASE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "uploads")
PATIENTS_DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "patients.json")


def _load_patient_from_json(patient_id: str) -> dict:
    candidates = [
        PATIENTS_DATA_PATH,
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "patients.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "patients.json"),
        os.path.join("data", "patients.json")
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if patient_id in data:
                        return data[patient_id]
            except Exception as e:
                logging.error(f"[PATIENT_LOAD] Error reading {p}: {e}")
    return {}


@app.post("/patients/{patient_id}/documents/upload")
async def upload_patient_document(
    patient_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Uploads a patient PDF document, persists it to disk, creates a DocumentRecord
    with status UPLOADED, and starts asynchronous native background processing.
    """
    if not file.filename.lower().endswith(".pdf") and file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Invalid file format. Only PDF documents are supported for clinical analysis."
        )

    # 1. Prepare storage directory
    patient_upload_dir = os.path.join(UPLOADS_BASE_DIR, str(patient_id))
    os.makedirs(patient_upload_dir, exist_ok=True)

    safe_filename = os.path.basename(file.filename)
    file_path = os.path.join(patient_upload_dir, safe_filename)

    # 2. Read and save file content
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:  # 10 MB limit
        raise HTTPException(
            status_code=400,
            detail="File size exceeds maximum allowed limit of 10 MB."
        )

    with open(file_path, "wb") as f:
        f.write(content)

    file_size_kb = str(round(len(content) / 1024, 1))
    document_id = f"DOC_{uuid.uuid4().hex[:8].upper()}"
    now_str = datetime.now().isoformat()

    # 3. Create DocumentRecord in DB
    doc_record = DocumentRecord(
        document_id=document_id,
        patient_id=patient_id,
        filename=safe_filename,
        file_type=file.content_type or "application/pdf",
        file_size_kb=file_size_kb,
        file_path=file_path,
        status="UPLOADED",
        document_type="Medical Document",
        error_message=None,
        created_at=now_str,
        updated_at=now_str
    )
    db.add(doc_record)
    db.commit()
    db.refresh(doc_record)

    # 4. Also register into patients.json
    try:
        if os.path.exists(PATIENTS_DATA_PATH):
            with open(PATIENTS_DATA_PATH, "r", encoding="utf-8") as pf:
                patients_data = json.load(pf)
            p_rec = patients_data.get(patient_id)
            if p_rec:
                p_rec.setdefault("documents", []).append({
                    "id": document_id,
                    "name": safe_filename,
                    "type": file.content_type or "application/pdf",
                    "size_kb": float(file_size_kb),
                    "uploadedAt": now_str,
                    "file_path": os.path.relpath(file_path, os.path.dirname(UPLOADS_BASE_DIR)),
                    "status": "Uploaded",
                    "processing_status": "Processing",
                    "analysis_status": "Processing",
                    "document_id": document_id
                })
                with open(PATIENTS_DATA_PATH, "w", encoding="utf-8") as pf:
                    json.dump(patients_data, pf, indent=2)
    except Exception as e:
        pass

    # 5. Dispatch background processing
    background_tasks.add_task(process_document_pipeline, document_id, patient_id, file_path)

    return {
        "document_id": document_id,
        "patient_id": patient_id,
        "filename": safe_filename,
        "status": "UPLOADED",
        "message": "Document uploaded successfully. AI clinical analysis started in background."
    }


@app.get("/patients/{patient_id}/documents/{document_id}/status")
@app.get("/documents/{document_id}/status")
def get_document_status(
    document_id: str,
    patient_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Returns real-time processing status of a document for frontend polling.
    """
    doc = db.query(DocumentRecord).filter(DocumentRecord.document_id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found.")

    return {
        "document_id": doc.document_id,
        "patient_id": doc.patient_id,
        "filename": doc.filename,
        "status": doc.status,
        "document_type": doc.document_type,
        "error_message": doc.error_message,
        "analysis_available": doc.status == "COMPLETED",
        "created_at": doc.created_at,
        "updated_at": doc.updated_at
    }


@app.get("/patients/{patient_id}/documents/{document_id}")
def get_document_details(
    patient_id: str,
    document_id: str,
    db: Session = Depends(get_db)
):
    """
    Returns full document record, HTML report, and structured JSON clinical reasoning.
    """
    doc = db.query(DocumentRecord).filter(
        DocumentRecord.document_id == document_id,
        DocumentRecord.patient_id == patient_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {document_id} for patient {patient_id} not found.")

    parsed_json = {}
    if doc.analysis_json:
        try:
            parsed_json = json.loads(doc.analysis_json)
        except Exception:
            pass

    return {
        "document_id": doc.document_id,
        "patient_id": doc.patient_id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "file_size_kb": doc.file_size_kb,
        "status": doc.status,
        "document_type": doc.document_type,
        "error_message": doc.error_message,
        "analysis_summary": doc.analysis_summary,
        "analysis_html": doc.analysis_html,
        "analysis_data": parsed_json,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at
    }


@app.post("/patients/{patient_id}/documents/{document_id}/retry")
def retry_document_analysis(
    patient_id: str,
    document_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Retries document analysis for a failed or interrupted document.
    """
    doc = db.query(DocumentRecord).filter(
        DocumentRecord.document_id == document_id,
        DocumentRecord.patient_id == patient_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found.")

    if not os.path.exists(doc.file_path):
        raise HTTPException(status_code=400, detail="Document file is no longer present on server disk.")

    doc.status = "UPLOADED"
    doc.error_message = None
    doc.updated_at = datetime.now().isoformat()
    db.commit()

    background_tasks.add_task(process_document_pipeline, document_id, patient_id, doc.file_path)

    return {
        "document_id": document_id,
        "patient_id": patient_id,
        "status": "UPLOADED",
        "message": "Document re-queued for AI analysis."
    }



# ============================================================
# CONVERT USER DATABASE OBJECT TO RESPONSE
# ============================================================

def user_to_response(user, patient_id=None):

    return {
        "user_id": str(user.id),

        "role": user.role,

        "full_name": user.full_name,

        "email": user.email,

        "mobile": user.mobile,

        "date_of_birth": user.date_of_birth,

        "gender": user.gender,

        "patient_id": patient_id,

        "specialization": user.specialization,

        "license_number": user.license_number,

        "hospital": user.hospital,

        "employee_id": user.employee_id,

        "organization": user.organization,

        "region": user.region
    }


# ============================================================
# REGISTER USER
# ============================================================

@app.post(
    "/register",
    response_model=UserResponse
)
def register_user(
    user: UserCreate,
    db: Session = Depends(get_db)
):

    # --------------------------------------------------------
    # Clean input
    # --------------------------------------------------------

    email = user.email.strip().lower()
    role = user.role.strip().lower()

    # --------------------------------------------------------
    # Validate role
    # --------------------------------------------------------

    if role not in ["patient", "doctor", "chw"]:

        raise HTTPException(
            status_code=400,
            detail="Invalid role. Choose Patient, Doctor, or CHW."
        )

    # --------------------------------------------------------
    # Check whether email already exists
    # --------------------------------------------------------

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user:

        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # --------------------------------------------------------
    # Create User
    # --------------------------------------------------------

    new_user = User(

        role=role,

        full_name=user.full_name.strip(),

        email=email,

        mobile=user.mobile.strip(),

        date_of_birth=user.date_of_birth,

        gender=user.gender,

        password=user.password,

        # Doctor fields
        specialization=user.specialization,

        license_number=user.license_number,

        hospital=user.hospital,

        # CHW fields
        employee_id=user.employee_id,

        organization=user.organization,

        region=user.region
    )

    # --------------------------------------------------------
    # Save User
    # --------------------------------------------------------

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # --------------------------------------------------------
    # Patient ID
    # --------------------------------------------------------

    patient_id = None

    if role == "patient":

        patient_id = f"MP{new_user.id:05d}"

        new_patient = Patient(

            patient_id=patient_id,

            linked_user_id=new_user.id,

            name=user.full_name.strip(),

            date_of_birth=user.date_of_birth,

            gender=user.gender,

            phone=user.mobile.strip()
        )

        db.add(new_patient)
        db.commit()
        db.refresh(new_patient)

    # --------------------------------------------------------
    # Return registered user
    # --------------------------------------------------------

    return user_to_response(
        new_user,
        patient_id
    )


# ============================================================
# LOGIN USER
# ============================================================

@app.post(
    "/login",
    response_model=UserResponse
)
def login_user(
    user: UserLogin,
    db: Session = Depends(get_db)
):

    # --------------------------------------------------------
    # Clean input
    # --------------------------------------------------------

    email = user.email.strip().lower()
    role = user.role.strip().lower()

    # --------------------------------------------------------
    # Find user by email
    # --------------------------------------------------------

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    # --------------------------------------------------------
    # User not found
    # --------------------------------------------------------

    if not existing_user:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # --------------------------------------------------------
    # Check password
    # --------------------------------------------------------

    if existing_user.password != user.password:

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # --------------------------------------------------------
    # Check role
    # --------------------------------------------------------

    if existing_user.role.strip().lower() != role:

        raise HTTPException(
            status_code=401,
            detail="Incorrect role selected"
        )

    # --------------------------------------------------------
    # Get Patient ID
    # --------------------------------------------------------

    patient_id = None

    if existing_user.role.strip().lower() == "patient":

        patient = (
            db.query(Patient)
            .filter(
                Patient.linked_user_id == existing_user.id
            )
            .first()
        )

        if patient:

            patient_id = patient.patient_id

    # --------------------------------------------------------
    # Return logged-in user
    # --------------------------------------------------------

    return user_to_response(
        existing_user,
        patient_id
    )


# ============================================================
# GET REGISTERED DOCTORS
# ============================================================

@app.get("/doctors")
def get_registered_doctors(pathway: Optional[str] = None, db: Session = Depends(get_db)):
    """Returns a list of all registered doctor accounts with Doctor ID, department, ward, and ward service info."""
    doctors = db.query(User).filter(User.role == "doctor").all()
    ayush_keywords = ["ayush", "ayurved", "siddha", "unani", "homeopath", "yoga", "naturopath", "vaidya", "panchakarma"]
    res = []
    for d in doctors:
        spec = (d.specialization or "General Physician").lower()
        hosp = (d.hospital or "").lower()
        is_ayush = any(k in spec or k in hosp for k in ayush_keywords)
        
        if pathway:
            p_lower = pathway.strip().lower()
            if p_lower in ("ayush", "ayurveda") and not is_ayush:
                continue
            elif p_lower in ("allopathy", "allopathic", "modern") and is_ayush:
                continue

        doc_id = f"DOC-{d.id:03d}"
        raw_name = d.full_name or "Doctor"
        d_name = raw_name if raw_name.strip().lower().startswith("dr.") else f"Dr. {raw_name.strip()}"
        specialty = d.specialization or ("Ayurvedic & Holistic Medicine" if is_ayush else "General Medicine")
        dept = "Cardiology" if "cardio" in spec else ("AYUSH & Integrative Medicine" if is_ayush else "General Medicine")

        if "cardio" in spec:
            ward = "Ward C — Cardiology Care Wing"
            ward_info = "Cardiac Center, Floor 2 • Advanced Cardiac Evaluation, ECG & Echo Diagnostic Services"
        elif is_ayush:
            ward = "Ward B — AYUSH Holistic Wing"
            ward_info = "Block 3, Ground Floor • Constitutional Prakriti Assessment, Nadi Pariksha & Panchakarma"
        else:
            ward = "Ward A — General Outpatient Wing"
            ward_info = "OPD Block 1, Floor 1 • Comprehensive Clinical Consultation, Triage & Preventive Care"

        res.append({
            "doctor_id": doc_id,
            "user_id": d.id,
            "full_name": d_name,
            "email": d.email,
            "specialization": specialty,
            "department": dept,
            "ward": ward,
            "ward_info": ward_info,
            "hospital": d.hospital or ("National Institute of Ayurveda" if is_ayush else "MedPath General Hospital"),
            "license_number": d.license_number or f"MPD-{1000 + d.id}",
            "pathway": "ayush" if is_ayush else "allopathy"
        })
    return res


# ============================================================
# CURRENT USER
# ============================================================

@app.get(
    "/me",
    response_model=UserResponse
)
def get_current_user(
    user_id: int,
    db: Session = Depends(get_db)
):

    # --------------------------------------------------------
    # Find user
    # --------------------------------------------------------

    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )

    if not user:

        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    # --------------------------------------------------------
    # Get Patient ID
    # --------------------------------------------------------

    patient_id = None

    if user.role.strip().lower() == "patient":

        patient = (
            db.query(Patient)
            .filter(
                Patient.linked_user_id == user.id
            )
            .first()
        )

        if patient:

            patient_id = patient.patient_id

    # --------------------------------------------------------
    # Return current user
    # --------------------------------------------------------

    return user_to_response(
        user,
        patient_id
    )


# ============================================================
# UPDATE USER PROFILE
# ============================================================

@app.put(
    "/users/{user_id}",
    response_model=UserResponse
)
def update_user_profile(
    user_id: int,
    payload: UserProfileUpdate,
    db: Session = Depends(get_db)
):
    user = (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.email is not None:
        user.email = payload.email
    if payload.mobile is not None:
        user.mobile = payload.mobile
    if payload.date_of_birth is not None:
        user.date_of_birth = payload.date_of_birth
    if payload.gender is not None:
        user.gender = payload.gender
    if payload.specialization is not None:
        user.specialization = payload.specialization
    if payload.license_number is not None:
        user.license_number = payload.license_number
    if payload.hospital is not None:
        user.hospital = payload.hospital
    if payload.employee_id is not None:
        user.employee_id = payload.employee_id
    if payload.organization is not None:
        user.organization = payload.organization
    if payload.region is not None:
        user.region = payload.region

    # If linked patient exists, keep patient record in sync
    patient_id = None
    patient = (
        db.query(Patient)
        .filter(Patient.linked_user_id == user.id)
        .first()
    )
    if patient:
        patient_id = patient.patient_id
        if payload.full_name is not None:
            patient.name = payload.full_name
        if payload.date_of_birth is not None:
            patient.date_of_birth = payload.date_of_birth
        if payload.gender is not None:
            patient.gender = payload.gender
        if payload.mobile is not None:
            patient.phone = payload.mobile

    db.commit()
    db.refresh(user)

    return user_to_response(
        user,
        patient_id
    )



# ============================================================
# DEBUG USERS
# ============================================================

@app.get("/debug/users")
def get_debug_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    result = []
    for u in users:
        patient_id = None
        if u.role.strip().lower() == "patient":
            patient = db.query(Patient).filter(Patient.linked_user_id == u.id).first()
            if patient:
                patient_id = patient.patient_id
        result.append(user_to_response(u, patient_id))
    return result


# ============================================================
# GET PATIENT BY PATIENT_ID
# ============================================================

@app.get("/patients/{patient_id}")
def get_patient_by_id(patient_id: str, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    user = db.query(User).filter(User.id == patient.linked_user_id).first()
    return {
        "patient_id": patient.patient_id,
        "name": patient.name,
        "date_of_birth": patient.date_of_birth,
        "gender": patient.gender,
        "phone": patient.phone,
        "user": user_to_response(user, patient.patient_id) if user else None
    }


# ============================================================
# GET PATIENT TIMELINE
# ============================================================

@app.get("/patients/{patient_id}/timeline")
def get_patient_timeline(patient_id: str, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return {
        "patient_id": patient_id,
        "timeline": []
    }


# ============================================================
# GET PATIENT MEDICAL DATA
# ============================================================

@app.get("/patients/{patient_id}/medical-data")
def get_patient_medical_data(patient_id: str, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return {
        "patient_id": patient_id,
        "symptoms": [],
        "labs": [],
        "medications": [],
        "documents": []
    }


# ============================================================
# CLINICAL EVIDENCE GRAPH ENDPOINTS
# ============================================================

from datetime import datetime
from typing import Dict, Any

@app.get("/patients/{patient_id}/evidence")
def get_patient_evidence(patient_id: str, db: Session = Depends(get_db)):
    nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
    return nodes


@app.get("/patients/{patient_id}/evidence/graph")
def get_patient_evidence_graph(patient_id: str, db: Session = Depends(get_db)):
    nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
    edges = db.query(EvidenceEdge).filter(EvidenceEdge.patient_id == patient_id).all()
    return {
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


@app.get("/patients/{patient_id}/evidence/{evidence_id}")
def get_evidence_details(patient_id: str, evidence_id: int, db: Session = Depends(get_db)):
    node = db.query(EvidenceNode).filter(
        EvidenceNode.patient_id == patient_id,
        EvidenceNode.id == evidence_id
    ).first()
    
    if not node:
        raise HTTPException(status_code=404, detail="Evidence node not found")
        
    outgoing = db.query(EvidenceEdge).filter(
        EvidenceEdge.patient_id == patient_id,
        EvidenceEdge.source_node_id == evidence_id
    ).all()
    
    incoming = db.query(EvidenceEdge).filter(
        EvidenceEdge.patient_id == patient_id,
        EvidenceEdge.target_node_id == evidence_id
    ).all()
    
    related_node_ids = set([e.target_node_id for e in outgoing] + [e.source_node_id for e in incoming])
    related_nodes = db.query(EvidenceNode).filter(
        EvidenceNode.patient_id == patient_id,
        EvidenceNode.id.in_(related_node_ids)
    ).all() if related_node_ids else []
    
    return {
        "node": {
            "id": node.id,
            "patient_id": node.patient_id,
            "evidence_type": node.evidence_type,
            "name": node.name,
            "value": node.value,
            "unit": node.unit,
            "date": node.date,
            "source_document_id": node.source_document_id,
            "source_document_name": node.source_document_name,
            "source_type": node.source_type,
            "confidence": node.confidence,
            "verification_status": node.verification_status,
            "evidence_state": node.evidence_state,
            "created_at": node.created_at
        },
        "outgoing_edges": [
            {
                "id": e.id,
                "patient_id": e.patient_id,
                "source_node_id": e.source_node_id,
                "target_node_id": e.target_node_id,
                "relationship_type": e.relationship_type,
                "confidence": e.confidence,
                "created_at": e.created_at
            } for e in outgoing
        ],
        "incoming_edges": [
            {
                "id": e.id,
                "patient_id": e.patient_id,
                "source_node_id": e.source_node_id,
                "target_node_id": e.target_node_id,
                "relationship_type": e.relationship_type,
                "confidence": e.confidence,
                "created_at": e.created_at
            } for e in incoming
        ],
        "related_nodes": [
            {
                "id": r.id,
                "name": r.name,
                "evidence_type": r.evidence_type,
                "value": r.value,
                "unit": r.unit
            } for r in related_nodes
        ]
    }


@app.post("/patients/{patient_id}/evidence/ingest")
def ingest_patient_evidence(
    patient_id: str,
    payload: Dict[str, Any],
    db: Session = Depends(get_db)
):
    nodes_data = payload.get("nodes", [])
    edges_data = payload.get("edges", [])
    
    node_id_map = {}
    created_nodes = []
    
    for n in nodes_data:
        etype = str(n.get("evidence_type", "CLINICAL_NOTE")).upper()
        name = str(n.get("name", "Unnamed Evidence")).strip()
        val = str(n.get("value")) if n.get("value") is not None else None
        unit = str(n.get("unit")) if n.get("unit") is not None else None
        date = str(n.get("date")) if n.get("date") is not None else None
        src_doc_id = str(n.get("source_document_id")) if n.get("source_document_id") else None
        src_doc_name = str(n.get("source_document_name")) if n.get("source_document_name") else None
        src_type = str(n.get("source_type", "N8N_AI_ANALYSIS"))
        conf = str(n.get("confidence", "High"))
        verif = str(n.get("verification_status", "Confirmed"))
        estate = str(n.get("evidence_state", "PRESENT")).upper().strip()
        if estate not in {"PRESENT", "TESTED_NEGATIVE", "NOT_YET_TESTED"}:
            estate = "PRESENT"

        temp_key = str(n.get("id") or name)
        
        existing = db.query(EvidenceNode).filter(
            EvidenceNode.patient_id == patient_id,
            EvidenceNode.evidence_type == etype,
            EvidenceNode.name == name,
            EvidenceNode.value == val
        ).first()
        
        if existing:
            updated = False
            if existing.evidence_state != estate:
                existing.evidence_state = estate
                updated = True
            if existing.confidence != conf:
                existing.confidence = conf
                updated = True
            if unit is not None and existing.unit != unit:
                existing.unit = unit
                updated = True
            if updated:
                db.commit()
                db.refresh(existing)
            node_id_map[temp_key] = existing.id
            created_nodes.append(existing)
        else:
            new_node = EvidenceNode(
                patient_id=patient_id,
                evidence_type=etype,
                name=name,
                value=val,
                unit=unit,
                date=date,
                source_document_id=src_doc_id,
                source_document_name=src_doc_name,
                source_type=src_type,
                confidence=conf,
                verification_status=verif,
                evidence_state=estate,
                created_at=datetime.now().isoformat()
            )
            db.add(new_node)
            db.commit()
            db.refresh(new_node)
            node_id_map[temp_key] = new_node.id
            created_nodes.append(new_node)
            
    created_edges = []
    valid_rel_types = {
        "SUPPORTS", "CONTRADICTS", "TEMPORAL", "ASSOCIATED_WITH",
        "DERIVED_FROM", "CORROBORATES", "INDICATES", "CAUSES",
        "TREATED_BY", "CONFIRMS"
    }

    for e in edges_data:
        src_ref = str(e.get("source_node_id"))
        tgt_ref = str(e.get("target_node_id"))
        rel_type = str(e.get("relationship_type", "ASSOCIATED_WITH")).upper().strip()
        if rel_type not in valid_rel_types:
            rel_type = "ASSOCIATED_WITH"

        conf = str(e.get("confidence", "High"))
        
        src_id = node_id_map.get(src_ref) or (int(src_ref) if src_ref.isdigit() else None)
        tgt_id = node_id_map.get(tgt_ref) or (int(tgt_ref) if tgt_ref.isdigit() else None)
        
        if src_id and tgt_id:
            existing_edge = db.query(EvidenceEdge).filter(
                EvidenceEdge.patient_id == patient_id,
                EvidenceEdge.source_node_id == src_id,
                EvidenceEdge.target_node_id == tgt_id
            ).first()
            
            if not existing_edge:
                new_edge = EvidenceEdge(
                    patient_id=patient_id,
                    source_node_id=src_id,
                    target_node_id=tgt_id,
                    relationship_type=rel_type,
                    confidence=conf,
                    created_at=datetime.now().isoformat()
                )
                db.add(new_edge)
                db.commit()
                db.refresh(new_edge)
                created_edges.append(new_edge)
            else:
                updated_edge = False
                if existing_edge.relationship_type != rel_type:
                    existing_edge.relationship_type = rel_type
                    updated_edge = True
                if existing_edge.confidence != conf:
                    existing_edge.confidence = conf
                    updated_edge = True
                if updated_edge:
                    db.commit()
                    db.refresh(existing_edge)
                created_edges.append(existing_edge)

                
    return {
        "message": f"Successfully processed {len(created_nodes)} evidence nodes and {len(created_edges)} edges",
        "patient_id": patient_id
    }


# ============================================================
# PATIENT-AWARE AI CHAT ASSISTANT
# ============================================================

import os
import json
import requests as http_requests

def assemble_patient_context(patient_id: str, db: Session) -> str:
    """
    Assembles a clean, structured text representation of the patient's clinical record:
    - Evidence nodes and edges from SQLite
    - Saved doctor & clinical notes
    - Timeline events and documents
    - Stored AI analysis (hypotheses, alerts, care gaps, next best test)
    """
    nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
    edges = db.query(EvidenceEdge).filter(EvidenceEdge.patient_id == patient_id).all()

    patient_record = _load_patient_from_json(patient_id)

    pname = patient_record.get("name", "Unknown Patient")
    dob = patient_record.get("date_of_birth", "Not documented")
    gender = patient_record.get("gender", "Not documented")

    diagnoses = [n for n in nodes if n.evidence_type == "DIAGNOSIS"]
    labs = [n for n in nodes if n.evidence_type == "LAB_RESULT"]
    symptoms = [n for n in nodes if n.evidence_type == "SYMPTOM"]
    meds = [n for n in nodes if n.evidence_type == "MEDICATION"]

    # Also check patient_record fields in case nodes haven't been synced
    if not symptoms and patient_record.get("symptoms"):
        symptoms_data = patient_record["symptoms"]
        if isinstance(symptoms_data, list):
            symptoms = [{"name": str(s), "evidence_state": "PRESENT"} for s in symptoms_data]

    if not labs and patient_record.get("labs"):
        labs_data = patient_record["labs"]
        if isinstance(labs_data, list):
            labs = [{"name": str(l), "evidence_state": "PRESENT"} for l in labs_data]

    lines = []
    lines.append(f"=== PATIENT CLINICAL RECORD: {pname} (Patient ID: {patient_id}) ===")
    lines.append(f"Demographics: DOB: {dob} | Gender: {gender}")
    lines.append("")

    lines.append("--- EVIDENCE-SUPPORTED DIAGNOSTIC HYPOTHESES (AI Patterns) ---")
    if diagnoses:
        for d in diagnoses:
            dname = d.name if hasattr(d, "name") else d.get("name", "Hypothesis")
            conf = (d.confidence if hasattr(d, "confidence") else d.get("confidence")) or "Medium"
            verif = (d.verification_status if hasattr(d, "verification_status") else d.get("verification_status")) or "Pending"
            lines.append(f"• Hypothesis: {dname} (Confidence: {conf}, Status: {verif})")
    elif patient_record.get("patterns"):
        for p in patient_record["patterns"]:
            p_name = p.get("name") if isinstance(p, dict) else str(p)
            lines.append(f"• Hypothesis: {p_name}")
    else:
        lines.append("• No diagnostic hypotheses recorded.")
    lines.append("")

    lines.append("--- DOCUMENTED CLINICAL EVIDENCE (Facts) ---")
    lines.append("[Laboratory & Diagnostic Findings]:")
    tested_labs = [l for l in labs if (l.evidence_state if hasattr(l, "evidence_state") else l.get("evidence_state")) != "NOT_YET_TESTED"]
    if tested_labs:
        for l in tested_labs:
            lname = l.name if hasattr(l, "name") else l.get("name", "Test")
            lval = l.value if hasattr(l, "value") else l.get("value")
            lunit = l.unit if hasattr(l, "unit") else l.get("unit")
            lstate = l.evidence_state if hasattr(l, "evidence_state") else l.get("evidence_state", "PRESENT")
            lsrc = (l.source_document_name if hasattr(l, "source_document_name") else l.get("source_document_name")) or "Clinical Record"
            val_str = f": {lval} {lunit or ''}".strip() if lval else ""
            lines.append(f"  - {lname}{val_str} (State: {lstate}, Source: {lsrc})")
    else:
        lines.append("  - None recorded.")

    lines.append("[Documented Symptoms]:")
    tested_symps = [s for s in symptoms if (s.evidence_state if hasattr(s, "evidence_state") else s.get("evidence_state")) != "NOT_YET_TESTED"]
    if tested_symps:
        for s in tested_symps:
            sname = s.name if hasattr(s, "name") else s.get("name", "Symptom")
            sval = s.value if hasattr(s, "value") else s.get("value")
            sstate = s.evidence_state if hasattr(s, "evidence_state") else s.get("evidence_state", "PRESENT")
            val_str = f" ({sval})" if sval else ""
            lines.append(f"  - {sname}{val_str} (State: {sstate})")
    else:
        lines.append("  - None recorded.")

    lines.append("[Documented Medications]:")
    if meds:
        for m in meds:
            mname = m.name if hasattr(m, "name") else m.get("name", "Medication")
            mstate = m.evidence_state if hasattr(m, "evidence_state") else m.get("evidence_state", "PRESENT")
            lines.append(f"  - {mname} (State: {mstate})")
    elif patient_record.get("medications"):
        for m in patient_record["medications"]:
            m_name = m.get("name") if isinstance(m, dict) else str(m)
            lines.append(f"  - {m_name}")
    else:
        lines.append("  - None recorded.")
    lines.append("")

    lines.append("--- MISSING TESTS & CARE GAPS (Not Yet Tested) ---")
    missing_nodes = [n for n in nodes if (n.evidence_state if hasattr(n, "evidence_state") else n.get("evidence_state")) == "NOT_YET_TESTED"]
    if missing_nodes:
        for m in missing_nodes:
            mname = m.name if hasattr(m, "name") else m.get("name")
            mtype = m.evidence_type if hasattr(m, "evidence_type") else m.get("evidence_type")
            lines.append(f"• Missing/Needed: {mname} (Type: {mtype})")
    elif patient_record.get("missing_data"):
        for md in patient_record["missing_data"]:
            lines.append(f"• Missing/Needed: {md}")
    else:
        lines.append("• No missing tests explicitly flagged.")

    if patient_record.get("care_gaps"):
        for cg in patient_record["care_gaps"]:
            lines.append(f"• Care Gap: {cg}")

    if patient_record.get("next_best_test"):
        lines.append(f"• Recommended Next Best Test: {patient_record['next_best_test']}")
    lines.append("")

    lines.append("--- EVIDENCE RELATIONSHIPS (Graph Provenance) ---")
    node_dict = {n.id: n for n in nodes}
    if edges:
        for e in edges[:20]:
            s_node = node_dict.get(e.source_node_id)
            t_node = node_dict.get(e.target_node_id)
            if s_node and t_node:
                lines.append(f"• [{s_node.name}] --{e.relationship_type}--> [{t_node.name}]")
    lines.append("")

    lines.append("--- DOCTOR & CLINICAL NOTES ---")
    doc_notes = patient_record.get("doctor_notes_history", [])
    if doc_notes:
        for dn in doc_notes:
            lines.append(f"• [{dn.get('created_at', '')}] {dn.get('author', 'Doctor')}: \"{dn.get('text', '')}\"")
    elif patient_record.get("doctor_notes"):
        lines.append(f"• Doctor Note: \"{patient_record.get('doctor_notes')}\"")
    else:
        lines.append("• No doctor notes recorded.")

    if patient_record.get("clinical_notes"):
        lines.append(f"• AI Clinical Note Summary: {patient_record.get('clinical_notes')}")
    lines.append("")

    lines.append("--- DOCUMENTS & TIMELINE ---")
    docs = patient_record.get("documents", [])
    if docs:
        for doc in docs:
            lines.append(f"• Document: {doc.get('name')} (Status: {doc.get('status', 'Uploaded')}, Type: {doc.get('type')}, Uploaded: {doc.get('uploadedAt')})")
    else:
        lines.append("• No documents uploaded.")

    for evt in patient_record.get("timeline", []):
        lines.append(f"• Event: {evt.get('date')} - {evt.get('description')}")

    return "\n".join(lines)


# ============================================================
# SYNONYM MAPS FOR FACTUAL LOOKUP
# ============================================================

# Maps user query keywords → canonical node names (lowercase) in evidence_nodes
LAB_SYNONYMS = {
    "hemoglobin":  ["hemoglobin", "haemoglobin"],
    "haemoglobin": ["hemoglobin", "haemoglobin"],
    "hgb":         ["hemoglobin"],
    "hb":          ["hemoglobin"],
    "platelet":    ["platelet count", "thrombocytopenia"],
    "platelets":   ["platelet count", "thrombocytopenia"],
    "plt":         ["platelet count"],
    "wbc":         ["wbc count", "white blood cell"],
    "white blood cell": ["wbc count"],
    "white blood count": ["wbc count"],
    "leukocyte":   ["wbc count"],
    "rbc":         ["rbc", "rbc indices"],
    "red blood cell": ["rbc"],
    "red cell":    ["rbc"],
    "mcv":         ["mcv", "mean corpuscular volume"],
    "mchc":        ["mchc"],
    "rdw":         ["rdw"],
    "blood pressure": ["blood pressure"],
    "bp":          ["blood pressure"],
    "spo2":        ["spo2"],
    "oxygen saturation": ["spo2"],
    "o2":          ["spo2"],
    "temperature": ["temperature", "fever", "temp"],
    "dengue":      ["dengue ns1 antigen", "and dengue ns1 antigen"],
    "ns1":         ["dengue ns1 antigen", "and dengue ns1 antigen"],
    "malaria":     ["malaria"],
}

SYMPTOM_SYNONYMS = {
    "fever":    ["fever", "ongoing high fever"],
    "headache": ["headache"],
    "fatigue":  ["fatigue"],
    "body ache": ["body aches", "generalized body aches"],
    "myalgia":  ["body aches", "generalized body aches"],
    "chest pain": ["chest pain"],
    "dyspnea":  ["shortness of breath"],
    "shortness of breath": ["shortness of breath"],
    "sob":      ["shortness of breath"],
}

# CBC-related node name fragments
CBC_KEYWORDS = {"hemoglobin", "platelet count", "wbc count", "rbc", "mcv", "mchc", "rdw",
                "thrombocytopenia", "reticulocyte", "iron", "haemoglobin"}

MEDICAL_KNOWLEDGE_TRIGGERS = [
    "what is ", "what are ", "explain ", "define ", "what does ", "what do ", "meaning of ",
    "how does ", "how do ", "what causes ", "why is ", "why does ",
    "what is anemia", "what is thrombocytopenia", "what is dengue", "what is leukopenia",
    "what does low ", "what does high ", "what is cbc",
]

INTERPRETATION_TRIGGERS = [
    "does this patient", "does the patient", "does she", "does he",
    "is this patient", "is the patient",
    "are the results", "are these results", "is this normal", "is this abnormal",
    "are the platelets", "is the hemoglobin", "is the wbc",
    "is this concerning", "are these concerning", "should i be worried",
    "evidence of ", "consistent with ", "indicate ", "suggests ",
    "why is the", "why is this", "what does this mean",
    "could this be", "might this be",
]


def _get_all_nodes(patient_id: str, db: Session):
    """Return all evidence_nodes for patient_id, grouped by type."""
    nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
    return nodes


def _factual_lab_lookup(nodes, query_lower: str):
    """
    Direct structured lookup from evidence_nodes.
    Returns list of matching (name, value, unit, source) tuples from LAB_RESULT nodes.
    """
    lab_nodes = [n for n in nodes if n.evidence_type == "LAB_RESULT" and n.evidence_state == "PRESENT"]

    # Find which synonyms match
    matched_canonical = set()
    for kw, canonicals in LAB_SYNONYMS.items():
        if kw in query_lower:
            matched_canonical.update(canonicals)

    if not matched_canonical:
        return []

    results = []
    for n in lab_nodes:
        n_name_lower = n.name.lower()
        for canon in matched_canonical:
            if canon in n_name_lower or n_name_lower in canon:
                val_str = n.value or ""
                unit_str = n.unit or ""
                src_str = n.source_document_name or "Clinical Record"
                results.append((n.name, val_str, unit_str, src_str))
                break
    return results


def _factual_symptom_lookup(nodes, query_lower: str):
    """Direct lookup of SYMPTOM nodes."""
    symp_nodes = [n for n in nodes if n.evidence_type == "SYMPTOM"]
    present = [n for n in symp_nodes if n.evidence_state == "PRESENT"]
    absent  = [n for n in symp_nodes if n.evidence_state == "TESTED_NEGATIVE"]

    matched = []
    for kw, canonicals in SYMPTOM_SYNONYMS.items():
        if kw in query_lower:
            for n in symp_nodes:
                n_lower = n.name.lower()
                if any(c in n_lower for c in canonicals):
                    val = f" ({n.value})" if n.value else ""
                    status = "Present" if n.evidence_state == "PRESENT" else ("Absent" if n.evidence_state == "TESTED_NEGATIVE" else n.evidence_state)
                    matched.append(f"{n.name}{val} — **{status}**")
    return matched


def _cbc_lookup(nodes):
    """Return all CBC-related lab results."""
    lab_nodes = [n for n in nodes if n.evidence_type == "LAB_RESULT" and n.evidence_state == "PRESENT"]
    cbc_results = []
    for n in lab_nodes:
        n_lower = n.name.lower()
        if any(kw in n_lower for kw in CBC_KEYWORDS):
            val_str = f"{n.value} {n.unit or ''}".strip()
            cbc_results.append((n.name, val_str, n.source_document_name or "Clinical Record"))
    return cbc_results


def _all_labs_lookup(nodes):
    """Return all present LAB_RESULT nodes."""
    return [n for n in nodes if n.evidence_type == "LAB_RESULT" and n.evidence_state == "PRESENT"]


def _all_symptoms_lookup(nodes):
    """Return all SYMPTOM nodes (present and negative)."""
    return [n for n in nodes if n.evidence_type == "SYMPTOM"]


def _medications_lookup(nodes):
    """Return all MEDICATION nodes."""
    return [n for n in nodes if n.evidence_type == "MEDICATION" and n.evidence_state not in ("NOT_YET_TESTED",)]


def _diagnoses_lookup(nodes):
    """Return all DIAGNOSIS nodes."""
    return [n for n in nodes if n.evidence_type == "DIAGNOSIS" and n.evidence_state == "PRESENT"]


def _missing_lookup(nodes):
    """Return all NOT_YET_TESTED nodes."""
    return [n for n in nodes if n.evidence_state == "NOT_YET_TESTED"]


def _classify_question(q: str) -> str:
    """
    Returns:
      'factual_lab'     - asking for a specific lab/vital value
      'factual_symptom' - asking about a specific symptom
      'factual_cbc'     - asking for CBC panel
      'factual_all_labs' - asking for all lab results
      'factual_symptoms_all' - listing all symptoms
      'factual_meds'    - asking about medications
      'factual_missing' - asking what's missing/not done
      'factual_diagnoses' - asking about diagnoses
      'factual_summary' - general summary
      'medical_knowledge' - general medical question
      'interpretation'  - patient-specific clinical reasoning
      'general'         - fallback
    """
    q_low = q.lower().strip()

    # Medical knowledge first
    for trigger in MEDICAL_KNOWLEDGE_TRIGGERS:
        if q_low.startswith(trigger) or f" {trigger}" in f" {q_low}":
            # Make sure it's NOT a patient-specific question
            if not any(pt in q_low for pt in ("this patient", "the patient", "she", "he", "her", "his", "they")):
                return "medical_knowledge"

    # Interpretation
    for trigger in INTERPRETATION_TRIGGERS:
        if trigger in q_low:
            return "interpretation"

    # CBC panel
    if any(k in q_low for k in ("cbc", "complete blood count", "blood count panel", "show cbc", "all cbc")):
        return "factual_cbc"

    # All labs
    if any(k in q_low for k in ("all lab", "all results", "lab results", "laboratory results", "all tests", "all findings")):
        return "factual_all_labs"

    # All symptoms
    if q_low.strip() in ("symptoms", "complaints", "symptom list") or q_low.startswith("what symptoms") or q_low.startswith("list symptoms") or q_low.startswith("what are the symptoms"):
        return "factual_symptoms_all"

    # Specific symptom lookup
    for kw in SYMPTOM_SYNONYMS:
        if kw in q_low:
            return "factual_symptom"

    # Specific lab/vital lookup
    for kw in LAB_SYNONYMS:
        if kw in q_low:
            return "factual_lab"

    # Missing info
    if any(k in q_low for k in ("missing", "not done", "not performed", "not yet", "care gap", "next test", "what's needed", "what is needed", "pending test")):
        return "factual_missing"

    # Medications
    if any(k in q_low for k in ("medication", "medications", "medicine", "medicines", "drug", "drugs", "prescription")):
        return "factual_meds"

    # Diagnoses / patterns
    if any(k in q_low for k in ("diagnosis", "diagnoses", "diagnose", "pattern", "hypothesis", "assessment", "impression")):
        return "factual_diagnoses"

    # Summary
    if any(k in q_low for k in ("summary", "overview", "summarize", "summarise", "tell me about", "brief", "profile")):
        return "factual_summary"

    # Documents
    if any(k in q_low for k in ("document", "uploaded", "file", "report")):
        return "factual_summary"

    return "general"


def route_patient_question(
    patient_id: str,
    question: str,
    nodes,
    patient_record: dict,
    patient_context: str,
    conversation_history: list,
) -> str:
    """
    Hybrid question router for the patient-aware AI chatbot.
    Dispatches to direct lookup, medical knowledge AI, or interpretation AI.
    """
    q_low = question.lower().strip()
    qtype = _classify_question(question)
    pname = patient_record.get("name", f"Patient {patient_id}")

    # ── FACTUAL LAB LOOKUP ───────────────────────────────────────────
    if qtype == "factual_lab":
        results = _factual_lab_lookup(nodes, q_low)
        if results:
            if len(results) == 1:
                name, val, unit, src = results[0]
                val_display = f"{val} {unit}".strip() if val else "documented but value not recorded"
                return f"**{name}:** {val_display}\n*(Source: {src})*"
            else:
                lines = [f"**Documented values for the requested test:**"]
                # Group by test name
                seen_names = {}
                for name, val, unit, src in results:
                    val_display = f"{val} {unit}".strip() if val else "value not recorded"
                    name_key = name.lower()
                    if name_key not in seen_names:
                        seen_names[name_key] = []
                    seen_names[name_key].append(f"{val_display} *(Source: {src})*")
                for test_name, entries in seen_names.items():
                    if len(entries) == 1:
                        lines.append(f"• **{test_name.title()}:** {entries[0]}")
                    else:
                        lines.append(f"• **{test_name.title()}:** multiple results:")
                        for e in entries:
                            lines.append(f"  — {e}")
                return "\n".join(lines)
        else:
            # Check if it's in the NOT_YET_TESTED list
            missing = _missing_lookup(nodes)
            for m in missing:
                if any(kw in m.name.lower() for kw in q_low.split()):
                    return f"That test is not yet documented for {pname}. It is listed as a pending/required test: **{m.name}**."
            return f"That result is not documented in {pname}'s record."

    # ── FACTUAL SYMPTOM LOOKUP ───────────────────────────────────────
    if qtype == "factual_symptom":
        matched = _factual_symptom_lookup(nodes, q_low)
        if matched:
            return "**Documented symptom status:**\n" + "\n".join(f"• {s}" for s in matched)
        return f"That symptom is not documented in {pname}'s record."

    # ── CBC PANEL ────────────────────────────────────────────────────
    if qtype == "factual_cbc":
        results = _cbc_lookup(nodes)
        if results:
            lines = [f"**CBC Results for {pname}:**\n"]
            # Deduplicate by test name (show all if multiple)
            seen = {}
            for name, val, src in results:
                seen.setdefault(name.lower(), []).append((name, val, src))
            for entries in seen.values():
                if len(entries) == 1:
                    name, val, src = entries[0]
                    lines.append(f"• **{name}:** {val} *(Source: {src})*")
                else:
                    name = entries[0][0]
                    lines.append(f"• **{name}:** multiple results:")
                    for _, val, src in entries:
                        lines.append(f"  — {val} *(Source: {src})*")
            # List what's NOT documented
            missing = _missing_lookup(nodes)
            cbc_missing = [m.name for m in missing if any(k in m.name.lower() for k in CBC_KEYWORDS)]
            if cbc_missing:
                lines.append(f"\n**Not yet documented:** {', '.join(cbc_missing)}")
            return "\n".join(lines)
        else:
            return f"No CBC results are documented in {pname}'s record."

    # ── ALL LABS ─────────────────────────────────────────────────────
    if qtype == "factual_all_labs":
        lab_nodes = _all_labs_lookup(nodes)
        if lab_nodes:
            lines = [f"**All Documented Lab & Vital Results for {pname}:**\n"]
            for n in lab_nodes:
                val_str = f"{n.value} {n.unit or ''}".strip()
                src_str = n.source_document_name or "Clinical Record"
                lines.append(f"• **{n.name}:** {val_str} *(Source: {src_str})*")
            missing = _missing_lookup(nodes)
            if missing:
                lines.append("\n**Not Yet Tested / Missing:**")
                for m in missing:
                    if m.evidence_type == "LAB_RESULT":
                        lines.append(f"• {m.name}")
            return "\n".join(lines)
        return f"No laboratory results are documented in {pname}'s record."

    # ── ALL SYMPTOMS ─────────────────────────────────────────────────
    if qtype == "factual_symptoms_all":
        symp_nodes = _all_symptoms_lookup(nodes)
        present = [n for n in symp_nodes if n.evidence_state == "PRESENT"]
        absent  = [n for n in symp_nodes if n.evidence_state == "TESTED_NEGATIVE"]
        unknown = [n for n in symp_nodes if n.evidence_state == "NOT_YET_TESTED"]

        if not symp_nodes:
            return f"No symptoms are documented in {pname}'s record."

        lines = [f"**Documented Symptoms for {pname}:**\n"]
        if present:
            lines.append("**Present:**")
            for n in present:
                val_str = f" ({n.value})" if n.value else ""
                lines.append(f"• {n.name}{val_str}")
        if absent:
            lines.append("\n**Absent (Tested Negative):**")
            for n in absent:
                lines.append(f"• {n.name}")
        if unknown:
            lines.append("\n**Not Yet Assessed:**")
            for n in unknown:
                lines.append(f"• {n.name}")
        return "\n".join(lines)

    # ── MEDICATIONS ──────────────────────────────────────────────────
    if qtype == "factual_meds":
        med_nodes = _medications_lookup(nodes)
        # Also check patient_record
        json_meds = patient_record.get("medications", [])
        if med_nodes:
            lines = [f"**Documented Medications for {pname}:**"]
            for n in med_nodes:
                val_str = f": {n.value}" if n.value else ""
                lines.append(f"• {n.name}{val_str} (State: {n.evidence_state})")
            return "\n".join(lines)
        elif json_meds:
            names = ", ".join(m.get("name", str(m)) for m in json_meds)
            return f"**Medications on record:** {names}"
        # Check if explicitly flagged as not documented
        med_missing = [n for n in nodes if n.evidence_type == "MEDICATION" and n.evidence_state == "NOT_YET_TESTED"]
        if med_missing:
            return f"Medications have not been documented for {pname}. This is flagged as a care gap."
        return f"No medication information is documented in {pname}'s record."

    # ── MISSING / CARE GAPS ──────────────────────────────────────────
    if qtype == "factual_missing":
        missing = _missing_lookup(nodes)
        if not missing:
            return f"No pending tests or care gaps are explicitly flagged in {pname}'s record."

        lines = [f"**Pending Tests & Missing Information for {pname}:**\n"]
        by_type = {}
        for m in missing:
            by_type.setdefault(m.evidence_type, []).append(m.name)

        for etype in ["LAB_RESULT", "SYMPTOM", "MEDICATION", "CLINICAL_NOTE"]:
            if etype in by_type:
                label = {"LAB_RESULT": "Labs Not Yet Done", "SYMPTOM": "Symptoms Not Assessed",
                         "MEDICATION": "Medication Info Missing", "CLINICAL_NOTE": "Clinical Documentation Gaps"}.get(etype, etype)
                lines.append(f"**{label}:**")
                for name in by_type[etype]:
                    lines.append(f"• {name}")
                lines.append("")

        # Next best test from patient_record documents
        for doc in patient_record.get("documents", []):
            nbt = doc.get("next_best_test")
            if nbt and isinstance(nbt, dict):
                lines.append(f"**Recommended Next Best Test:** {nbt.get('name', '')}")
                lines.append(f"*{nbt.get('reason', '')}*")
                break

        return "\n".join(lines)

    # ── DIAGNOSES / PATTERNS ─────────────────────────────────────────
    if qtype == "factual_diagnoses":
        diag_nodes = _diagnoses_lookup(nodes)
        if diag_nodes:
            lines = [f"**Evidence-Supported Diagnostic Hypotheses for {pname}:**\n"]
            for n in diag_nodes:
                conf = n.confidence or "Medium"
                verif = n.verification_status or "Pending"
                src = n.source_document_name or "AI Pattern Analysis"
                lines.append(f"• **{n.name}** (Confidence: {conf}, Status: {verif}) — *{src}*")
            lines.append("\n*These are evidence-supported hypotheses, not confirmed diagnoses. Clinical correlation is required.*")
            return "\n".join(lines)
        return f"No diagnostic hypotheses are currently documented for {pname}."

    # ── SUMMARY ──────────────────────────────────────────────────────
    if qtype == "factual_summary":
        lab_nodes = _all_labs_lookup(nodes)
        symp_nodes = [n for n in nodes if n.evidence_type == "SYMPTOM" and n.evidence_state == "PRESENT"]
        diag_nodes = _diagnoses_lookup(nodes)
        missing_nodes = _missing_lookup(nodes)
        docs = patient_record.get("documents", [])
        doc_notes_hist = patient_record.get("doctor_notes_history", [])

        dob = patient_record.get("date_of_birth", "Not documented")
        gender = patient_record.get("gender", "Not documented")

        lines = [f"## 📋 Clinical Summary — {pname} ({patient_id})"]
        lines.append(f"**Demographics:** DOB: {dob} | Gender: {gender}\n")

        if docs:
            lines.append(f"**Uploaded Documents ({len(docs)}):**")
            for d in docs:
                status = d.get("analysis_status", d.get("status", "Uploaded"))
                lines.append(f"• {d.get('name')} *(Analysis: {status})*")
            lines.append("")

        if diag_nodes:
            lines.append("**Evidence-Supported Hypotheses:**")
            for n in diag_nodes:
                lines.append(f"• {n.name} *(Confidence: {n.confidence or 'Medium'}, Status: {n.verification_status or 'Pending'})*")
            lines.append("")

        if lab_nodes:
            lines.append("**Documented Lab & Vital Results:**")
            for n in lab_nodes:
                val_str = f"{n.value} {n.unit or ''}".strip()
                lines.append(f"• {n.name}: {val_str} *(Source: {n.source_document_name or 'Clinical Record'})*")
            lines.append("")

        if symp_nodes:
            lines.append("**Documented Symptoms:**")
            for n in symp_nodes:
                val_str = f" ({n.value})" if n.value else ""
                lines.append(f"• {n.name}{val_str}")
            lines.append("")

        if missing_nodes:
            lines.append(f"**Pending / Missing ({len(missing_nodes)} items):**")
            for m in missing_nodes[:6]:
                lines.append(f"• {m.name} [{m.evidence_type}]")
            lines.append("")

        if doc_notes_hist:
            latest = doc_notes_hist[0]
            lines.append(f"**Latest Doctor Note** ({latest.get('created_at', '')[:10]}, {latest.get('author', 'Doctor')}):")
            lines.append(f"> {latest.get('text', '')}")

        lines.append("\n*Hypotheses are evidence-supported patterns requiring clinical correlation. Not confirmed diagnoses.*")
        return "\n".join(lines)

    # ── MEDICAL KNOWLEDGE / INTERPRETATION → use patient_context + hint ──
    if qtype in ("medical_knowledge", "interpretation", "general"):
        return None  # Signal to use AI/context path


def call_openai_chat(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.2,
    max_tokens: int = 700
) -> Optional[str]:
    """
    Invokes OpenAI Chat Completion API with the provided messages.
    Reads OPENAI_API_KEY from environment. Logs technical errors on backend.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key or not api_key.strip():
        logging.warning("[OPENAI] OPENAI_API_KEY not configured in environment.")
        return None

    model_name = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key.strip())
        resp = client.chat.completions.create(
            model=model_name,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        content = resp.choices[0].message.content or ""
        return content.strip() if content.strip() else None
    except Exception as e:
        logging.error(f"[OPENAI] Chat completion error: {e}")
        # Secondary HTTP requests fallback in case SDK throws networking glitch
        try:
            import requests as http_requests
            r = http_requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key.strip()}", "Content-Type": "application/json"},
                json={"model": model_name, "messages": messages, "temperature": temperature, "max_tokens": max_tokens},
                timeout=20
            )
            if r.status_code == 200:
                body = r.json()
                choice_text = body.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                if choice_text:
                    return choice_text
            else:
                logging.error(f"[OPENAI] HTTP fallback status {r.status_code}: {r.text}")
        except Exception as e2:
            logging.error(f"[OPENAI] HTTP fallback error: {e2}")
    return None


def assemble_structured_context(patient_id: str, nodes, patient_record: dict) -> str:
    """
    Build a clean, compact, structured context block for AI prompts.
    Grounds the AI strictly in the selected patient's documented clinical data.
    """
    pname = patient_record.get("name", f"Patient {patient_id}")
    dob = patient_record.get("date_of_birth") or patient_record.get("dob", "Unknown")
    gender = patient_record.get("gender", "Unknown")
    age = patient_record.get("age") or "Adult"

    sections = []
    sections.append(f"=== PATIENT: {pname} (ID: {patient_id}) | Age: {age} | DOB: {dob} | Gender: {gender} ===\n")

    # Reason for Consultation / Chief Complaint
    chief = patient_record.get("chief_complaint") or (patient_record.get("hpi_data") or {}).get("chief_complaint")
    if chief:
        sections.append(f"PRIMARY REASON FOR CONSULTATION / CHIEF COMPLAINT:\n  • {chief}\n")

    # Patient Inputs (Direct patient-provided information, forms, voice intakes)
    patient_inputs = patient_record.get("patient_inputs", [])
    voice_intakes = patient_record.get("voice_intakes", [])
    if patient_inputs or voice_intakes:
        sections.append("PATIENT-REPORTED INPUTS & VOICE DICTATION:")
        for inp in patient_inputs:
            if isinstance(inp, dict):
                i_type = inp.get("type", "Patient Input")
                i_date = inp.get("date", "Recent")
                i_text = inp.get("text") or inp.get("description") or inp.get("symptom") or ""
                sections.append(f"  • [{i_date}] {i_type}: {i_text}")
            elif isinstance(inp, str):
                sections.append(f"  • {inp}")
        for vi in voice_intakes:
            if isinstance(vi, dict):
                v_date = vi.get("date", "Recent")
                v_txt = vi.get("transcript") or vi.get("text") or ""
                sections.append(f"  • [{v_date}] Voice Intake: {v_txt}")
            elif isinstance(vi, str):
                sections.append(f"  • Voice Intake: {vi}")
        sections.append("")

    # Present Symptoms
    symp_nodes = [n for n in nodes if n.evidence_type == "SYMPTOM"]
    symp_present = [n for n in symp_nodes if n.evidence_state == "PRESENT"]
    symp_absent = [n for n in symp_nodes if n.evidence_state == "TESTED_NEGATIVE"]
    rec_symptoms = patient_record.get("symptoms", [])

    if symp_present or rec_symptoms:
        sections.append("DOCUMENTED PRESENT SYMPTOMS:")
        for n in symp_present:
            val_str = f" ({n.value})" if n.value else ""
            sections.append(f"  • {n.name}{val_str}")
        for s in rec_symptoms:
            if isinstance(s, dict):
                s_name = s.get("name", "")
                if s_name and not any(n.name.lower() == s_name.lower() for n in symp_present):
                    s_sev = s.get("severity", "")
                    s_dur = s.get("duration", "")
                    det = f" [Severity: {s_sev}, Duration: {s_dur}]" if (s_sev or s_dur) else ""
                    sections.append(f"  • {s_name}{det}")
            elif isinstance(s, str) and s.strip() and not any(n.name.lower() == s.lower() for n in symp_present):
                sections.append(f"  • {s.strip()}")
        sections.append("")

    if symp_absent:
        sections.append("ABSENT SYMPTOMS (explicitly tested negative):")
        for n in symp_absent:
            sections.append(f"  • {n.name}: Absent")
        sections.append("")

    # Recorded Vitals
    vitals = patient_record.get("vitals", {})
    if vitals and isinstance(vitals, dict):
        bp = vitals.get("bp", "-")
        pulse = vitals.get("pulse", "-")
        temp = vitals.get("temp", "-")
        spo2 = vitals.get("spo2", "-")
        sections.append(f"RECORDED BASELINE VITALS:\n  • BP: {bp} mmHg | Pulse: {pulse} bpm | Temp: {temp} °F | SpO2: {spo2} %\n")

    # Laboratory & Diagnostic Results
    lab_nodes = [n for n in nodes if n.evidence_type == "LAB_RESULT" and n.evidence_state == "PRESENT"]
    rec_labs = patient_record.get("labs", [])
    if lab_nodes or rec_labs:
        sections.append("LABORATORY & DIAGNOSTIC RESULTS:")
        for n in lab_nodes:
            val_str = f"{n.value} {n.unit or ''}".strip()
            sections.append(f"  • {n.name}: {val_str} [Source: {n.source_document_name or 'Clinical Record'}]")
        for l in rec_labs:
            if isinstance(l, dict):
                l_name = l.get("name") or l.get("test") or ""
                if l_name and not any(n.name.lower() == l_name.lower() for n in lab_nodes):
                    l_val = l.get("value", "")
                    l_unit = l.get("unit", "")
                    sections.append(f"  • {l_name}: {l_val} {l_unit}".strip())
        sections.append("")

    # Medications (Current active vs Previous)
    med_nodes = [n for n in nodes if n.evidence_type == "MEDICATION"]
    rec_meds = patient_record.get("medications", [])
    current_meds = []
    previous_meds = []
    for m in rec_meds:
        if isinstance(m, dict):
            status = str(m.get("status", "Active")).lower()
            m_str = f"{m.get('name', 'Medication')} (Dosage: {m.get('dosage', '-')}, Freq: {m.get('frequency', '-')})"
            if status in ("ended", "previous", "stopped", "past", "discontinued"):
                previous_meds.append(m_str)
            else:
                current_meds.append(m_str)
        elif isinstance(m, str) and m.strip():
            current_meds.append(m.strip())

    if med_nodes or current_meds or previous_meds:
        sections.append("MEDICATION HISTORY:")
        if current_meds:
            sections.append("  Active / Current Medications:")
            for cm in current_meds:
                sections.append(f"    • {cm}")
        if previous_meds:
            sections.append("  Previous / Discontinued Medications:")
            for pm in previous_meds:
                sections.append(f"    • {pm}")
        for n in med_nodes:
            if not any(n.name.lower() in str(m).lower() for m in current_meds + previous_meds):
                val_str = f": {n.value}" if n.value else ""
                sections.append(f"    • {n.name}{val_str} [{n.evidence_state}]")
        sections.append("")

    # Clinical Timeline & Longitudinal Encounters
    timeline = patient_record.get("timeline", [])
    if timeline:
        sections.append("LONGITUDINAL CLINICAL TIMELINE:")
        for ev in timeline[:8]:
            if isinstance(ev, dict):
                t_date = ev.get("date", "")
                t_type = ev.get("type") or ev.get("event", "Event")
                t_desc = ev.get("description") or ev.get("details", "")
                sections.append(f"  • [{t_date}] {t_type}: {t_desc}")
        sections.append("")

    # Evidence-supported hypotheses (Clinical patterns)
    diag_nodes = [n for n in nodes if n.evidence_type == "DIAGNOSIS" and n.evidence_state == "PRESENT"]
    if diag_nodes:
        sections.append("EVIDENCE-SUPPORTED PATTERNS & HYPOTHESES (for doctor reference):")
        for n in diag_nodes:
            sections.append(f"  • {n.name} (Confidence: {n.confidence or 'Medium'}, Status: {n.verification_status or 'Pending'}) [Source: {n.source_document_name or 'AI Pattern Analysis'}]")
        sections.append("")

    # Doctor notes & history
    doc_notes = patient_record.get("doctor_notes_history", [])
    if doc_notes:
        sections.append("DOCTOR NOTES & PREVIOUS CONSULTATIONS:")
        for dn in doc_notes[:3]:
            sections.append(f"  • [{dn.get('created_at','')[:10]}] {dn.get('author','Doctor')}: {dn.get('text','')}")
        sections.append("")

    # Care gaps & pending tests
    miss_nodes = [n for n in nodes if n.evidence_state == "NOT_YET_TESTED"]
    if miss_nodes:
        sections.append("CARE GAPS & PENDING TESTS:")
        for n in miss_nodes[:5]:
            sections.append(f"  • {n.name} [{n.evidence_type}]")
        sections.append("")

    return "\n".join(sections)


def build_chat_system_prompt(role: str, patient_name: str, patient_id: str, structured_ctx: str) -> str:
    """
    Builds role-aware system instructions for OpenAI.
    Patient mode: simple, patient-friendly, clear, short answers, safe guidance.
    Doctor mode: detailed clinical terminology, history, timeline, follow-up, evidence.
    """
    is_doctor = str(role or "").strip().lower() in ("doctor", "clinician", "chw", "physician", "healthcare worker")
    if is_doctor:
        return f"""You are MedPath AI, an expert clinical assistant helping doctors, physicians, and healthcare workers analyze patient records.

CLINICAL ROLE & OBJECTIVES:
- You are assisting a doctor reviewing patient {patient_name} (ID: {patient_id}).
- Provide clinically detailed, professional, and evidence-grounded answers.
- Use standard clinical terminology, timeline interpretation, laboratory evaluations, medication history, and diagnostic patterns.
- Address questions such as:
  • "Summarize this patient's history."
  • "What are the major clinical concerns?"
  • "What medications is the patient currently taking?"
  • "What changed compared with the previous visit?"
  • "What follow-up information may be important?"
- Ground all facts strictly in the patient's documented record below.
- Highlight clinical patterns, potential care gaps, missing investigations, and medication changes.
- SAFETY & RESPONSIBILITY:
  • The AI supports—but does NOT replace—the doctor's clinical judgment.
  • Do NOT invent or fabricate diagnoses, lab results, medications, or historical facts.
  • If information is not in the record, clearly state: "That information is not documented in {patient_name}'s record."

PATIENT CLINICAL RECORD:
{structured_ctx}"""
    else:
        return f"""You are MedPath AI, a friendly, reassuring, and helpful health assistant for patients.

PATIENT-FRIENDLY ROLE & OBJECTIVES:
- You are speaking directly with the patient, {patient_name}.
- Explain information in:
  • Simple, plain everyday language (no complex medical jargon).
  • Short, clear answers that are easy to understand.
  • Patient-friendly terminology.
  • Example: Instead of "The patient's HbA1c demonstrates persistent glycemic dysregulation...", explain: "Your HbA1c shows that your blood sugar has been higher than the recommended level over the past few months."
  • Example: Explain hemoglobin as the oxygen-carrying protein in red blood cells that can cause tiredness if low.
- Help the patient understand their own symptoms, why tests were done, what their current medicines are for, and what to ask their doctor.
- Explain information from their own recorded inputs, voice dictation, and medical records.
- Provide safe guidance on when to consult their doctor.
- SAFETY & RESPONSIBILITY:
  • Never invent diagnoses or symptoms.
  • Never tell a patient to stop, start, or change medication dosages. Always advise them to consult their prescribing doctor.
  • If asked about emergency symptoms (e.g. severe chest pain, sudden breathlessness, fainting), urge them to seek immediate emergency medical care.
  • If information is not present in their record, say: "That is not documented in your MedPath record."

YOUR MEDPATH HEALTH RECORD:
{structured_ctx}"""


@app.post("/patients/{patient_id}/chat", response_model=PatientChatResponse)
def patient_chat_endpoint(
    patient_id: str,
    payload: PatientChatRequest,
    db: Session = Depends(get_db)
):
    """
    Role-aware OpenAI AI Chatbot for Patients and Doctors.
    1. Collects relevant structured patient context (never database dumps, never other patients).
    2. Constructs role-specific system prompt (Patient: plain/simple/reassuring; Doctor: clinical/detailed).
    3. Invokes OpenAI Chat Completions API with context and question.
    4. Displays real AI response. Gracefully handles errors without exposing API keys or crashing.
    """
    target_patient_id = (payload.patient_id or patient_id or "").strip()
    if not target_patient_id:
        raise HTTPException(status_code=400, detail="Patient ID is required.")

    question = (payload.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required.")

    user_role = (payload.role or "Patient").strip()

    # 1. Load structured patient data
    nodes = _get_all_nodes(target_patient_id, db)
    patient_record = _load_patient_from_json(target_patient_id)

    pname = patient_record.get("name", f"Patient {target_patient_id}")
    logging.info(f"[CHAT] Patient: {target_patient_id} ({pname}) | Role: {user_role} | Q: '{question}'")

    # 2. Assemble structured patient context (only for this patient)
    structured_ctx = assemble_structured_context(target_patient_id, nodes, patient_record)

    # 3. Build role-aware system prompt
    system_prompt = build_chat_system_prompt(user_role, pname, target_patient_id, structured_ctx)

    # 4. Construct messages payload
    messages = [{"role": "system", "content": system_prompt}]
    if payload.conversation_history:
        for msg in (payload.conversation_history or [])[-8:]:
            role_str = "assistant" if msg.get("role") in ("assistant", "ai") else "user"
            content = msg.get("content") or ""
            if content:
                messages.append({"role": role_str, "content": content})
    messages.append({"role": "user", "content": question})

    # 5. Call OpenAI API
    ai_answer = call_openai_chat(messages, max_tokens=750)

    if ai_answer:
        logging.info(f"[CHAT] OpenAI ({user_role}) response generated ({len(ai_answer)} chars)")
        return PatientChatResponse(answer=ai_answer, role=user_role)

    # 6. Safe grounded fallback if OpenAI is temporarily unavailable or unconfigured
    logging.warning("[CHAT] OpenAI unavailable or failed; generating grounded fallback response.")
    q_low = question.lower()

    # Emergency check
    emergency_kws = ["chest pain", "heart attack", "can't breathe", "breathless", "stroke", "unconscious", "bleeding"]
    if any(k in q_low for k in emergency_kws):
        return PatientChatResponse(
            answer="🚨 **Urgent Notice:** If you or someone in your care is experiencing severe or life-threatening symptoms, please contact emergency services or visit the nearest emergency room immediately.",
            role=user_role
        )

    # Grounded patient record response
    q_tokens = [t for t in q_low.replace("?","").replace(".","").split()
                if len(t) > 3 and t not in ("what", "when", "where", "which", "about", "this", "that", "patient", "tell", "show", "does", "have", "with", "from")]

    ctx_lines = structured_ctx.split("\n")
    matched = [l.strip() for l in ctx_lines if l.strip() and any(tok in l.lower() for tok in q_tokens)]
    if matched:
        if str(user_role).lower() == "patient":
            answer = f"Here is what is currently recorded in your MedPath profile:\n" + "\n".join(f"• {l.lstrip('•  ')}" for l in matched[:6]) + "\n\nPlease discuss these details with your doctor during your consultation."
        else:
            answer = f"**Documented findings from {pname}'s record:**\n" + "\n".join(f"• {l.lstrip('•  ')}" for l in matched[:8])
    else:
        answer = f"That information is not documented in {pname}'s record."

    return PatientChatResponse(answer=answer, role=user_role)


@app.post("/patients/{patient_id}/ai-summary", response_model=PatientAISummaryResponse)
def patient_ai_summary_endpoint(
    patient_id: str,
    payload: Optional[PatientAISummaryRequest] = None,
    db: Session = Depends(get_db)
):
    """
    OpenAI-driven Patient Journey Summary and Clinical Insights.
    Generates role-specific longitudinal journey synthesis and clinical pattern analysis.
    """
    target_id = patient_id.strip()
    user_role = (payload.role if payload else "Patient") or "Patient"
    is_doctor = str(user_role).strip().lower() in ("doctor", "clinician", "chw", "physician", "healthcare worker")

    # Load patient records
    nodes = _get_all_nodes(target_id, db)
    patient_record = _load_patient_from_json(target_id)

    pname = patient_record.get("name", f"Patient {target_id}")
    structured_ctx = assemble_structured_context(target_id, nodes, patient_record)

    prompt = f"""You are MedPath AI, analyzing the medical record of {pname} (ID: {target_id}).
Target Audience: {"Doctor / Clinician (use professional clinical terminology and actionable clinical insights)" if is_doctor else "Patient (use simple, clear, reassuring language without jargon)"}.

Based ONLY on the documented patient record below, generate TWO distinct structured sections:

SECTION 1: PATIENT JOURNEY
Generate a concise summary of the patient's journey using this exact structure:
### Patient Journey
- **Main concern:** [concise main concern or reason for consultation]
- **Important symptoms:** [key documented symptoms and duration]
- **Major investigations:** [key lab tests and findings]
- **Previous treatment:** [past medications or interventions, if documented]
- **Current medications:** [active medications, if documented]
- **Important changes:** [changes over visits/time, if documented]
- **Current concerns:** [active issues or patient-reported concerns]
- **Follow-up considerations:** [recommended follow-ups or tests]

SECTION 2: CLINICAL INSIGHTS
Generate insights identifying patterns such as:
- Repeated symptoms or symptom trajectory
- Important clinical changes over time
- Medication changes or adherence considerations
- Relevant test trends and vital signs
- Missing information or care gaps
- Follow-up needs

CRITICAL RULES:
- Do NOT invent or hallucinate information. Every generated insight must be based on information actually present in the patient record below.
- If information for a field is not documented, write "Insufficient information available."
- Keep both sections concise and directly relevant.

PATIENT RECORD:
{structured_ctx}
"""

    messages = [
        {"role": "system", "content": "You are MedPath clinical intelligence engine. You never hallucinate data."},
        {"role": "user", "content": prompt}
    ]

    ai_output = call_openai_chat(messages, max_tokens=1000)

    if ai_output and "SECTION 2: CLINICAL INSIGHTS" in ai_output:
        parts = ai_output.split("SECTION 2: CLINICAL INSIGHTS")
        journey_sum = parts[0].replace("SECTION 1: PATIENT JOURNEY", "").strip()
        insights_sum = parts[1].strip()
    elif ai_output:
        journey_sum = ai_output.strip()
        insights_sum = "Clinical insights synthesized from longitudinal records."
    else:
        # Grounded fallback without fake data
        chief = patient_record.get("chief_complaint") or "General health assessment"
        symptoms = [s.get("name", str(s)) if isinstance(s, dict) else str(s) for s in patient_record.get("symptoms", [])]
        raw_meds = patient_record.get("medications", [])
        meds = []
        for m in raw_meds:
            if isinstance(m, dict) and m.get("status") not in ("Ended", "Previous"):
                meds.append(m.get("name", str(m)))
            elif isinstance(m, str):
                meds.append(m)
        labs = [f"{l.get('name', 'Test')}: {l.get('value', '-')}" for l in patient_record.get("labs", []) if isinstance(l, dict)]

        journey_sum = f"""### Patient Journey
- **Main concern:** {chief}
- **Important symptoms:** {', '.join(symptoms) if symptoms else 'Insufficient information available.'}
- **Major investigations:** {', '.join(labs[:3]) if labs else 'Insufficient information available.'}
- **Previous treatment:** Insufficient information available.
- **Current medications:** {', '.join(meds[:3]) if meds else 'Insufficient information available.'}
- **Important changes:** Insufficient information available.
- **Current concerns:** {chief}
- **Follow-up considerations:** Consult with attending physician regarding active symptoms."""

        if is_doctor:
            insights_sum = f"Longitudinal evaluation for {pname}: documented complaints of {', '.join(symptoms[:2]) if symptoms else chief}. Current active pharmacotherapy: {', '.join(meds[:2]) if meds else 'none documented'}. Follow-up laboratory evaluation and clinical correlation recommended."
        else:
            insights_sum = f"You have reported {', '.join(symptoms[:2]) if symptoms else chief}. Your profile lists {', '.join(meds[:2]) if meds else 'no active medications'}. Please review your care plan with your doctor."

    return PatientAISummaryResponse(
        patient_journey_summary=journey_sum,
        clinical_insights_summary=insights_sum,
        journey_summary=journey_sum,
        clinical_insights=insights_sum,
        role=user_role
    )


# ============================================================
# SIH26047 — PATIENT CASE-TAKING ENDPOINTS
# ============================================================

def case_to_response(c: ClinicalCase) -> dict:
    """Serializes ClinicalCase SQLAlchemy model to a clean dictionary response."""
    return {
        "id": c.id,
        "case_id": c.case_id,
        "patient_id": c.patient_id,
        "status": c.status,
        "language": c.language,
        "consent_given": c.consent_given,
        "consent_timestamp": c.consent_timestamp,
        "chief_complaint": c.chief_complaint,
        "hpi_data": c.hpi_data,
        "past_history": c.past_history,
        "medications": c.medications,
        "allergies": c.allergies,
        "lifestyle": c.lifestyle,
        "ayush_data": c.ayush_data,
        "red_flags": c.red_flags,
        "ai_summary": c.ai_summary,
        "doctor_notes": c.doctor_notes,
        "doctor_confirmed": c.doctor_confirmed,
        "doctor_confirmed_by": c.doctor_confirmed_by,
        "doctor_confirmed_at": c.doctor_confirmed_at,
        "doctor_id": getattr(c, "doctor_id", None),
        "doctor_name": getattr(c, "doctor_name", None),
        "ward": getattr(c, "ward", None),
        "ward_info": getattr(c, "ward_info", None),
        "token_number": getattr(c, "token_number", None),
        "consultation_slot": getattr(c, "consultation_slot", None),
        "created_at": c.created_at,
        "updated_at": c.updated_at
    }


@app.post("/patients/{patient_id}/case/start")
def start_patient_case(
    patient_id: str,
    req: CaseCreateRequest = None,
    db: Session = Depends(get_db)
):
    """
    Starts a new pre-consultation health case or resumes an active in-progress case.
    Ensures patient consent, doctor selection, and consultation details are recorded.
    """
    # 1. Look for existing in-progress case
    existing = db.query(ClinicalCase).filter(
        ClinicalCase.patient_id == patient_id,
        ClinicalCase.status == "IN_PROGRESS"
    ).order_by(ClinicalCase.id.desc()).first()

    now_iso = datetime.now().isoformat()
    lang = req.language if req and req.language else "en"
    consent = req.consent_given if req else True

    if existing:
        if req:
            if req.doctor_id: existing.doctor_id = req.doctor_id
            if req.doctor_name: existing.doctor_name = req.doctor_name
            if req.ward: existing.ward = req.ward
            if req.ward_info: existing.ward_info = req.ward_info
            if req.chief_complaint: existing.chief_complaint = req.chief_complaint
            if req.token_number: existing.token_number = req.token_number
            if req.consultation_slot: existing.consultation_slot = req.consultation_slot
            existing.updated_at = now_iso
            db.commit()
            db.refresh(existing)
        return case_to_response(existing)

    # 2. Generate new unique case ID
    case_id = f"CASE-{patient_id}-{int(datetime.now().timestamp())}"

    new_case = ClinicalCase(
        case_id=case_id,
        patient_id=patient_id,
        status="IN_PROGRESS",
        language=lang,
        consent_given=consent,
        consent_timestamp=now_iso,
        chief_complaint=req.chief_complaint if req else None,
        doctor_id=req.doctor_id if req else None,
        doctor_name=req.doctor_name if req else None,
        ward=req.ward if req else None,
        ward_info=req.ward_info if req else None,
        token_number=req.token_number if req else None,
        consultation_slot=req.consultation_slot if req else None,
        created_at=now_iso,
        updated_at=now_iso
    )
    db.add(new_case)
    db.commit()
    db.refresh(new_case)

    return case_to_response(new_case)


@app.post("/patients/{patient_id}/case/{case_id}/answer")
def submit_case_answer(
    patient_id: str,
    case_id: str,
    req: CaseAnswerSubmitRequest,
    db: Session = Depends(get_db)
):
    """
    Records an answer (voice, text, or guided touch), extracts clinical dimensions,
    runs rule-based red flag evaluation, and computes the adaptive next question.
    """
    case = db.query(ClinicalCase).filter(
        ClinicalCase.case_id == case_id,
        ClinicalCase.patient_id == patient_id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    now_iso = datetime.now().isoformat()

    # 1. Save answer record
    answer = CaseAnswer(
        case_id=case_id,
        patient_id=patient_id,
        question_id=req.question_id,
        question_text=req.question_text,
        answer_text=req.answer_text,
        input_method=req.input_method or "TEXT",
        category=req.category or "GENERAL",
        timestamp=now_iso
    )
    db.add(answer)
    db.commit()

    # 2. Extract and update HPI dimensions
    current_hpi = json.loads(case.hpi_data) if case.hpi_data else {}
    updated_hpi = extract_clinical_dimensions(req.answer_text, req.question_id, current_hpi)
    case.hpi_data = json.dumps(updated_hpi)

    if req.question_id == "CHIEF_COMPLAINT" or not case.chief_complaint:
        case.chief_complaint = updated_hpi.get("chief_complaint", req.answer_text)

    # 3. Categorize specific fields
    if req.category == "PAST_HISTORY":
        case.past_history = req.answer_text
    elif req.category == "MEDICATIONS":
        case.medications = req.answer_text
    elif req.category == "ALLERGIES":
        case.allergies = req.answer_text
    elif req.category == "AYUSH":
        all_ayush_answers = db.query(CaseAnswer).filter(
            CaseAnswer.case_id == case_id,
            CaseAnswer.category == "AYUSH"
        ).all()
        ayush_data = parse_ayush_profile([{"answer_text": a.answer_text} for a in all_ayush_answers])
        case.ayush_data = json.dumps(ayush_data)

    # 4. Evaluate Red Flags
    triggered_rf = evaluate_red_flags(req.answer_text)
    existing_rf = json.loads(case.red_flags) if case.red_flags else []
    existing_rf_ids = {rf["id"] for rf in existing_rf}

    for trf in triggered_rf:
        if trf["id"] not in existing_rf_ids:
            existing_rf.append(trf)
            existing_rf_ids.add(trf["id"])

    case.red_flags = json.dumps(existing_rf) if existing_rf else None
    case.updated_at = now_iso
    db.commit()

    # 5. Compute Adaptive Next Question
    all_answers = db.query(CaseAnswer).filter(CaseAnswer.case_id == case_id).all()
    ans_list = [{"question_id": a.question_id, "answer_text": a.answer_text} for a in all_answers]
    next_q = determine_next_question(ans_list, updated_hpi, case.chief_complaint)

    return {
        "status": "SAVED",
        "case_id": case_id,
        "extracted_dimensions": updated_hpi,
        "red_flags": existing_rf,
        "has_red_flags": bool(existing_rf),
        "next_question": next_q,
        "is_complete": next_q is None
    }


@app.get("/patients/{patient_id}/case/latest")
def get_latest_patient_case(patient_id: str, db: Session = Depends(get_db)):
    """Retrieves the latest case for a patient along with its recorded answers."""
    case = db.query(ClinicalCase).filter(
        ClinicalCase.patient_id == patient_id
    ).order_by(ClinicalCase.id.desc()).first()

    if not case:
        return {"case": None, "answers": [], "next_question": QUESTION_CATALOG["CHIEF_COMPLAINT"]}

    answers = db.query(CaseAnswer).filter(CaseAnswer.case_id == case.case_id).order_by(CaseAnswer.id.asc()).all()
    ans_list = [
        {
            "id": a.id,
            "case_id": a.case_id,
            "question_id": a.question_id,
            "question_text": a.question_text,
            "answer_text": a.answer_text,
            "input_method": a.input_method,
            "category": a.category,
            "timestamp": a.timestamp
        }
        for a in answers
    ]

    current_hpi = json.loads(case.hpi_data) if case.hpi_data else {}
    next_q = determine_next_question(ans_list, current_hpi, case.chief_complaint) if case.status == "IN_PROGRESS" else None

    return {
        "case": case_to_response(case),
        "answers": ans_list,
        "next_question": next_q
    }


@app.post("/patients/{patient_id}/case/{case_id}/submit")
def submit_case_for_review(
    patient_id: str,
    case_id: str,
    db: Session = Depends(get_db)
):
    """
    Submits the case: locks patient answers, compiles AYUSH profile,
    and generates the physician-ready AI intake summary with source traceability.
    """
    case = db.query(ClinicalCase).filter(
        ClinicalCase.case_id == case_id,
        ClinicalCase.patient_id == patient_id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    now_iso = datetime.now().isoformat()
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    p_demo = {
        "name": patient.name if patient else "Patient",
        "patient_id": patient_id,
        "date_of_birth": patient.date_of_birth if patient else None,
        "gender": patient.gender if patient else None
    }

    answers = db.query(CaseAnswer).filter(CaseAnswer.case_id == case_id).all()
    ans_list = [{"question_id": a.question_id, "answer_text": a.answer_text, "category": a.category} for a in answers]

    current_hpi = json.loads(case.hpi_data) if case.hpi_data else {}
    red_flags = json.loads(case.red_flags) if case.red_flags else []
    ayush_profile = parse_ayush_profile(ans_list)

    summary = generate_physician_summary(
        patient_demographics=p_demo,
        case_answers=ans_list,
        current_hpi=current_hpi,
        red_flags=red_flags,
        ayush_profile=ayush_profile
    )

    case.status = "SUBMITTED"
    case.ayush_data = json.dumps(ayush_profile)
    case.ai_summary = summary
    if not getattr(case, "token_number", None):
        case.token_number = f"TK-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
    if not getattr(case, "consultation_slot", None):
        case.consultation_slot = "10:00 AM – 10:30 AM"
    case.updated_at = now_iso
    db.commit()
    db.refresh(case)

    return case_to_response(case)


@app.post("/patients/{patient_id}/case/{case_id}/confirm")
def doctor_confirm_case(
    patient_id: str,
    case_id: str,
    req: DoctorConfirmRequest,
    db: Session = Depends(get_db)
):
    """
    Doctor reviews, edits, and signs off on the case intake.
    Saves doctor notes, updated summary, and confirmation timestamp.
    """
    case = db.query(ClinicalCase).filter(
        ClinicalCase.case_id == case_id,
        ClinicalCase.patient_id == patient_id
    ).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    now_iso = datetime.now().isoformat()
    case.status = "CONFIRMED"
    case.doctor_confirmed = True
    case.doctor_confirmed_by = req.doctor_name
    case.doctor_confirmed_at = now_iso
    if req.doctor_notes:
        case.doctor_notes = req.doctor_notes
    if req.confirmed_summary:
        case.ai_summary = req.confirmed_summary
    case.updated_at = now_iso

    db.commit()
    db.refresh(case)

    return case_to_response(case)


@app.get("/cases/queue")
def get_doctor_case_queue(db: Session = Depends(get_db)):
    """
    Returns high-level summary of all patient cases for the Doctor Clinical Cockpit.
    Returns high-level summary of all patient cases for the Doctor Clinical Review.
    Computes 5-Tier Acuity Triage Score (P1 to P5) and sorts by priority urgency.
    """
    cases = db.query(ClinicalCase).order_by(ClinicalCase.id.desc()).all()
    queue = []

    for c in cases:
        p = db.query(Patient).filter(Patient.patient_id == c.patient_id).first()
        rf_list = json.loads(c.red_flags) if c.red_flags else []
        hpi_dict = json.loads(c.hpi_data) if c.hpi_data else {}
        
        triage = calculate_triage_acuity(
            chief_complaint=c.chief_complaint or "",
            hpi_data=hpi_dict,
            red_flags=rf_list
        )

        queue.append({
            "case_id": c.case_id,
            "patient_id": c.patient_id,
            "patient_name": p.name if p else "Patient",
            "gender": p.gender if p else None,
            "date_of_birth": p.date_of_birth if p else None,
            "chief_complaint": c.chief_complaint or "General Clinical Intake",
            "status": c.status,
            "has_red_flags": bool(rf_list),
            "red_flag_count": len(rf_list),
            "triage_acuity": triage.get("acuity_code", "P4"),
            "triage_label": triage.get("acuity_label", "P4 — Routine"),
            "triage_color": triage.get("color", "#16A34A"),
            "doctor_confirmed": c.doctor_confirmed,
            "created_at": c.created_at,
            "updated_at": c.updated_at
        })

    # Sort P1 -> P2 -> P3 -> P4 -> P5, then by confirmed status
    acuity_rank = {"P1": 1, "P2": 2, "P3": 3, "P4": 4, "P5": 5}
    queue.sort(key=lambda x: (
        acuity_rank.get(x["triage_acuity"], 4),
        not x["has_red_flags"],
        x["status"] == "CONFIRMED"
    ))
    return queue


@app.get("/patients/{patient_id}/triage")
def get_patient_triage(patient_id: str, db: Session = Depends(get_db)):
    """Calculates 5-Tier Acuity Triage Score (P1 to P5) for a patient."""
    case = db.query(ClinicalCase).filter(ClinicalCase.patient_id == patient_id).order_by(ClinicalCase.id.desc()).first()
    if not case:
        return calculate_triage_acuity("Routine Evaluation", {}, [])
    hpi_dict = json.loads(case.hpi_data) if case.hpi_data else {}
    rf_list = json.loads(case.red_flags) if case.red_flags else []
    return calculate_triage_acuity(case.chief_complaint or "", hpi_dict, rf_list)


@app.get("/patients/{patient_id}/care-gaps")
def get_patient_care_gaps(patient_id: str, db: Session = Depends(get_db)):
    """Detects clinical care gaps (overdue HbA1c, unmanaged BP, AYUSH follow-ups)."""
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    case = db.query(ClinicalCase).filter(ClinicalCase.patient_id == patient_id).order_by(ClinicalCase.id.desc()).first()
    
    p_json = {}
    try:
        data_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
        if os.path.exists(data_file):
            with open(data_file, "r", encoding="utf-8") as f:
                p_json = json.load(f).get(patient_id, {})
    except Exception:
        pass

    case_history = case.past_history if case and case.past_history else ""
    case_meds = [case.medications] if case and case.medications else []
    case_syms = [case.chief_complaint] if case and case.chief_complaint else []

    p_dict = {
        "name": patient.name if patient else "Patient",
        "medical_history": p_json.get("medical_history", ""),
        "symptoms": p_json.get("symptoms", []),
        "medications": p_json.get("medications", []),
        "medical_history": p_json.get("medical_history") or case_history,
        "symptoms": p_json.get("symptoms") or case_syms,
        "medications": p_json.get("medications") or case_meds,
        "labs": p_json.get("labs", [])
    }
    case_dict = case_to_response(case) if case else None
    return detect_clinical_care_gaps(p_dict, case_dict)


@app.post("/referrals")
def create_hospital_referral(req: ReferralCreateRequest, db: Session = Depends(get_db)):
    """Creates a formal tertiary hospital referral record."""
    now_iso = datetime.now().isoformat()
    ref_id = f"REF-{req.patient_id}-{int(datetime.now().timestamp())}"
    ref = HospitalReferral(
        referral_id=ref_id,
        patient_id=req.patient_id,
        case_id=req.case_id,
        priority=req.priority or "P2 - High Priority",
        receiving_facility=req.receiving_facility,
        reason=req.reason,
        clinical_notes=req.clinical_notes,
        referred_by=req.referred_by or "Attending Physician",
        status="INITIATED",
        created_at=now_iso,
        updated_at=now_iso
    )
    db.add(ref)
    db.commit()
    db.refresh(ref)
    return {
        "id": ref.id,
        "referral_id": ref.referral_id,
        "patient_id": ref.patient_id,
        "case_id": ref.case_id,
        "priority": ref.priority,
        "receiving_facility": ref.receiving_facility,
        "reason": ref.reason,
        "clinical_notes": ref.clinical_notes,
        "referred_by": ref.referred_by,
        "status": ref.status,
        "created_at": ref.created_at,
        "updated_at": ref.updated_at
    }


@app.get("/referrals")
def list_hospital_referrals(patient_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists tertiary care referrals."""
    query = db.query(HospitalReferral)
    if patient_id:
        query = query.filter(HospitalReferral.patient_id == patient_id)
    referrals = query.order_by(HospitalReferral.id.desc()).all()
    return [
        {
            "id": r.id,
            "referral_id": r.referral_id,
            "patient_id": r.patient_id,
            "case_id": r.case_id,
            "priority": r.priority,
            "receiving_facility": r.receiving_facility,
            "reason": r.reason,
            "clinical_notes": r.clinical_notes,
            "referred_by": r.referred_by,
            "status": r.status,
            "created_at": r.created_at,
            "updated_at": r.updated_at
        }
        for r in referrals
    ]


@app.get("/patients/{patient_id}/fhir")
def get_patient_fhir_bundle(patient_id: str, db: Session = Depends(get_db)):
    """Exports an HL7 FHIR R4 standard JSON Bundle for ABDM health information exchange."""
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    p_dict = {
        "patient_id": patient.patient_id,
        "name": patient.name,
        "date_of_birth": patient.date_of_birth,
        "gender": patient.gender,
        "phone": patient.phone
    }

    latest_case = db.query(ClinicalCase).filter(
        ClinicalCase.patient_id == patient_id
    ).order_by(ClinicalCase.id.desc()).first()

    case_dict = case_to_response(latest_case) if latest_case else None

    nodes = db.query(EvidenceNode).filter(EvidenceNode.patient_id == patient_id).all()
    node_dicts = [
        {"id": n.id, "name": n.name, "evidence_type": n.evidence_type, "value": n.value, "date": n.date}
        for n in nodes
    ]

    bundle = export_fhir_r4_bundle(
        patient=p_dict,
        case_record=case_dict,
        evidence_nodes=node_dicts
    )

    return bundle


@app.get("/patients/{patient_id}/abha")
def get_patient_abha(patient_id: str, db: Session = Depends(get_db)):
    """Returns ABDM ABHA ID and address for a patient."""
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    name = patient.name if patient else "Patient"
    return generate_mock_abha(patient_id, name)


# ============================================================
# CLINICAL NOTES ENDPOINTS (DUAL PERSISTENCE)
# ============================================================

@app.post("/patients/{patient_id}/notes", response_model=ClinicalNoteResponse)
def create_clinical_note(patient_id: str, req: ClinicalNoteCreate, db: Session = Depends(get_db)):
    """
    Saves a persistent clinical consultation note with author attribution and audit timestamp.
    Dual-syncs to medpath.db and data/patients.json.
    """
    now_iso = datetime.now().isoformat()
    note = ClinicalNote(
        patient_id=patient_id,
        author_id=req.author_id,
        author_name=req.author_name or "Clinical Staff",
        author_role=req.author_role or "Doctor",
        note_text=req.note_text,
        category=req.category or "General",
        created_at=now_iso,
        updated_at=now_iso
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    # Dual sync to data/patients.json
    try:
        p_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                p_data = json.load(f)
            if patient_id in p_data:
                hist = p_data[patient_id].setdefault("doctor_notes_history", [])
                hist.insert(0, {
                    "id": str(note.id),
                    "text": note.note_text,
                    "author": note.author_name,
                    "role": note.author_role,
                    "category": note.category,
                    "created_at": note.created_at
                })
                p_data[patient_id]["doctor_notes"] = note.note_text
                p_data[patient_id]["doctor_notes_updated_by"] = note.author_name
                p_data[patient_id]["doctor_notes_updated_at"] = now_iso
                with open(p_path, "w", encoding="utf-8") as f:
                    json.dump(p_data, f, indent=2)
    except Exception:
        pass

    return note


@app.get("/patients/{patient_id}/notes", response_model=List[ClinicalNoteResponse])
def get_clinical_notes(patient_id: str, db: Session = Depends(get_db)):
    """Returns all clinical notes recorded for a patient, newest first."""
    notes = db.query(ClinicalNote).filter(
        ClinicalNote.patient_id == patient_id
    ).order_by(ClinicalNote.id.desc()).all()
    
    # Fallback to patients.json if SQLite has no notes yet
    if not notes:
        try:
            p_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
            if os.path.exists(p_path):
                with open(p_path, "r", encoding="utf-8") as f:
                    p_data = json.load(f)
                hist = p_data.get(patient_id, {}).get("doctor_notes_history", [])
                now_iso = datetime.now().isoformat()
                for idx, h in enumerate(hist):
                    n_obj = ClinicalNote(
                        id=1000 + idx,
                        patient_id=patient_id,
                        author_name=h.get("author", "Clinical Staff"),
                        author_role=h.get("role", "Doctor"),
                        note_text=h.get("text", ""),
                        category=h.get("category", "General"),
                        created_at=h.get("created_at", now_iso),
                        updated_at=h.get("created_at", now_iso)
                    )
                    notes.append(n_obj)
        except Exception:
            pass

    return notes


# ============================================================
# CARE PLAN ENDPOINTS (CareBridge Coordination)
# ============================================================

@app.post("/patients/{patient_id}/care-plans", response_model=CarePlanResponse)
def create_care_plan(patient_id: str, req: CarePlanCreate, db: Session = Depends(get_db)):
    """Creates a first-class longitudinal care plan with prescribed regimen and follow-up milestones."""
    now_iso = datetime.now().isoformat()
    plan_id = f"PLAN-{patient_id}-{int(datetime.now().timestamp())}"
    def to_str(val):
        if val is None:
            return None
        if isinstance(val, (dict, list)):
            return json.dumps(val)
        return str(val)

    plan = CarePlan(
        plan_id=plan_id,
        patient_id=patient_id,
        doctor_name=req.doctor_name or "Attending Physician",
        title=req.title or "Longitudinal Care Plan",
        diagnosis_summary=req.diagnosis_summary,
        medications_prescribed=to_str(req.medications_prescribed),
        investigations_ordered=to_str(req.investigations_ordered),
        lifestyle_recommendations=to_str(req.lifestyle_recommendations),
        patient_tasks=to_str(req.patient_tasks),
        follow_up_date=req.follow_up_date,
        status=req.status or "ACTIVE",
        created_at=now_iso,
        updated_at=now_iso
    )

    db.add(plan)
    db.commit()
    db.refresh(plan)

    # Reflect into patient's timeline in patients.json
    try:
        p_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                p_data = json.load(f)
            if patient_id in p_data:
                tl = p_data[patient_id].setdefault("timeline", [])
                tl.append({
                    "id": f"EVT-PLAN-{int(datetime.now().timestamp())}",
                    "type": "Care Plan",
                    "date": now_iso[:10],
                    "description": f"Care Plan established: {plan.title}. Follow-up scheduled for {plan.follow_up_date or 'Next Consultation'}.",
                    "findings": plan.diagnosis_summary or "Active treatment protocol initiated.",
                    "source": "doctor",
                    "provenance": "[Clinician Entered]"
                })
                with open(p_path, "w", encoding="utf-8") as f:
                    json.dump(p_data, f, indent=2)
    except Exception:
        pass

    return plan


@app.get("/patients/{patient_id}/care-plans", response_model=List[CarePlanResponse])
def list_care_plans(patient_id: str, db: Session = Depends(get_db)):
    """Lists all care plans for a patient, active first."""
    plans = db.query(CarePlan).filter(
        CarePlan.patient_id == patient_id
    ).order_by(CarePlan.id.desc()).all()
    return plans


# ============================================================
# CONSENT RECORD ENDPOINTS (Granular Privacy Ledger)
# ============================================================

DEFAULT_CONSENT_CATEGORIES = [
    "Health Record Storage",
    "AI Clinical Processing",
    "Document Intelligence Parsing",
    "Healthcare Professional Sharing",
    "AYUSH Assessment Data",
    "Voice Transcription & Speech Processing"
]

@app.post("/patients/{patient_id}/consent")
def update_patient_consent(patient_id: str, req: ConsentRecordCreate, db: Session = Depends(get_db)):
    """Updates or logs an explicit consent decision for a data category."""
    now_iso = datetime.now().isoformat()

    batch_map = {
        "Health Record Storage": req.storage_consent,
        "AI Clinical Processing": req.ai_processing_consent,
        "Document Intelligence Parsing": req.document_parsing_consent,
        "Healthcare Professional Sharing": req.doctor_sharing_consent,
        "AYUSH Assessment Data": req.ayush_data_consent,
        "Voice Transcription & Speech Processing": req.voice_processing_consent
    }

    last_record = None
    has_batch = any(v is not None for v in batch_map.values())

    if has_batch:
        for cat_name, val in batch_map.items():
            if val is not None:
                st_val = "GRANTED" if val else "REVOKED"
                rec = db.query(ConsentRecord).filter(
                    ConsentRecord.patient_id == patient_id,
                    ConsentRecord.consent_category == cat_name
                ).first()
                if rec:
                    rec.status = st_val
                    rec.timestamp = now_iso
                    rec.updated_at = now_iso
                else:
                    rec = ConsentRecord(
                        patient_id=patient_id,
                        consent_category=cat_name,
                        status=st_val,
                        version=req.version or "v1.0",
                        timestamp=now_iso,
                        updated_at=now_iso
                    )
                    db.add(rec)
                last_record = rec
        db.commit()
        return {"status": "success", "message": "Consent preferences updated", "patient_id": patient_id}

    cat_to_update = req.consent_category or "Health Record Storage"
    record = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id,
        ConsentRecord.consent_category == cat_to_update
    ).first()

    if record:
        record.status = req.status or "GRANTED"
        record.version = req.version or "v1.0"
        record.timestamp = now_iso
        record.updated_at = now_iso
    else:
        record = ConsentRecord(
            patient_id=patient_id,
            consent_category=cat_to_update,
            status=req.status or "GRANTED",
            version=req.version or "v1.0",
            timestamp=now_iso,
            updated_at=now_iso
        )
        db.add(record)

    db.commit()
    db.refresh(record)
    return record


@app.get("/patients/{patient_id}/consent", response_model=List[ConsentRecordResponse])
def get_patient_consent(patient_id: str, db: Session = Depends(get_db)):
    """Returns current consent status across all categories for a patient."""
    records = db.query(ConsentRecord).filter(
        ConsentRecord.patient_id == patient_id
    ).all()
    
    # Initialize defaults if not yet populated
    if not records:
        now_iso = datetime.now().isoformat()
        for cat in DEFAULT_CONSENT_CATEGORIES:
            new_r = ConsentRecord(
                patient_id=patient_id,
                consent_category=cat,
                status="GRANTED",
                version="v1.0",
                timestamp=now_iso,
                updated_at=now_iso
            )
            db.add(new_r)
        db.commit()
        records = db.query(ConsentRecord).filter(ConsentRecord.patient_id == patient_id).all()

    return records


# ============================================================
# AYUSH ASSESSMENT ENDPOINTS (Full Pariksha & Dosha Capture)
# ============================================================

@app.post("/patients/{patient_id}/ayush-assessment", response_model=AYUSHAssessmentResponse)
def save_ayush_assessment(patient_id: str, req: AYUSHAssessmentCreate, db: Session = Depends(get_db)):
    """Saves a structured Ayurvedic assessment including Prakriti, Vikriti, Agni, Koshtha, and Pariksha."""
    now_iso = datetime.now().isoformat()

    def to_str(val):
        if val is None:
            return None
        if isinstance(val, (dict, list)):
            return json.dumps(val)
        return str(val)

    assessment = AYUSHAssessment(
        patient_id=patient_id,
        assessed_by=req.assessed_by or "AYUSH Clinician",
        prakriti_vata=to_str(req.prakriti_vata),
        prakriti_pitta=to_str(req.prakriti_pitta),
        prakriti_kapha=to_str(req.prakriti_kapha),
        prakriti_notes=req.prakriti_notes,
        vikriti_state=req.vikriti_state,
        agni_state=req.agni_state,
        koshtha_state=req.koshtha_state,
        ahara_vihara_data=to_str(req.ahara_vihara_data),
        nidana_factors=to_str(req.nidana_factors),
        samprapti_narrative=req.samprapti_narrative,
        dashavidha_data=to_str(req.dashavidha_data),
        trividha_data=to_str(req.trividha_data),
        ashtavidha_data=to_str(req.ashtavidha_data),
        assessed_at=now_iso,
        updated_at=now_iso
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)

    # Reflect into patient's timeline in patients.json
    try:
        p_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                p_data = json.load(f)
            if patient_id in p_data:
                tl = p_data[patient_id].setdefault("timeline", [])
                agni_desc = f"Agni: {assessment.agni_state or 'Assessed'} | Koshtha: {assessment.koshtha_state or 'Assessed'}"
                tl.append({
                    "id": f"EVT-AYUSH-{int(datetime.now().timestamp())}",
                    "type": "AYUSH Assessment",
                    "date": now_iso[:10],
                    "description": f"Ayurvedic Consultation by {assessment.assessed_by}. {agni_desc}.",
                    "findings": f"Prakriti: V-{assessment.prakriti_vata or '0'} P-{assessment.prakriti_pitta or '0'} K-{assessment.prakriti_kapha or '0'} | Vikriti: {assessment.vikriti_state or 'N/A'}",
                    "source": "ayush_doctor",
                    "provenance": "[Clinician Entered]"
                })
                with open(p_path, "w", encoding="utf-8") as f:
                    json.dump(p_data, f, indent=2)
    except Exception:
        pass

    return assessment


@app.get("/patients/{patient_id}/ayush-assessment", response_model=Optional[AYUSHAssessmentResponse])
def get_latest_ayush_assessment(patient_id: str, db: Session = Depends(get_db)):
    """Returns the latest comprehensive Ayurvedic assessment for a patient."""
    assessment = db.query(AYUSHAssessment).filter(
        AYUSHAssessment.patient_id == patient_id
    ).order_by(AYUSHAssessment.id.desc()).first()
    return assessment


# ============================================================
# PATIENT PREFERENCES ENDPOINTS (Accessibility & Language)
# ============================================================

@app.post("/patients/{patient_id}/preferences", response_model=PatientPreferenceResponse)
def update_patient_preferences(patient_id: str, req: PatientPreferenceUpdate, db: Session = Depends(get_db)):
    """Updates accessibility settings (large text, high contrast, audio guided) and language."""
    now_iso = datetime.now().isoformat()
    pref = db.query(PatientPreference).filter(
        PatientPreference.patient_id == patient_id
    ).first()

    if pref:
        pref.large_text = bool(req.large_text)
        pref.high_contrast = bool(req.high_contrast)
        pref.audio_guided = bool(req.audio_guided)
        pref.language = req.language or "en"
        pref.updated_at = now_iso
    else:
        pref = PatientPreference(
            patient_id=patient_id,
            large_text=bool(req.large_text),
            high_contrast=bool(req.high_contrast),
            audio_guided=bool(req.audio_guided),
            language=req.language or "en",
            updated_at=now_iso
        )
        db.add(pref)

    db.commit()
    db.refresh(pref)
    return pref


@app.get("/patients/{patient_id}/preferences", response_model=PatientPreferenceResponse)
def get_patient_preferences(patient_id: str, db: Session = Depends(get_db)):
    """Gets patient accessibility and language preferences."""
    pref = db.query(PatientPreference).filter(
        PatientPreference.patient_id == patient_id
    ).first()

    if not pref:
        now_iso = datetime.now().isoformat()
        pref = PatientPreference(
            id=1,
            patient_id=patient_id,
            large_text=False,
            high_contrast=False,
            audio_guided=False,
            language="en",
            updated_at=now_iso
        )

    return pref


# ============================================================
# LONGITUDINAL PATTERN DETECTOR (REAL EVIDENCE GROUNDED)
# ============================================================

@app.get("/patients/{patient_id}/longitudinal-patterns")
def get_patient_longitudinal_patterns(patient_id: str, db: Session = Depends(get_db)):
    """
    Analyzes longitudinal timeline events, symptoms, medications, and labs.
    Reports patterns ONLY if supported by real longitudinal data.
    Otherwise returns 'Not enough longitudinal data to identify a reliable pattern'.
    """
    p_json = {}
    try:
        p_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "patients.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                p_json = json.load(f).get(patient_id, {})
    except Exception:
        pass

    timeline = p_json.get("timeline", [])
    symptoms = p_json.get("symptoms", [])
    medications = p_json.get("medications", [])
    labs = p_json.get("labs", [])

    patterns = []
    
    # 1. Symptom Recurrence Analysis
    symptom_events = [e for e in timeline if any(k in str(e.get("type", "")).lower() for k in ["symptom", "complaint", "intake"])]
    if len(symptom_events) >= 2:
        patterns.append({
            "pattern_name": "Recurring Symptom Episodes",
            "type": "CHRONIC_RECURRENCE",
            "description": f"Patient has documented {len(symptom_events)} recorded symptom episodes across the longitudinal timeline.",
            "evidence_count": len(symptom_events),
            "confidence": "High",
            "provenance": "[Document Derived & Patient Reported]"
        })

    # 2. Medication Consistency Analysis
    if len(medications) >= 2:
        patterns.append({
            "pattern_name": "Multi-Agent Regimen Management",
            "type": "PHARMACOTHERAPY",
            "description": f"Active adherence protocol across {len(medications)} concurrent pharmaceutical or AYUSH agents.",
            "evidence_count": len(medications),
            "confidence": "Moderate",
            "provenance": "[Patient Reported]"
        })

    # 3. Lab Biomarker Progression
    lab_events = [e for e in timeline if any(k in str(e.get("type", "")).lower() for k in ["lab", "test", "investigation"])]
    if len(lab_events) >= 2:
        patterns.append({
            "pattern_name": "Longitudinal Biomarker Surveillance",
            "type": "LAB_TRAJECTORY",
            "description": f"Serial laboratory evaluations documented across {len(lab_events)} observation points.",
            "evidence_count": len(lab_events),
            "confidence": "High",
            "provenance": "[Document Derived]"
        })

    # Fallback when insufficient data
    has_sufficient_data = len(patterns) > 0
    return {
        "patient_id": patient_id,
        "has_sufficient_data": has_sufficient_data,
        "patterns": patterns,
        "notice": None if has_sufficient_data else "Not enough longitudinal data to identify a reliable pattern. At least 2 longitudinal events across symptoms, labs, or consultations are required."
    }

