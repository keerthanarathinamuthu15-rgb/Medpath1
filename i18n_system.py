"""
MedPath — Internationalization (i18n) & Localization System
Languages Supported: English (en), Hindi (hi), Tamil (ta)
Theme: Clinical + Multilingual Access for Diverse Indian Healthcare Contexts
Strict 4-Color Design System Compliance (#AFD5D0, #20575B, #000000, #FFFFFF).
Zero emojis in UI strings.
"""

import streamlit as st
from typing import Dict, Any, List, Tuple, Optional

# Supported Languages Definition
SUPPORTED_LANGUAGES: List[Tuple[str, str]] = [
    ("en", "English"),
    ("ta", "தமிழ் (Tamil)"),
    ("hi", "हिन्दी (Hindi)")
]

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "nav_chat_ai": {
        "en": "Chat with AI",
        "hi": "एआई से बात करें",
        "ta": "AI உடன் அரட்டையடிக்கவும்"
    },
    "title_chat_ai": {
        "en": "Chat with MedPath AI Assistant",
        "hi": "मेडपाथ एआई सहायक से बात करें",
        "ta": "மெட்பாத் AI மருத்துவ உதவியாளருடன் உரையாடவும்"
    },
    "title_saved_notes": {
        "en": "Saved Notes History",
        "hi": "सहेजे गए नोट्स का इतिहास",
        "ta": "சேமிக்கப்பட்ட குறிப்புகள் வரலாறு"
    },
    "btn_save_notes": {
        "en": "Save Clinical Notes",
        "hi": "क्लिनिकल नोट्स सहेजें",
        "ta": "மருத்துவக் குறிப்புகளைச் சேமிக்கவும்"
    },
    "caption_doctor_notes": {
        "en": "Record and review clinical notes for the selected patient.",
        "hi": "चयनित रोगी के लिए क्लिनिकल नोट्स दर्ज करें और समीक्षा करें।",
        "ta": "தேர்ந்தெடுக்கப்பட்ட நோயாளிக்கான மருத்துவக் குறிப்புகளைப் பதிவுசெய்து மதிப்பாய்வு செய்யவும்."
    },
    "title_doctor_notes": {
        "en": "Doctor Clinical Notes",
        "hi": "डॉक्टर क्लिनिकल नोट्स",
        "ta": "மருத்துவர் மருத்துவ குறிப்புகள்"
    },
    "lbl_status_queued": {
        "en": "Registered & In Queue",
        "hi": "पंजीकृत और कतार में",
        "ta": "பதிவு செய்யப்பட்டது & வரிசையில் உள்ளது"
    },
    "lbl_token": {
        "en": "Token Number",
        "hi": "टोकन संख्या",
        "ta": "டோக்கன் எண்"
    },
    "title_brief_report": {
        "en": "Case Registration Brief Report",
        "hi": "केस पंजीकरण संक्षिप्त रिपोर्ट",
        "ta": "மருத்துவ வழக்கு பதிவு சுருக்க அறிக்கை"
    },
    "btn_submit_case_ayush": {
        "en": "Submit AYUSH Holistic Case Registration",
        "hi": "आयुष समग्र केस पंजीकरण जमा करें",
        "ta": "ஆயுஷ் மருத்துவ வழக்கை சமர்ப்பிக்கவும்"
    },
    "btn_submit_case_allo": {
        "en": "Submit Allopathic Case Registration",
        "hi": "एलोपैथिक केस पंजीकरण जमा करें",
        "ta": "அலோபதி மருத்துவ வழக்கை சமர்ப்பிக்கவும்"
    },
    "lbl_consulting_doctor": {
        "en": "Consulting Doctor",
        "hi": "परामर्श चिकित्सक",
        "ta": "ஆலோசனை மருத்துவர்"
    },
    "lbl_lifestyle_habits": {
        "en": "Diet, Sleep Pattern, Physical Activity, Smoking/Alcohol",
        "hi": "आहार, नींद का पैटर्न, शारीरिक गतिविधि, धूम्रपान/शराब",
        "ta": "உணவு, தூக்க முறை, உடற்பயிற்சி, புகை/மது பழக்கம்"
    },
    "lbl_recent_labs": {
        "en": "Recent Lab Reports, Imaging, or Vital Checks",
        "hi": "हाल की लैब रिपोर्ट, इमेजिंग या वाइटल जांच",
        "ta": "சமீபத்திய ஆய்வக அறிக்கைகள் அல்லது முக்கிய பரிசோதனைகள்"
    },
    "lbl_prev_treatments": {
        "en": "Previous Treatments / Consultations Attempted",
        "hi": "पहले किए गए उपचार / परामर्श",
        "ta": "முந்தைய சிகிச்சைகள் / ஆலோசனைகள்"
    },
    "lbl_current_meds": {
        "en": "Current Medications & Dosages",
        "hi": "वर्तमान दवाइयां और खुराक",
        "ta": "தற்போதைய மருந்துகள் மற்றும் அளவுகள்"
    },
    "lbl_known_allergies": {
        "en": "Known Drug / Food Allergies (or NKDA)",
        "hi": "ज्ञात दवा / खाद्य एलर्जी (या कोई ज्ञात एलर्जी नहीं)",
        "ta": "அறியப்பட்ட மருந்து / உணவு ஒவ்வாமைகள் (அல்லது ஒவ்வாமை இல்லை)"
    },
    "lbl_family_history": {
        "en": "Family Medical History",
        "hi": "पारिवारिक चिकित्सा इतिहास",
        "ta": "குடும்ப மருத்துவ வரலாறு"
    },
    "lbl_previous_diagnoses": {
        "en": "Previous Diagnoses & Surgical History",
        "hi": "पिछला निदान और सर्जरी का इतिहास",
        "ta": "முந்தைய மருத்துவ அறுதியிடல் மற்றும் அறுவை சிகிச்சை வரலாறு"
    },
    "lbl_associated_symptoms": {
        "en": "Associated Symptoms",
        "hi": "संबंधित लक्षण",
        "ta": "தொடர்புடைய அறிகுறிகள்"
    },
    "lbl_severity_level": {
        "en": "Severity Level",
        "hi": "गंभीरता का स्तर",
        "ta": "தீவிர நிலை"
    },
    "lbl_onset_duration": {
        "en": "Onset Duration",
        "hi": "लक्षणों की अवधि",
        "ta": "அறிகுறிகளின் கால அளவு"
    },
    "lbl_main_symptoms": {
        "en": "Main Symptoms & Body Location",
        "hi": "मुख्य लक्षण और शरीर का स्थान",
        "ta": "முக்கிய அறிகுறிகள் மற்றும் உடல் பகுதி"
    },
    "lbl_primary_chief_complaint": {
        "en": "Primary Chief Complaint / Reason for Case",
        "hi": "प्राथमिक मुख्य शिकायत / परामर्श का कारण",
        "ta": "முதன்மைக் குறைபாடு / வழக்கிற்கான காரணம்"
    },
    "section_associated_symptoms": {
        "en": "Associated Symptoms",
        "hi": "संबंधित लक्षण",
        "ta": "தொடர்புடைய அறிகுறிகள்"
    },
    "q_associated_symptoms": {
        "en": "Which symptoms are you experiencing? You can just say a word like 'fever' or 'cough'.",
        "hi": "आप कौन से लक्षणों का अनुभव कर रहे हैं? आप 'बुखार' या 'खांसी' जैसा एक शब्द भी कह सकते हैं।",
        "ta": "நீங்கள் என்ன அறிகுறிகளை அனுபவிக்கிறீர்கள்? 'காய்ச்சல்' அல்லது 'இருமல்' போன்ற ஒரு வார்த்தையையும் நீங்கள் கூறலாம்."
    },
    "voice_guided_intake": {
        "en": "Answer by Voice Instead (recommended for visually impaired patients)",
        "hi": "आवाज द्वारा उत्तर दें (दृष्टिबाधित रोगियों के लिए अनुशंसित)",
        "ta": "குரல் மூலம் பதிலளிக்கவும் (பார்வைக் குறைபாடுள்ள நோயாளிகளுக்கு பரிந்துரைக்கப்படுகிறது)"
    },
    "post_auth_dashboard": {
        "en": "Go to My Dashboard",
        "hi": "मेरे डैशबोर्ड पर जाएं",
        "ta": "எனது கட்டுப்பாட்டு பலகைக்குச் செல்லவும்"
    },
    "post_auth_case_registration": {
        "en": "Case Registration",
        "hi": "केस पंजीकरण",
        "ta": "வழக்கு பதிவு"
    },
    "post_auth_choice_subtitle": {
        "en": "Choose one option to continue.",
        "hi": "जारी रखने के लिए एक विकल्प चुनें।",
        "ta": "தொடர ஒரு விருப்பத்தைத் தேர்ந்தெடுக்கவும்."
    },
    "welcome_patient": {
        "en": "Welcome, {name}",
        "hi": "स्वागत है, {name}",
        "ta": "வரவேற்பு, {name}"
    },

    "post_auth_welcome": {
        "en": "Welcome",
        "hi": "स्वागत है",
        "ta": "வரவேற்கிறோம்"
    },
    "post_auth_subtitle": {
        "en": "Please select how you would like to proceed today:",
        "hi": "कृपया चुनें कि आप आज कैसे आगे बढ़ना चाहते हैं:",
        "ta": "இன்று நீங்கள் எவ்வாறு தொடர விரும்புகிறீர்கள் என்பதைத் தேர்ந்தெடுக்கவும்:"
    },
    "title_case_registration": {
        "en": "Case Registration",
        "hi": "केस पंजीकरण",
        "ta": "வழக்கு பதிவு"
    },
    "desc_case_registration": {
        "en": "Start a new clinical case intake, describe symptoms via voice/text, and submit your initial health assessment.",
        "hi": "एक नया क्लिनिकल केस शुरू करें, आवाज/टेक्स्ट के माध्यम से लक्षणों का वर्णन करें, और अपना प्रारंभिक स्वास्थ्य मूल्यांकन जमा करें।",
        "ta": "புதிய மருத்துவ வழக்கை பதிவு செய்யவும், குரல்/உரை வழியாக அறிகுறிகளை விவரிக்கவும், உங்கள் ஆரம்ப சுகாதார மதிப்பீட்டை சமர்ப்பிக்கவும்."
    },
    "btn_start_case_reg": {
        "en": "Start Case Registration",
        "hi": "केस पंजीकरण शुरू करें",
        "ta": "வழக்கு பதிவைத் தொடங்குங்கள்"
    },
    "title_patient_dashboard": {
        "en": "Patient Dashboard",
        "hi": "रोगी डैशबोर्ड",
        "ta": "நோயாளி கட்டுப்பாட்டு பலகை"
    },
    "desc_patient_dashboard": {
        "en": "Access your existing health records, clinical care timeline, medical reports, and physician insights.",
        "hi": "अपने मौजूदा स्वास्थ्य रिकॉर्ड, क्लिनिकल केयर टाइमलाइन, मेडिकल रिपोर्ट और डॉक्टर की सलाह देखें।",
        "ta": "உங்கள் தற்போதைய மருத்துவ ஆவணங்கள், சிகிச்சை காலவரிசை, மருத்துவ அறிக்கைகள் மற்றும் மருத்துவர் குறிப்புகளை அணுகவும்."
    },
    "btn_goto_dashboard": {
        "en": "Go to Dashboard",
        "hi": "डैशबोर्ड पर जाएं",
        "ta": "டாஷ்போர்டிற்குச் செல்லவும்"
    },
    "q_chief_complaint": {
        "en": "Please state your primary health concern and main symptoms.",
        "hi": "कृपया अपनी प्राथमिक स्वास्थ्य समस्या और मुख्य लक्षणों का वर्णन करें।",
        "ta": "தயவுசெய்து உங்கள் முதன்மை சுகாதார பிரச்சனை மற்றும் முக்கிய அறிகுறிகளைக் குறிப்பிடவும்."
    },
    "q_symptoms": {
        "en": "Describe your main symptoms, pain location, and characteristics.",
        "hi": "अपने मुख्य लक्षणों, दर्द के स्थान और विशेषताओं का वर्णन करें।",
        "ta": "உங்கள் முக்கிய அறிகுறிகள், வலி உள்ள இடம் மற்றும் தன்மையை விவரிக்கவும்."
    },
    "q_duration": {
        "en": "How long have you been experiencing these symptoms?",
        "hi": "आप इन लक्षणों को कितने समय से अनुभव कर रहे हैं?",
        "ta": "எவ்வளவு காலமாக இந்த அறிகுறிகளை அனுபவித்து வருகிறீர்கள்?"
    },
    "q_severity": {
        "en": "What is the severity of your discomfort?",
        "hi": "आपकी तकलीफ की गंभीरता कितनी है?",
        "ta": "உங்கள் அசௌகரியத்தின் தீவிரம் என்ன?"
    },
    "q_assoc_symptoms": {
        "en": "Select or speak any associated symptoms you have.",
        "hi": "अपने संबंधित लक्षणों को चुनें या बोलें।",
        "ta": "உங்களுக்கு இருக்கும் தொடர்புடைய அறிகுறிகளை தேர்ந்தெடுக்கவும் அல்லது பேசவும்."
    },
    "q_med_history": {
        "en": "Do you have any previous medical conditions or surgical history?",
        "hi": "क्या आपकी कोई पिछली चिकित्सीय स्थिति या सर्जरी का इतिहास है?",
        "ta": "உங்களுக்கு முந்தைய மருத்துவ நிலைகள் அல்லது அறுவை சிகிச்சை வரலாறு உள்ளதா?"
    },
    "q_allergies": {
        "en": "Do you have any known drug or food allergies?",
        "hi": "क्या आपको कोई ज्ञात दवा या खाद्य एलर्जी है?",
        "ta": "உங்களுக்கு ஏதேனும் மருந்து அல்லது உணவு ஒவ்வாமை உள்ளதா?"
    },
    "q_current_meds": {
        "en": "List any medications and dosages you are currently taking.",
        "hi": "वर्तमान में ली जा रही दवाइयों और खुराक की सूची दें।",
        "ta": "தற்போது நீங்கள் எடுத்துக்கொள்ளும் மருந்துகள் மற்றும் அளவுகளைக் குறிப்பிடவும்."
    },
    "q_lifestyle": {
        "en": "Describe your daily diet, sleep pattern, and physical activity.",
        "hi": "अपने दैनिक आहार, नींद के पैटर्न और शारीरिक गतिविधि का वर्णन करें।",
        "ta": "உங்கள் தினசரி உணவு, தூக்க முறை மற்றும் உடல் செயல்பாடுகளை விவரிக்கவும்."
    },
    "auto_detected_symptoms": {
        "en": "Auto-detected Associated Symptoms from Speech",
        "hi": "आवाज से स्वतः पहचाने गए संबंधित लक्षण",
        "ta": "குரல் மூலம் தானாகக் கண்டறியப்பட்ட தொடர்புடைய அறிகுறிகள்"
    },
    # App Branding & Common
    "app_name": {
        "en": "MedPath",
        "hi": "मेडपाथ",
        "ta": "மெட்பாத்"
    },
    "app_tagline": {
        "en": "Connecting every step of the healthcare journey.",
        "hi": "स्वास्थ्य सेवा यात्रा के हर चरण को जोड़ना।",
        "ta": "சுகாதார பயணத்தின் ஒவ்வொரு படியையும் இணைக்கிறது."
    },
    "clinical_platform": {
        "en": "Clinical Care Platform",
        "hi": "नैदानिक देखभाल मंच",
        "ta": "மருத்துவ பராமரிப்பு தளம்"
    },
    "get_started": {
        "en": "Get Started",
        "hi": "शुरू करें",
        "ta": "தொடங்குங்கள்"
    },
    "access_portal": {
        "en": "Access Portal",
        "hi": "प्रवेश पोर्टल",
        "ta": "அணுகல் தளம்"
    },
    "scan_qr": {
        "en": "QR Access",
        "hi": "क्यूआर एक्सेस",
        "ta": "QR அணுகல்"
    },
    "manual_access": {
        "en": "Manual Access",
        "hi": "मैनुअल एक्सेस",
        "ta": "கைமுறை அணுகல்"
    },
    "sign_in": {
        "en": "Sign In",
        "hi": "साइन इन करें",
        "ta": "உள்நுழைக"
    },
    "register": {
        "en": "Register",
        "hi": "पंजीकरण करें",
        "ta": "பதிவு செய்க"
    },
    "logout": {
        "en": "Logout",
        "hi": "लॉग आउट",
        "ta": "வெளியேறு"
    },
    
    # Patient Entry Screen (§5.2)
    "welcome_medpath": {
        "en": "Welcome to MedPath",
        "hi": "मेडपाथ में आपका स्वागत है",
        "ta": "மெட்பாத்திற்கு வருக"
    },
    "patient_entry_desc": {
        "en": "Seamless healthcare coordination, longitudinal records, and integrated consultations.",
        "hi": "सहज स्वास्थ्य सेवा समन्वय, दीर्घकालिक रिकॉर्ड और एकीकृत परामर्श।",
        "ta": "தடையற்ற சுகாதார ஒருங்கிணைப்பு, மருத்துவ பதிவுகள் மற்றும் ஆலோசனை."
    },
    "entry_dashboard": {
        "en": "Dashboard",
        "hi": "डैशबोर्ड पर जाएं",
        "ta": "டாஷ்போர்டு"
    },
    "entry_start_case": {
        "en": "Start Case",
        "hi": "केस शुरू करें",
        "ta": "வழக்கு தொடங்குக"
    },

    # Treatment Pathways (§4.6, §5.3)
    "select_pathway": {
        "en": "Select Treatment Pathway",
        "hi": "उपचार मार्ग चुनें",
        "ta": "சிகிச்சை பாதையைத் தேர்ந்தெடுக்கவும்"
    },
    "pathway_allopathy": {
        "en": "Allopathic Medicine",
        "hi": "एलोपैथिक चिकित्सा",
        "ta": "அலோபதி மருத்துவம்"
    },
    "pathway_allopathy_desc": {
        "en": "Standard clinical diagnosis, pharmaceuticals, and modern medical review.",
        "hi": "मानक नैदानिक निदान, दवाएं और आधुनिक चिकित्सा समीक्षा।",
        "ta": "நிலையான மருத்துவ பரிசோதனை, மருந்துகள் மற்றும் நவீன மருத்துவ ஆய்வு."
    },
    "pathway_ayush": {
        "en": "Ayurvedic / AYUSH Holistic",
        "hi": "आयुर्वेदिक / आयुष समग्र",
        "ta": "ஆயுர்வேத / ஆயுஷ் மருத்துவம்"
    },
    "pathway_ayush_desc": {
        "en": "Traditional constitution analysis (Prakriti/Agni), herbal formulations, and holistic regimen.",
        "hi": "पारंपरिक प्रकृति, अग्नि विश्लेषण, हर्बल योग और समग्र स्वास्थ्य व्यवस्था।",
        "ta": "பாரம்பரிய உடலமைப்பு (பிரகிருதி/அக்னி), மூலிகை மருந்துகள் மற்றும் முழுமையான நலவாழ்வு."
    },
    "active_treatment_path": {
        "en": "Active Treatment Path",
        "hi": "सक्रिय उपचार मार्ग",
        "ta": "செயலில் உள்ள சிகிச்சை பாதை"
    },
    
    # Navigation - Patient (Exact 9 items §5.1)
    "nav_home": {"en": "Dashboard", "hi": "डैशबोर्ड", "ta": "டாஷ்போர்டு"},
    "nav_start_case": {"en": "Start Case", "hi": "केस शुरू करें", "ta": "வழக்கு தொடங்குக"},
    "nav_my_health": {"en": "Start Case", "hi": "केस शुरू करें", "ta": "வழக்கு தொடங்குக"},
    "nav_timeline": {"en": "Timeline", "hi": "समयरेखा", "ta": "காலவரிசை"},
    "nav_health_timeline": {"en": "Timeline", "hi": "समयरेखा", "ta": "காலவரிசை"},
    "nav_clinical_assessment": {"en": "Clinical Assessment", "hi": "नैदानिक मूल्यांकन", "ta": "மருத்துவ மதிப்பீடு"},
    "nav_consultation": {"en": "Consultation", "hi": "परामर्श", "ta": "மருத்துவ ஆலோசனை"},
    "nav_consultation_prep": {"en": "Consultation", "hi": "परामर्श", "ta": "மருத்துவ ஆலோசனை"},
    "nav_care_plans": {"en": "Care Plan", "hi": "देखभाल योजना", "ta": "பராமரிப்பு திட்டம்"},
    "nav_documents": {"en": "Documents", "hi": "दस्तावेज़", "ta": "ஆவணங்கள்"},
    "nav_patient_inputs": {"en": "Patient Inputs", "hi": "रोगी इनपुट", "ta": "நோயாளி உள்ளீடுகள்"},
    "nav_profile": {"en": "Profile", "hi": "मेरी प्रोफ़ाइल", "ta": "சுயவிவரம்"},
    "nav_settings": {"en": "Settings", "hi": "सेटिंग्स", "ta": "அமைப்புகள்"},
    "nav_accessibility": {"en": "Accessibility Settings", "hi": "सुलभता सेटिंग्स", "ta": "அணுகல்தன்மை அமைப்புகள்"},
    "nav_evidence_graph": {"en": "Clinical Insights", "hi": "नैदानिक अंतर्दृष्टि", "ta": "மருத்துவ நுண்ணறிவுகள்"},
    "nav_clinical_insights": {"en": "Clinical Insights", "hi": "नैदानिक अंतर्दृष्टि", "ta": "மருத்துவ நுண்ணறிவுகள்"},
    "nav_case_workspace": {"en": "Case Workspace", "hi": "केस कार्यक्षेत्र", "ta": "வழக்கு பணியிடம்"},
    "nav_clinical_assistant": {"en": "Clinical Assistant", "hi": "नैदानिक सहायक", "ta": "மருத்துவ உதவியாளர்"},

    # Navigation - Doctor
    "nav_doctor_dashboard": {"en": "Dashboard", "hi": "डैशबोर्ड", "ta": "டாஷ்போர்டு"},
    "nav_doctor_review": {"en": "Clinical Review", "hi": "नैदानिक समीक्षा", "ta": "மருத்துவ ஆய்வு"},
    "nav_doctor_evidence": {"en": "Clinical Insights", "hi": "नैदानिक अंतर्दृष्टि", "ta": "மருத்துவ நுண்ணறிவுகள்"},
    "nav_doctor_patients": {"en": "Patients", "hi": "मरीज़", "ta": "நோயாளிகள்"},
    "nav_doctor_search": {"en": "Search Patient", "hi": "मरीज़ खोजें", "ta": "நோயாளி தேடல்"},
    "nav_doctor_timeline": {"en": "Timeline", "hi": "समयरेखा", "ta": "காலவரிசை"},
    "nav_doctor_documents": {"en": "Patient Inputs", "hi": "रोगी इनपुट", "ta": "நோயாளி உள்ளீடுகள்"},
    "nav_doctor_patient_inputs": {"en": "Patient Inputs", "hi": "रोगी इनपुट", "ta": "நோயாளி உள்ளீடுகள்"},
    "nav_doctor_notes": {"en": "Notes", "hi": "टिप्पणियाँ", "ta": "குறிப்புகள்"},
    "nav_doctor_insights": {"en": "Clinical Insights", "hi": "अंतर्दृष्टि", "ta": "நுண்ணறிவு"},
    "nav_doctor_alerts": {"en": "Alerts", "hi": "अलर्ट", "ta": "எச்சரிக்கைகள்"},
    "nav_doctor_profile": {"en": "Profile", "hi": "प्रोफ़ाइल", "ta": "சுயவிவரம்"},

    # Navigation - CHW (Exact 10 items §4.1)
    "nav_chw_dashboard": {"en": "Dashboard", "hi": "डैशबोर्ड", "ta": "டாஷ்போர்டு"},
    "nav_chw_case_registration": {"en": "Case Registration", "hi": "केस पंजीकरण", "ta": "வழக்கு பதிவு"},
    "nav_chw_clinical_evidence": {"en": "Clinical Insights", "hi": "नैदानिक अंतर्दृष्टि", "ta": "மருத்துவ நுண்ணறிவுகள்"},
    "nav_chw_patients": {"en": "Patients", "hi": "मरीज़", "ta": "நோயாளிகள்"},
    "nav_chw_documents": {"en": "Patient Inputs", "hi": "रोगी इनपुट", "ta": "நோயாளி உள்ளீடுகள்"},
    "nav_chw_patient_inputs": {"en": "Patient Inputs", "hi": "रोगी इनपुट", "ta": "நோயாளி உள்ளீடுகள்"},
    "nav_chw_notes": {"en": "Notes", "hi": "टिप्पणियाँ", "ta": "குறிப்புகள்"},
    "nav_chw_timeline": {"en": "Timeline", "hi": "समयरेखा", "ta": "காலவரிசை"},
    "nav_chw_alerts": {"en": "Alerts", "hi": "अलर्ट", "ta": "எச்சரிக்கைகள்"},
    "nav_chw_profile": {"en": "Profile", "hi": "प्रोफ़ाइल", "ta": "சுயவிவரம்"},
    "nav_chw_settings": {"en": "Settings", "hi": "सेटिंग्स", "ta": "அமைப்புகள்"},

    # CHW Dashboard Actions
    "action_load_patient": {"en": "Load Patient", "hi": "मरीज़ लोड करें", "ta": "நோயாளி ஏற்று"},
    "action_case_registration": {"en": "Case Registration", "hi": "केस पंजीकरण", "ta": "வழக்கு பதிவு"},
    "action_add_patient": {"en": "Add Patient", "hi": "नया मरीज़ जोड़ें", "ta": "நோயாளி சேர்க்க"},
    "action_search_patient": {"en": "Search Patient", "hi": "मरीज़ खोजें", "ta": "நோயாளி தேட"},

    # Patient Card Fields & Badges (§4.4)
    "priority_high": {"en": "HIGH PRIORITY", "hi": "उच्च प्राथमिकता", "ta": "அதிக முன்னுரிமை"},
    "priority_medium": {"en": "MEDIUM PRIORITY", "hi": "मध्यम प्राथमिकता", "ta": "நடுத்தர முன்னுரிமை"},
    "priority_low": {"en": "LOW PRIORITY", "hi": "सामान्य प्राथमिकता", "ta": "குறைந்த முன்னுரிமை"},
    "label_patient_id": {"en": "Patient ID", "hi": "मरीज़ आईडी", "ta": "நோயாளி ஐடி"},
    "label_location": {"en": "Location", "hi": "स्थान", "ta": "இடம்"},
    "label_phone": {"en": "Phone", "hi": "फ़ोन", "ta": "தொலைபேசி"},
    "label_immediate_alert": {"en": "Immediate Alert", "hi": "तत्काल अलर्ट", "ta": "உடனடி எச்சரிக்கை"},
    "label_assisted_by": {"en": "Assisted by: CHW — ", "hi": "सहायक: आशा कार्यकर्ता — ", "ta": "உதவியாளர்: CHW — "},
    "action_call": {"en": "Call", "hi": "कॉल करें", "ta": "அழைக்க"},
    "action_reschedule": {"en": "Reschedule", "hi": "पुनर्निर्धारित करें", "ta": "மறுதிட்டமிடு"},
    "action_resolved": {"en": "Resolved", "hi": "समाधान हुआ", "ta": "தீர்க்கப்பட்டது"},

    # Documents Workflow Strings (Fixes §4.9 Documents bug)
    "doc_upload": {"en": "Upload Document", "hi": "दस्तावेज़ अपलोड करें", "ta": "ஆவணத்தைப் பதிவேற்று"},
    "doc_name": {"en": "Document Name", "hi": "दस्तावेज़ का नाम", "ta": "ஆவணப் பெயர்"},
    "doc_type": {"en": "Document Type", "hi": "दस्तावेज़ का प्रकार", "ta": "ஆவண வகை"},
    "doc_status": {"en": "Status", "hi": "स्थिति", "ta": "நிலை"},
    "doc_processing": {"en": "Processing", "hi": "प्रसंस्करण", "ta": "செயலாக்கம்"},
    "doc_analysis": {"en": "Analysis", "hi": "विश्लेषण", "ta": "பகுப்பாய்வு"},
    "doc_workflow": {"en": "Workflow", "hi": "कार्यप्रवाह", "ta": "பணிப்பாய்வு"},
    "doc_completed": {"en": "Completed", "hi": "पूर्ण", "ta": "முடிந்தது"},
    "doc_waiting": {"en": "Waiting", "hi": "प्रतीक्षारत", "ta": "காத்திருக்கிறது"},
    "doc_not_analyzed": {"en": "Not analyzed", "hi": "विश्लेषित नहीं", "ta": "பகுப்பாய்வு செய்யப்படவில்லை"},
    "doc_errors": {"en": "Errors", "hi": "त्रुटियाँ", "ta": "பிழைகள்"},
    "doc_view": {"en": "View Document", "hi": "दस्तावेज़ देखें", "ta": "ஆவணத்தைப் பார்க்கவும்"},
    "doc_upload_success": {"en": "Document uploaded successfully.", "hi": "दस्तावेज़ सफलतापूर्वक अपलोड किया गया।", "ta": "ஆவணம் வெற்றிகரமாக பதிவேற்றப்பட்டது."},
    "doc_choose_category": {"en": "Document Category", "hi": "दस्तावेज़ श्रेणी", "ta": "ஆவண வகை"},
    "doc_select_file": {"en": "Select PDF or Image File", "hi": "पीडीएफ या छवि फ़ाइल चुनें", "ta": "PDF அல்லது படக் கோப்பைத் தேர்ந்தெடுக்கவும்"},
    "doc_uploaded_documents": {"en": "Uploaded Documents", "hi": "अपलोड किए गए दस्तावेज़", "ta": "பதிவேற்றப்பட்ட ஆவணங்கள்"},

    # Case Registration Form Sections
    "section_patient_info": {"en": "Patient Information", "hi": "मरीज़ की जानकारी", "ta": "நோயாளி தகவல்"},
    "section_chief_complaint": {"en": "Chief Complaint", "hi": "मुख्य शिकायत", "ta": "முதன்மைக் குறைபாடு"},
    "section_present_symptoms": {"en": "Present Symptoms", "hi": "वर्तमान लक्षण", "ta": "தற்போதைய அறிகுறிகள்"},
    "section_duration": {"en": "Duration", "hi": "अवधि", "ta": "கால அளவு"},
    "section_severity": {"en": "Severity", "hi": "गंभीरता", "ta": "தீவிரம்"},
    "section_assoc_symptoms": {"en": "Associated Symptoms", "hi": "संबंधित लक्षण", "ta": "தொடர்புடைய அறிகுறிகள்"},
    "section_prev_history": {"en": "Previous Medical History", "hi": "पिछला चिकित्सा इतिहास", "ta": "முந்தைய மருத்துவ வரலாறு"},
    "section_med_history": {"en": "Medication History", "hi": "दवाइयों का इतिहास", "ta": "மருந்து வரலாறு"},
    "section_family_history": {"en": "Family History", "hi": "पारिवारिक इतिहास", "ta": "குடும்ப வரலாறு"},
    "section_lifestyle": {"en": "Lifestyle / Diet", "hi": "जीवनशैली / आहार", "ta": "வாழ்க்கை முறை / உணவு"},
    "section_basic_clinical": {"en": "Basic Clinical Information", "hi": "मूल नैदानिक जानकारी", "ta": "அடிப்படை மருத்துவ தகவல்"},
    "section_ayush_info": {"en": "AYUSH Holistic Assessment", "hi": "आयुष समग्र मूल्यांकन", "ta": "ஆயுஷ் முழுமையான மதிப்பீடு"},
    "section_followup_referral": {"en": "Follow-up / Referral Information", "hi": "फॉलो-अप / रेफरल जानकारी", "ta": "பின்தொடர்தல் / பரிந்துரை தகவல்"},

    # Care Journey Continuum Stages
    "stage_registration": {"en": "Registration", "hi": "पंजीकरण", "ta": "பதிவு"},
    "stage_initial_assessment": {"en": "Initial Assessment", "hi": "प्रारंभिक मूल्यांकन", "ta": "ஆரம்ப மதிப்பீடு"},
    "stage_clinical_evaluation": {"en": "Clinical Evaluation", "hi": "नैदानिक मूल्यांकन", "ta": "மருத்துவ மதிப்பீடு"},
    "stage_consultation": {"en": "Doctor Consultation", "hi": "डॉक्टर परामर्श", "ta": "மருத்துவர் ஆலோசனை"},
    "stage_treatment": {"en": "Treatment / Intervention", "hi": "उपचार / हस्तक्षेप", "ta": "சிகிச்சை / தலையீடு"},
    "stage_followup": {"en": "Follow-up", "hi": "फॉलो-अप", "ta": "பின்தொடர்தல்"},
    "stage_outcome": {"en": "Outcome", "hi": "परिणाम", "ta": "முடிவு"},

    # Doctor Consultation & Assignment
    "assigned_doctor": {"en": "Assigned Doctor", "hi": "नियुक्त डॉक्टर", "ta": "நியமிக்கப்பட்ட மருத்துவர்"},
    "select_doctor": {"en": "Select Registered Doctor", "hi": "पंजीकृत डॉक्टर चुनें", "ta": "பதிவுசெய்த மருத்துவரைத் தேர்ந்தெடுக்கவும்"},
    "consultation_prep": {"en": "Prepare for Doctor Consultation", "hi": "डॉक्टर परामर्श की तैयारी करें", "ta": "மருத்துவர் ஆலோசனைக்குத் தயாராகுங்கள்"},

    # Common Actions & Buttons
    "btn_save": {"en": "Save", "hi": "सहेजें", "ta": "சேமி"},
    "btn_submit": {"en": "Submit", "hi": "जमा करें", "ta": "சமர்ப்பி"},
    "btn_next": {"en": "Next", "hi": "अगला", "ta": "அடுத்து"},
    "btn_back": {"en": "Back", "hi": "पीछे", "ta": "பின்செல்"},
    "btn_cancel": {"en": "Cancel", "hi": "रद्द करें", "ta": "ரத்து"},
    "btn_upload": {"en": "Upload Document", "hi": "दस्तावेज़ अपलोड करें", "ta": "ஆவணத்தைப் பதிவேற்று"},
    "btn_print": {"en": "Print Report", "hi": "रिपोर्ट प्रिंट करें", "ta": "அறிக்கையை அச்சிடுக"},
    "btn_download": {"en": "Download Letter", "hi": "पत्र डाउनलोड करें", "ta": "கடிதத்தைப் பதிவிறக்குக"},
    "btn_update_language": {"en": "Update Language", "hi": "भाषा अपडेट करें", "ta": "மொழியைப் புதுப்பி"},
    "btn_create_care_plan": {"en": "Create Care Plan", "hi": "देखभाल योजना बनाएं", "ta": "பராமரிப்பு திட்டம் உருவாக்கு"},

    # Empty States & Feedback
    "empty_no_patients": {
        "en": "No patients registered yet under your account.",
        "hi": "आपके खाते के अंतर्गत अभी कोई मरीज़ पंजीकृत नहीं है।",
        "ta": "உங்கள் கணக்கின் கீழ் இதுவரை எந்த நோயாளியும் பதிவு செய்யப்படவில்லை."
    },
    "empty_no_alerts": {
        "en": "No active clinical alerts identified.",
        "hi": "कोई सक्रिय नैदानिक अलर्ट नहीं पाया गया।",
        "ta": "செயலில் உள்ள மருத்துவ எச்சரிக்கைகள் இல்லை."
    },
    "empty_no_documents": {
        "en": "No medical documents uploaded yet.",
        "hi": "अभी तक कोई चिकित्सा दस्तावेज़ अपलोड नहीं किया गया है।",
        "ta": "மருத்துவ ஆவணங்கள் எதுவும் இன்னும் பதிவேற்றப்படவில்லை."
    },
    "empty_no_notes": {
        "en": "No clinical notes recorded for this patient.",
        "hi": "इस मरीज़ के लिए कोई नैदानिक नोट दर्ज नहीं है।",
        "ta": "இந்த நோயாளிக்கு மருத்துவ குறிப்புகள் எதுவும் பதிவு செய்யப்படவில்லை."
    },
    "empty_no_care_plans": {
        "en": "No care plan has been created yet.",
        "hi": "अभी तक कोई देखभाल योजना नहीं बनाई गई है।",
        "ta": "இதுவரை எந்த பராமரிப்பு திட்டமும் உருவாக்கப்படவில்லை."
    },

    # Voice Intake & Accessibility (§8, §7)
    "voice_speak_answer": {"en": "Speak your answer", "hi": "अपना उत्तर बोलें", "ta": "உங்கள் பதிலை பேசுங்கள்"},
    "voice_listen_question": {"en": "Listen", "hi": "सुनें", "ta": "கேளுங்கள்"},
    "voice_did_you_say": {"en": "Did you say:", "hi": "क्या आपने कहा:", "ta": "நீங்கள் கூறியது:"},
    "voice_confirm": {"en": "Confirm", "hi": "पुष्टि करें", "ta": "உறுதி செய்"},
    "voice_confirm_action": {"en": "Confirm", "hi": "पुष्टि करें", "ta": "உறுதி செய்"},
    "voice_rerecord": {"en": "Record Again", "hi": "पुनः रिकॉर्ड करें", "ta": "மீண்டும் பதிவு செய்"},
    "voice_try_again": {"en": "Try Again", "hi": "पुनः प्रयास करें", "ta": "மீண்டும் முயற்சி செய்"},
    "voice_unavailable": {"en": "Voice input is not available — please type your answer.", "hi": "ध्वनि इनपुट उपलब्ध नहीं है — कृपया अपना उत्तर टाइप करें।", "ta": "குரல் உள்ளீடு கிடைக்கவில்லை — உங்கள் பதிலை தட்டச்சு செய்யவும்."},
    "voice_recording": {"en": "Listening... Speak now.", "hi": "सुन रहे हैं... अब बोलें।", "ta": "கேட்கிறது... இப்போது பேசுங்கள்."},
    "voice_report_title": {"en": "Record Voice Health Report", "hi": "ध्वनि स्वास्थ्य रिपोर्ट दर्ज करें", "ta": "குரல் வழி சுகாதார அறிக்கை பதிவு"},
    "voice_report_subtitle": {"en": "Speak naturally in your preferred language to record symptoms, progress, or health updates.", "hi": "लक्षण, प्रगति या स्वास्थ्य अपडेट रिकॉर्ड करने के लिए अपनी पसंदीदा भाषा में स्वाभाविक रूप से बोलें।", "ta": "அறிகுறிகள், முன்னேற்றம் அல்லது சுகாதார விவரங்களைப் பதிவு செய்ய உங்கள் விருப்ப மொழியில் இயல்பாகப் பேசுங்கள்."},
    "voice_report_prompt": {"en": "Please speak your health update or symptoms clearly after pressing the record button.", "hi": "कृपया रिकॉर्ड बटन दबाने के बाद अपने स्वास्थ्य अपडेट या लक्षणों को स्पष्ट रूप से बोलें।", "ta": "பதிவு பொத்தானை அழுத்திய பிறகு உங்கள் சுகாதார நிலை அல்லது அறிகுறிகளைத் தெளிவாகப் பேசுங்கள்."},
    "voice_submit_report": {"en": "Save Voice Report to Medical Record", "hi": "चिकित्सा रिकॉर्ड में ध्वनि रिपोर्ट सहेजें", "ta": "மருத்துவ பதிவேட்டில் குரல் அறிக்கையைச் சேமிக்கவும்"},
    "voice_report_saved": {"en": "Voice report saved successfully to your timeline and clinical record!", "hi": "ध्वनि रिपोर्ट आपकी समयरेखा और नैदानिक रिकॉर्ड में सफलतापूर्वक सहेजी गई!", "ta": "குரல் அறிக்கை உங்கள் காலவரிசை மற்றும் மருத்துவ பதிவேட்டில் வெற்றிகரமாக சேமிக்கப்பட்டது!"},
    "preferred_language": {"en": "Preferred Language", "hi": "पसंदीदा भाषा", "ta": "விருப்பமான மொழி"},
    "stages": {"en": "Stages", "hi": "चरण", "ta": "நிலைகள்"},
    "stage_registration": {"en": "Registration", "hi": "पंजीकरण", "ta": "பதிவு"},
    "stage_initial_assessment": {"en": "Initial Assessment", "hi": "प्रारंभिक मूल्यांकन", "ta": "ஆரம்ப மதிப்பீடு"},
    "stage_clinical_evaluation": {"en": "Clinical Evaluation", "hi": "नैदानिक मूल्यांकन", "ta": "மருத்துவ மதிப்பீடு"},
    "stage_doctor_consultation": {"en": "Doctor Consultation", "hi": "डॉक्टर परामर्श", "ta": "மருத்துவர் ஆலோசனை"},
    "stage_treatment": {"en": "Treatment", "hi": "उपचार", "ta": "சிகிச்சை"},
    "stage_follow_up": {"en": "Follow-up", "hi": "अनुवर्ती परामर्श", "ta": "தொடர் ஆலோசனை"},
    "stage_outcome": {"en": "Outcome", "hi": "परिणाम", "ta": "முடிவு"},

    # Settings & Language
    "settings_title": {"en": "Workspace Settings", "hi": "कार्यक्षेत्र सेटिंग्स", "ta": "அமைப்புகள்"},
    "language_selector_title": {"en": "Application Language", "hi": "एप्लिकेशन भाषा", "ta": "பயன்பாட்டு மொழி"},
    "language_saved": {"en": "Language updated successfully.", "hi": "भाषा सफलतापूर्वक अपडेट की गई।", "ta": "மொழி வெற்றிகரமாக புதுப்பிக்கப்பட்டது."}
}

