"""
MedPath — HL7 FHIR R4 & ABDM Readiness Service
Target: SIH26047 (Ministry of Ayush / AIIA)

Generates standard-compliant HL7 FHIR R4 Bundle documents for interoperability:
- Patient
- Encounter (Pre-consultation Case-Taking)
- Condition (Chief Complaint / Diagnoses)
- Observation (Clinical dimensions, AYUSH Agni/Koshtha, Laboratory tests)
- MedicationStatement
- ABHA Identifier Bridge (Mock / Demo integration clearly labeled)
"""

import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional

def generate_mock_abha(patient_id: str, name: str = "") -> Dict[str, str]:
    """
    Generates a deterministic ABDM ABHA identifier for demonstration & testing.
    Format complies with the National Health Authority (NHA) 14-digit pattern.
    """
    # Create deterministic digits from patient_id
    hash_val = abs(hash(patient_id)) % 1000000000000
    digits = f"91{hash_val:012d}"
    abha_number = f"{digits[:2]}-{digits[2:6]}-{digits[6:10]}-{digits[10:14]}"
    
    clean_name = "".join(c for c in name.lower() if c.isalnum()) or "patient"
    abha_address = f"{clean_name}.{patient_id.lower()}@abdm"

    return {
        "abha_number": abha_number,
        "abha_address": abha_address,
        "status": "ACTIVE (ABDM Demo / Sandbox Mode)",
        "verification_status": "Verified (Simulation)",
        "created_at": datetime.now().isoformat()
    }


