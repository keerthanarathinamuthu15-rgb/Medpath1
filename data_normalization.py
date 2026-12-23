"""
MedPath — Central Data Normalization & Extraction Pipeline
Ensures zero raw JSON/dict dumps, no crashes on `.join()`, and seamless handling
of nested n8n, AI, and database payloads.
"""

import json
import logging
import re
from typing import Any, Dict, List, Optional, Union

# Re-export language selectors for convenience and backward compatibility
try:
    from i18n_system import render_language_selector, render_settings_language_form
except Exception:
    def render_language_selector(key: str = "global_language_selector", label: Optional[str] = None) -> str:
        try:
            import i18n_system
            return i18n_system.render_language_selector(key=key, label=label)
        except Exception:
            return "en"

    def render_settings_language_form(key: str = "settings_language_form", label: Optional[str] = None) -> str:
        try:
            import i18n_system
            return i18n_system.render_settings_language_form(key=key, label=label)
        except Exception:
            return "en"

logger = logging.getLogger("medpath.data_normalization")

DEBUG_MODE = False


def normalize_response(data: Any) -> Any:
    """
    Recursively normalizes any incoming backend/AI/n8n data.
    Parses JSON strings, nested JSON strings, dicts, lists, primitives, and None.
    Never raises an uncaught exception.
    """
    if data is None:
        return None
    if isinstance(data, str):
        trimmed = data.strip()
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                parsed = json.loads(trimmed)
                return normalize_response(parsed)
            except Exception:
                return data
        return data
    if isinstance(data, dict):
        normalized = {}
        for k, v in data.items():
            normalized[k] = normalize_response(v)
        return normalized
    if isinstance(data, list):
        return [normalize_response(item) for item in data]
    return data


def normalize_list(value: Any) -> List[Any]:
    """
    Safely normalizes any value into a clean list of items.
    Handles None, strings, lists, tuples, sets, JSON strings, and dicts.
    Guarantees strings are never treated as character iterables.
    """
    if value is None:
        return []
    if isinstance(value, str):
        val_str = value.strip()
        if not val_str:
            return []
        if (val_str.startswith("[") and val_str.endswith("]")):
            try:
                parsed = json.loads(val_str)
                return normalize_list(parsed)
            except Exception:
                pass
        if "\n" in val_str:
            parts = [p.strip() for p in val_str.split("\n") if p.strip()]
            return parts if parts else [val_str]
        if ";" in val_str:
            parts = [p.strip() for p in val_str.split(";") if p.strip()]
            return parts if parts else [val_str]
        return [val_str]
    if isinstance(value, (list, tuple, set)):
        results = []
        for item in value:
            if item is None:
                continue
            if isinstance(item, str):
                s = item.strip()
                if s:
                    results.append(s)
            elif isinstance(item, (list, tuple, set)):
                results.extend(normalize_list(item))
            else:
                results.append(item)
        return results
    if isinstance(value, dict):
        return [value]
    s_val = str(value).strip()
    return [s_val] if s_val else []


def safe_get(item: Any, key: str, default: Any = "-") -> Any:
    """Safely read a field from an item that may be a dict, a string, or None."""
    if isinstance(item, dict):
        if key in item and item[key] is not None:
            return item[key]
        aliases = {
            "name": ("symptom", "medication", "title", "label", "text", "event", "name"),
            "description": ("details", "notes", "text", "description", "findings"),
            "date": ("onset", "created_at", "timestamp", "date"),
            "reason": ("chief_complaint", "complaint", "reason"),
        }
        for alias in aliases.get(key, ()):
            if alias in item and item[alias] is not None:
                return item[alias]
        return default
    if isinstance(item, str):
        if key in ("name", "title", "label", "text", "description", "reason", "symptom", "medication", "event"):
            return item if item else default
        return default
    if item is None:
        return default
    return str(item)