def get_current_language(user: Optional[Dict[str, Any]] = None) -> str:
    """
    Returns the active language code bound to the current user profile or per-user session key.
    Prevents language cross-contamination between different concurrent/switched users.
    """
    active_user = user or st.session_state.get("user")
    if active_user and isinstance(active_user, dict):
        if active_user.get("preferred_language"):
            return str(active_user["preferred_language"]).strip().lower()
        if active_user.get("language"):
            return str(active_user["language"]).strip().lower()
        uid = active_user.get("user_id") or active_user.get("patient_id")
        if uid and f"user_lang_{uid}" in st.session_state:
            return st.session_state[f"user_lang_{uid}"]

    if "medpath_language" not in st.session_state:
        st.session_state["medpath_language"] = "en"
    return st.session_state["medpath_language"]

def set_current_language(lang_code: str, user: Optional[Dict[str, Any]] = None) -> None:
    """Sets the active language code on the user profile and per-user session state."""
    valid_codes = [code for code, _ in SUPPORTED_LANGUAGES]
    if lang_code in valid_codes:
        st.session_state["medpath_language"] = lang_code
        active_user = user or st.session_state.get("user")
        if active_user and isinstance(active_user, dict):
            active_user["preferred_language"] = lang_code
            active_user["language"] = lang_code
            uid = active_user.get("user_id") or active_user.get("patient_id")
            if uid:
                st.session_state[f"user_lang_{uid}"] = lang_code