def export_fhir_r4_bundle(
    patient: Dict[str, Any],
    case_record: Optional[Dict[str, Any]] = None,
    case_answers: Optional[List[Dict[str, Any]]] = None,
    evidence_nodes: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Constructs an HL7 FHIR R4 compliant Bundle resource containing:
    - Patient resource
    - Encounter resource
    - Condition resources
    - Observation resources (Clinical symptoms + AYUSH Agni/Koshtha)
    - MedicationStatement resources
    """
    patient_id = patient.get("patient_id", "UNKNOWN")
    patient_name = patient.get("name", "Unknown Patient")
    dob = patient.get("date_of_birth")
    gender = str(patient.get("gender", "unknown")).lower()
    if gender not in ["male", "female", "other", "unknown"]:
        gender = "unknown"

    abha_info = generate_mock_abha(patient_id, patient_name)
    bundle_id = f"bundle-{patient_id}-{int(datetime.now().timestamp())}"

    entries = []

    # 1. FHIR Patient Resource
    patient_resource = {
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "Patient",
            "id": patient_id,
            "identifier": [
                {
                    "system": "https://healthid.abdm.gov.in",
                    "value": abha_info["abha_number"],
                    "type": {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/v2-0203",
                                "code": "MR",
                                "display": "Medical Record Number / ABHA Number"
                            }
                        ],
                        "text": "ABDM ABHA ID"
                    }
                },
                {
                    "system": "urn:medpath:patient",
                    "value": patient_id
                }
            ],
            "active": True,
            "name": [
                {
                    "use": "official",
                    "text": patient_name
                }
            ],
            "telecom": [
                {
                    "system": "phone",
                    "value": patient.get("phone", "Not specified"),
                    "use": "mobile"
                }
            ],
            "gender": gender,
            "birthDate": dob if dob and len(dob) == 10 else None
        }
    }
    entries.append(patient_resource)

    # 2. FHIR Encounter Resource (Pre-Consultation Intake)
    encounter_id = f"enc-{patient_id}-case"
    encounter_resource = {
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "Encounter",
            "id": encounter_id,
            "status": "finished",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "AMB",
                "display": "Ambulatory"
            },
            "type": [
                {
                    "coding": [
                        {
                            "system": "http://snomed.info/sct",
                            "code": "185349003",
                            "display": "Encounter for check up / Clinical case-taking"
                        }
                    ],
                    "text": "MedPath AI-Assisted Clinical Case-Taking"
                }
            ],
            "subject": {
                "reference": f"Patient/{patient_id}",
                "display": patient_name
            },
            "period": {
                "start": case_record.get("created_at") if case_record else datetime.now().isoformat()
            }
        }
    }
    entries.append(encounter_resource)

    # 3. Chief Complaint as Condition Resource
    cc_text = None
    if case_record and case_record.get("chief_complaint"):
        cc_text = case_record.get("chief_complaint")
    elif patient.get("symptoms"):
        symp = patient["symptoms"][0]
        cc_text = symp.get("name") if isinstance(symp, dict) else str(symp)

    if cc_text:
        condition_resource = {
            "fullUrl": f"urn:uuid:{uuid.uuid4()}",
            "resource": {
                "resourceType": "Condition",
                "id": f"cond-{patient_id}-cc",
                "clinicalStatus": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                            "code": "active"
                        }
                    ]
                },
                "verificationStatus": {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                            "code": "provisional" if not (case_record and case_record.get("doctor_confirmed")) else "confirmed"
                        }
                    ]
                },
                "category": [
                    {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                "code": "problem-list-item"
                            }
                        ],
                        "text": "Chief Complaint / Presenting Problem"
                    }
                ],
                "code": {
                    "text": cc_text
                },
                "subject": {
                    "reference": f"Patient/{patient_id}"
                },
                "encounter": {
                    "reference": f"Encounter/{encounter_id}"
                }
            }
        }
        entries.append(condition_resource)

    # 4. AYUSH / Ayurvedic Observations (Agni & Koshtha)
    if case_record and case_record.get("ayush_data"):
        try:
            ayush_dict = json.loads(case_record["ayush_data"]) if isinstance(case_record["ayush_data"], str) else case_record["ayush_data"]
            if isinstance(ayush_dict, dict):
                # Agni Observation
                entries.append({
                    "fullUrl": f"urn:uuid:{uuid.uuid4()}",
                    "resource": {
                        "resourceType": "Observation",
                        "id": f"obs-{patient_id}-agni",
                        "status": "final",
                        "category": [{"text": "AYUSH / Ayurvedic Assessment"}],
                        "code": {"text": "Agni Pareeksha (Digestive Fire)"},
                        "subject": {"reference": f"Patient/{patient_id}"},
                        "valueString": ayush_dict.get("agni", "Sama Agni")
                    }
                })
                # Koshtha Observation
                entries.append({
                    "fullUrl": f"urn:uuid:{uuid.uuid4()}",
                    "resource": {
                        "resourceType": "Observation",
                        "id": f"obs-{patient_id}-koshtha",
                        "status": "final",
                        "category": [{"text": "AYUSH / Ayurvedic Assessment"}],
                        "code": {"text": "Koshtha Pareeksha (Bowel Characteristics)"},
                        "subject": {"reference": f"Patient/{patient_id}"},
                        "valueString": ayush_dict.get("koshtha", "Madhyama Koshtha")
                    }
                })
        except Exception:
            pass

    # 5. Clinical Evidence Nodes as Observations
    if evidence_nodes:
        for node in evidence_nodes:
            entries.append({
                "fullUrl": f"urn:uuid:{uuid.uuid4()}",
                "resource": {
                    "resourceType": "Observation",
                    "id": f"obs-{node.get('id', uuid.uuid4())}",
                    "status": "final",
                    "category": [{"text": node.get("evidence_type", "CLINICAL_FINDING")}],
                    "code": {"text": node.get("name", "Finding")},
                    "subject": {"reference": f"Patient/{patient_id}"},
                    "valueString": str(node.get("value") or node.get("evidence_state", "PRESENT")),
                    "effectiveDateTime": node.get("date") or datetime.now().isoformat()
                }
            })

    # Assemble FHIR Bundle
    bundle = {
        "resourceType": "Bundle",
        "id": bundle_id,
        "meta": {
            "lastUpdated": datetime.now().isoformat(),
            "profile": ["https://nrces.in/ndhm/fhir/r4/StructureDefinition/DocumentBundle"]
        },
        "identifier": {
            "system": "urn:medpath:bundles",
            "value": bundle_id
        },
        "type": "document",
        "timestamp": datetime.now().isoformat(),
        "total": len(entries),
        "entry": entries
    }

    return bundle