def extract_natural_voice_answer(transcript: str, target_field_type: str = "general") -> str:
    """
    Extracts atomic structured answers from natural voice descriptions.
    e.g. "I usually sleep around seven hours" -> "7 hours"
    """
    if not transcript or not isinstance(transcript, str):
        return ""
    text = transcript.strip()
    t_lower = text.lower()
    
    if target_field_type == "sleep":
        m = re.search(r'(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(hours?|hrs?|மணி|घंटे)', t_lower)
        if m:
            num_map = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10"}
            val = num_map.get(m.group(1), m.group(1))
            return f"{val} hours"
    elif target_field_type == "severity":
        if "severe" in t_lower or "தீவிர" in t_lower or "गंभीर" in t_lower:
            return "Severe"
        if "mild" in t_lower or "லேசான" in t_lower or "हल्का" in t_lower:
            return "Mild"
        if "moderate" in t_lower or "மிதமான" in t_lower or "मध्यम" in t_lower:
            return "Moderate"
    
    return text


def display_value(value: Any) -> str:
    """
    Safely convert any backend value (dict/list/str/int/float/bool/None/JSON-string)
    into a clean human-readable display string without throwing TypeErrors.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        trimmed = value.strip()
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                parsed = json.loads(trimmed)
                return display_value(parsed)
            except Exception:
                pass
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, dict):
        for key in ("name", "title", "label", "text", "description", "value", "event", "symptom", "medication"):
            if key in value and value[key]:
                return display_value(value[key])
        return ", ".join(
            f"{k}: {display_value(v)}" for k, v in value.items() if v is not None and not str(k).startswith("_")
        )
    if isinstance(value, (list, tuple, set)):
        items = [display_value(item) for item in value if item is not None]
        return ", ".join(item for item in items if item)
    return str(value)


def normalize_symptom(item: Any) -> Dict[str, Any]:
    """
    Normalizes a single symptom item into a standard dict:
    {"id": "...", "name": "...", "severity": "...", "onset": "...", "system": "..."}
    Preserves all existing dictionary fields without loss.
    """
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id") or res.get("symptom_id", "SYM")
        res["name"] = display_value(res.get("name") or res.get("symptom") or res.get("title", "Symptom"))
        res["severity"] = display_value(res.get("severity", "Moderate"))
        res["onset"] = display_value(res.get("onset") or res.get("date", ""))
        res["duration"] = display_value(res.get("duration", ""))
        res["notes"] = display_value(res.get("notes", ""))
        res["system"] = res.get("system", "unknown")
        return res
    elif isinstance(item, str) and item.strip():
        return {
            "id": "SYM",
            "name": item.strip(),
            "severity": "Moderate",
            "onset": "",
            "duration": "",
            "notes": "",
            "system": "unknown"
        }
    return {
        "id": "SYM",
        "name": str(item) if item is not None else "Symptom",
        "severity": "Moderate",
        "onset": "",
        "duration": "",
        "notes": "",
        "system": "unknown"
    }


def normalize_symptoms(raw_symptoms: Any) -> List[Dict[str, Any]]:
    """Normalizes any symptom representation into a list of symptom dictionaries."""
    norm = normalize_response(raw_symptoms)
    if isinstance(norm, dict):
        norm = norm.get("symptoms", [])
    if isinstance(norm, str):
        if (norm.strip().startswith("[") and norm.strip().endswith("]")):
            try:
                parsed = json.loads(norm.strip())
                return normalize_symptoms(parsed)
            except Exception:
                pass
        items = [s.strip() for s in norm.split(",") if s.strip()]
        return [normalize_symptom(s) for s in items]
    if isinstance(norm, (list, tuple, set)):
        return [normalize_symptom(item) for item in norm if item is not None and str(item).strip()]
    return []


def normalize_medication(item: Any) -> Dict[str, Any]:
    """
    Normalizes a single medication item into a standard dict:
    {"id": "...", "name": "...", "system": "...", "dosage": "...", "frequency": "...", "status": "Active"}
    Preserves all existing dictionary fields without loss.
    ONLY sets system="unknown" when original record does not specify system.
    """
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id") or res.get("medication_id", "MED")
        res["name"] = display_value(res.get("name") or res.get("medication") or res.get("medicine") or res.get("title", "Medication"))
        # Only use unknown when not specified
        if "system" not in res or res["system"] is None or not str(res["system"]).strip():
            res["system"] = "unknown"
        else:
            res["system"] = str(res["system"]).strip()
        res["dosage"] = display_value(res.get("dosage") or res.get("dose") or res.get("form", "-"))
        res["frequency"] = display_value(res.get("frequency") or res.get("schedule", "-"))
        res["duration"] = display_value(res.get("duration", ""))
        res["status"] = display_value(res.get("status", "Active"))
        return res
    elif isinstance(item, str) and item.strip():
        raw_str = item.strip()
        system = "unknown"
        clean_name = raw_str
        if raw_str.upper().startswith("[AYUSH]"):
            system = "ayush"
            clean_name = raw_str[7:].strip()
        elif raw_str.upper().startswith("[ALLOPATHY]"):
            system = "allopathy"
            clean_name = raw_str[11:].strip()
        elif raw_str.upper().startswith("[HERBAL]"):
            system = "ayush"
            clean_name = raw_str[8:].strip()

        return {
            "id": "MED",
            "name": clean_name,
            "system": system,
            "dosage": "-",
            "frequency": "-",
            "duration": "",
            "status": "Active"
        }
    return {
        "id": "MED",
        "name": str(item) if item is not None else "Medication",
        "system": "unknown",
        "dosage": "-",
        "frequency": "-",
        "duration": "",
        "status": "Active"
    }


def normalize_medications(raw_meds: Any) -> List[Dict[str, Any]]:
    """Normalizes any medication representation (string, list, semicolon-separated) into a list of medication dicts."""
    norm = normalize_response(raw_meds)
    if isinstance(norm, dict):
        norm = norm.get("medications", [])
    if isinstance(norm, str):
        if (norm.strip().startswith("[") and norm.strip().endswith("]")):
            try:
                parsed = json.loads(norm.strip())
                return normalize_medications(parsed)
            except Exception:
                pass
        # Semicolon-separated or newline-separated medication list
        parts = [p.strip() for p in re.split(r"[;\n]+", norm) if p.strip()]
        return [normalize_medication(p) for p in parts]
    if isinstance(norm, (list, tuple, set)):
        results = []
        for item in norm:
            if isinstance(item, str) and ";" in item:
                parts = [p.strip() for p in item.split(";") if p.strip()]
                for p in parts:
                    results.append(normalize_medication(p))
            elif item is not None and str(item).strip():
                results.append(normalize_medication(item))
        return results
    return []


def normalize_lab(item: Any) -> Dict[str, Any]:
    """Normalizes a single lab finding."""
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id", "LAB")
        res["name"] = display_value(res.get("name") or res.get("test", "Laboratory Test"))
        res["test"] = res["name"]
        res["value"] = display_value(res.get("value") or res.get("result", ""))
        res["unit"] = display_value(res.get("unit", ""))
        res["date"] = display_value(res.get("date", "Recent"))
        return res
    elif isinstance(item, str) and item.strip():
        return {
            "id": "LAB",
            "name": item.strip(),
            "test": item.strip(),
            "value": "",
            "unit": "",
            "date": "Recent"
        }
    return {
        "id": "LAB",
        "name": str(item),
        "test": str(item),
        "value": "",
        "unit": "",
        "date": "Recent"
    }


def normalize_labs(raw_labs: Any) -> List[Dict[str, Any]]:
    """Normalizes any lab representation into a list of lab dicts."""
    norm = normalize_response(raw_labs)
    if isinstance(norm, dict):
        norm = norm.get("labs", [])
    if isinstance(norm, (list, tuple, set)):
        return [normalize_lab(item) for item in norm if item is not None and str(item).strip()]
    if isinstance(norm, str) and norm.strip():
        parts = [p.strip() for p in re.split(r"[,;\n]+", norm) if p.strip()]
        return [normalize_lab(p) for p in parts]
    return []


def normalize_condition(item: Any) -> Dict[str, Any]:
    """Normalizes a single clinical condition/diagnosis."""
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id", "COND")
        res["name"] = display_value(res.get("name") or res.get("diagnosis") or res.get("condition", "Condition"))
        res["diagnosis"] = res["name"]
        res["status"] = display_value(res.get("status", "Active"))
        return res
    elif isinstance(item, str) and item.strip():
        return {
            "id": "COND",
            "name": item.strip(),
            "diagnosis": item.strip(),
            "status": "Active"
        }
    return {
        "id": "COND",
        "name": str(item),
        "diagnosis": str(item),
        "status": "Active"
    }


def normalize_conditions(raw_conditions: Any) -> List[Dict[str, Any]]:
    """Normalizes any conditions representation into a list of condition dicts."""
    norm = normalize_response(raw_conditions)
    if isinstance(norm, dict):
        norm = norm.get("conditions", [])
    if isinstance(norm, (list, tuple, set)):
        return [normalize_condition(item) for item in norm if item is not None and str(item).strip()]
    if isinstance(norm, str) and norm.strip():
        parts = [p.strip() for p in re.split(r"[,;\n]+", norm) if p.strip()]
        return [normalize_condition(p) for p in parts]
    return []


def normalize_timeline_event(item: Any) -> Dict[str, Any]:
    """Normalizes a single timeline event."""
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id", "EVT")
        res["date"] = display_value(res.get("date") or res.get("timestamp", "Recent"))
        res["type"] = display_value(res.get("type") or res.get("event_type", "Clinical Event"))
        res["title"] = display_value(res.get("title") or res.get("description") or res.get("type", "Clinical Event"))
        res["description"] = display_value(res.get("description") or res.get("event") or res.get("title", ""))
        res["source"] = display_value(res.get("source", "Clinical Record"))
        res["evidence"] = display_value(res.get("evidence", ""))
        res["ai_generated"] = bool(res.get("ai_generated", False))
        return res
    elif isinstance(item, str) and item.strip():
        return {
            "id": "EVT",
            "date": "Recent",
            "type": "Note",
            "title": item.strip()[:60],
            "description": item.strip(),
            "source": "Clinical Record",
            "evidence": "",
            "ai_generated": False
        }
    return {
        "id": "EVT",
        "date": "Recent",
        "type": "Note",
        "title": "Clinical Event",
        "description": str(item),
        "source": "Clinical Record",
        "evidence": "",
        "ai_generated": False
    }


def normalize_timeline(raw_events: Any) -> List[Dict[str, Any]]:
    """Normalizes any timeline representation into a list of sorted timeline dicts."""
    norm = normalize_response(raw_events)
    if isinstance(norm, dict):
        norm = norm.get("timeline", [])
    results = []
    if isinstance(norm, (list, tuple, set)):
        results = [normalize_timeline_event(item) for item in norm if item is not None and str(item).strip()]
    return sorted(results, key=lambda x: str(x.get("date", "")), reverse=True)


def normalize_care_plan(item: Any) -> Dict[str, Any]:
    """Normalizes a single care plan dict."""
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id", "CP")
        res["title"] = display_value(res.get("title") or res.get("goal", "Clinical Care Plan"))
        res["doctor_name"] = display_value(res.get("doctor_name") or res.get("responsible_role", "Attending Physician"))
        res["status"] = display_value(res.get("status", "Active"))
        res["follow_up_date"] = display_value(res.get("follow_up_date") or res.get("next_review", "To be scheduled"))
        
        # Normalize nested lists
        res["medications_prescribed"] = normalize_list(res.get("medications_prescribed"))
        res["investigations_ordered"] = [display_value(i) for i in normalize_list(res.get("investigations_ordered")) if i]
        res["lifestyle_recommendations"] = [display_value(l) for l in normalize_list(res.get("lifestyle_recommendations")) if l]
        res["dietary_recommendations"] = [display_value(d) for d in normalize_list(res.get("dietary_recommendations")) if d]
        res["patient_tasks"] = [display_value(t) for t in normalize_list(res.get("patient_tasks")) if t]
        return res
    return {
        "id": "CP",
        "title": str(item),
        "doctor_name": "Attending Physician",
        "status": "Active",
        "follow_up_date": "To be scheduled",
        "medications_prescribed": [],
        "investigations_ordered": [],
        "lifestyle_recommendations": [],
        "patient_tasks": []
    }


def normalize_care_plans(raw_plans: Any) -> List[Dict[str, Any]]:
    """Normalizes care plans into a list of care plan dicts."""
    norm = normalize_response(raw_plans)
    if isinstance(norm, dict):
        norm = norm.get("care_plans", []) or norm.get("care_plan", [])
    if isinstance(norm, (list, tuple, set)):
        return [normalize_care_plan(item) for item in norm if item is not None]
    return []


def normalize_document(item: Any) -> Dict[str, Any]:
    """Normalizes a single document item."""
    if isinstance(item, dict):
        res = dict(item)
        res["id"] = res.get("id") or res.get("document_id", "DOC")
        res["name"] = display_value(res.get("name") or res.get("filename", "Medical Document"))
        res["type"] = display_value(res.get("type") or res.get("doc_type", "Medical Document"))
        res["upload_date"] = display_value(res.get("upload_date") or res.get("uploadedAt") or res.get("created_at", "Recent"))
        res["processing_status"] = display_value(res.get("processing_status") or res.get("status", "Completed"))
        res["analysis_status"] = display_value(res.get("analysis_status", "Completed"))
        res["status"] = display_value(res.get("status", "Uploaded"))
        res["summary"] = display_value(res.get("ai_summary") or res.get("summary") or res.get("analysis", ""))
        res["file_path"] = res.get("file_path") or res.get("path", "")
        return res
    return {
        "id": "DOC",
        "name": str(item),
        "type": "Medical Document",
        "upload_date": "Recent",
        "processing_status": "Completed",
        "analysis_status": "Completed",
        "status": "Uploaded",
        "summary": "",
        "file_path": ""
    }


def normalize_documents(raw_docs: Any) -> List[Dict[str, Any]]:
    """Normalizes documents into a list of document dicts."""
    norm = normalize_response(raw_docs)
    if isinstance(norm, dict):
        norm = norm.get("documents", [])
    if isinstance(norm, (list, tuple, set)):
        return [normalize_document(item) for item in norm if item is not None]
    return []


def normalize_patient_record(patient: Any) -> Dict[str, Any]:
    """
    Central Data Normalization Helper for MedPath Patient Records.
    Takes any patient dictionary and ensures:
    - symptoms: List of dicts [{"name": ..., "severity": ..., ...}]
    - medications: List of dicts [{"name": ..., "system": ..., "dosage": ..., ...}]
    - labs: List of dicts [{"name": ..., "value": ..., ...}]
    - conditions: List of dicts [{"name": ..., "diagnosis": ..., ...}]
    - timeline: List of dicts [{"id": ..., "date": ..., "type": ..., ...}]
    - documents: List of dicts [{"id": ..., "name": ..., ...}]
    - care_plans: List of dicts
    Preserves all existing fields, metadata, and custom keys.
    """
    if not isinstance(patient, dict):
        return {}

    # Create shallow copy
    p = dict(patient)
    p["symptoms"] = normalize_symptoms(p.get("symptoms", []))
    p["medications"] = normalize_medications(p.get("medications", []))
    p["labs"] = normalize_labs(p.get("labs", []))
    p["conditions"] = normalize_conditions(p.get("conditions", []))
    p["timeline"] = normalize_timeline(p.get("timeline", []))
    p["documents"] = normalize_documents(p.get("documents", []))
    if "care_plans" in p:
        p["care_plans"] = normalize_care_plans(p.get("care_plans", []))
    elif "care_plan" in p:
        p["care_plans"] = normalize_care_plans(p.get("care_plan", []))
    else:
        p["care_plans"] = []
    return p


# Aliases for backward compatibility
extract_symptoms = normalize_symptoms
extract_medications = normalize_medications
extract_timeline = normalize_timeline
extract_care_plans = normalize_care_plans
extract_documents = normalize_documents


def map_transcript_to_symptoms(transcript: str, lang: str = "en") -> List[str]:
    """
    Matches speech recognition transcript words across English, Tamil, and Hindi
    to standard clinical symptom categories used in multiselect and clinical intake.
    """
    if not transcript or not isinstance(transcript, str):
        return []

    t_lower = transcript.lower().strip()
    matched = []

    symptom_keywords = {
        "Fever": [
            "fever", "high temperature", "temperature", "chills", "febrile", "hot body",
            "காய்ச்சல்", "சுரம்", "சூடு", "கொதிப்பு",
            "बुखार", "ज्वर", "ताप", "गर्म शरीर"
        ],
        "Cough": [
            "cough", "coughing", "dry cough", "wet cough", "phlegm", "sputum",
            "இருமல்", "சளி இருமல்", "வறட்டு இருமல்",
            "खांसी", "कफ", "सूखी खांसी", "बलगम"
        ],
        "Shortness of breath": [
            "shortness of breath", "breathless", "breathlessness", "difficulty breathing", "dyspnea", "wheezing", "asthma", "gasping",
            "மூச்சுத்திணறல்", "மூச்சு வாங்குதல்", "மூச்சு சிரமம்", "இளைப்பு",
            "सांस लेने में तकलीफ", "सांस फूलना", "दम घुटना", "सांस", "दमा"
        ],
        "Chest tightness": [
            "chest tightness", "chest pain", "chest pressure", "heavy chest", "angina",
            "நெஞ்சு வலி", "நெஞ்சு இறுக்கம்", "மார்பு வலி", "நெஞ்சு பாரம்",
            "सीने में जकड़न", "छाती में दर्द", "सीने में दर्द", "छाती में भारीपन"
        ],
        "Headache": [
            "headache", "head ache", "migraine", "head pain", "throbbing head",
            "தலைவலி", "ஒற்றைத் தலைவலி", "தலை பாரம்",
            "सिरदर्द", "सिर दर्द", "माइग्रेन", "आधा सीसी"
        ],
        "Nausea": [
            "nausea", "vomiting", "vomit", "queasy", "throwing up", "emesis",
            "குமட்டல்", "வாந்தி", "எடுப்பு",
            "मतली", "उल्टी", "जी मिचलाना", "कै"
        ],
        "Dizziness": [
            "dizziness", "dizzy", "lightheaded", "vertigo", "giddiness", "fainting",
            "தலைசுற்றல்", "மயக்கம்", "சுற்றல்",
            "चक्कर", "चक्कर आना", "बेहोशी", "घूमना"
        ],
        "Fatigue": [
            "fatigue", "tired", "tiredness", "exhaustion", "weakness", "lethargy", "low energy",
            "சோர்வு", "களைப்பு", "பலவீனம்", "உடற்சோர்வு", "அசதி",
            "थकान", "कमजोरी", "थकावट", "सुस्ती", "आलस"
        ],
        "Loss of appetite": [
            "loss of appetite", "no appetite", "not eating", "poor appetite", "anorexia",
            "பசியின்மை", "பசி இல்லை", "சாப்பிட பிடிக்கவில்லை",
            "भूख न लगना", "भूख में कमी", "भूख कम", "अरुचि"
        ],
        "Cold / Runny nose": [
            "cold", "runny nose", "sneezing", "congestion", "blocked nose", "rhinitis",
            "சளி", "மூக்கொழுகுதல்", "தும்மல்", "மூக்கடைப்பு",
            "सर्दी", "जुकाम", "नाक बहना", "छींक", "नाक बंद"
        ],
        "Body pain / Myalgia": [
            "body pain", "body ache", "muscle pain", "joint pain", "myalgia", "body aches",
            "உடல் வலி", "தசை வலி", "மூட்டு வலி", "கை கால் வலி",
            "बदन दर्द", "शरीर दर्द", "मांसपेशियों में दर्द", "जोड़ों का दर्द"
        ],
        "Sore throat": [
            "sore throat", "throat pain", "throat irritation", "difficulty swallowing", "pharyngitis",
            "தொண்டை வலி", "தொண்டை கரகரப்பு", "தொண்டை எரிச்சல்",
            "गले में खराश", "गले में दर्द", "गला खराब"
        ]
    }

    for symptom_name, keywords in symptom_keywords.items():
        for kw in keywords:
            if kw in t_lower:
                if symptom_name not in matched:
                    matched.append(symptom_name)
                break

    return matched