def t(key: str, lang: Optional[str] = None, default: Optional[str] = None) -> str:
    """
    Translates a key into the specified language or active session language.
    Falls back gracefully to English and then to the provided default string.
    """
    active_lang = lang or get_current_language()
    entry = TRANSLATIONS.get(key)
    if entry:
        if active_lang in entry:
            return entry[active_lang]
        if "en" in entry:
            return entry["en"]
    return default if default is not None else key

def render_language_selector(key: str = "global_language_selector", label: Optional[str] = None) -> str:
    """
    Compatibility function for language selection.
    """
    return render_settings_language_form(key=key, label=label)

def render_settings_language_form(key: str = "settings_language_form", label: Optional[str] = None) -> str:
    """
    Renders language selection with an explicit 'Update Language' button (§4.9).
    The workspace language ONLY changes when the user presses Update.
    """
    curr = get_current_language()
    lang_labels = [name for _, name in SUPPORTED_LANGUAGES]
    lang_codes = [code for code, _ in SUPPORTED_LANGUAGES]
    curr_idx = lang_codes.index(curr) if curr in lang_codes else 0

    display_label = label or t("language_selector_title", curr, "Application Language")

    col1, col2 = st.columns([3, 1])
    with col1:
        selected_label = st.selectbox(
            display_label,
            options=lang_labels,
            index=curr_idx,
            key=f"{key}_select"
        )
    with col2:
        st.write("") # vertical alignment spacing
        st.write("")
        update_clicked = st.button(
            t("btn_update_language", curr, "Update"),
            type="primary",
            key=f"{key}_btn",
            use_container_width=True
        )

    selected_code = lang_codes[lang_labels.index(selected_label)]
    if update_clicked:
        set_current_language(selected_code)
        st.success(t("language_saved", selected_code, "Language updated successfully."))
        st.rerun()

    return curr
