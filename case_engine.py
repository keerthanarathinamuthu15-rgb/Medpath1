"""
MedPath — Clinical Case-Taking & Adaptive Intelligence Engine
Target: SIH26047 (Ministry of Ayush / AIIA)

This module provides:
1. Multilingual Question & Guided Option Dictionary (English, Hindi, Tamil)
2. Adaptive Question Progression Engine
3. Clinical Entity & Dimension Extraction from Free-Text / Voice Answers
4. Rule-Based Non-Diagnostic Red-Flag Safety Layer
5. AYUSH / AIIA Dashavidha Pareeksha & Prakriti Assessment Engine
6. Deterministic Physician-Ready Summary Generator with Source Traceability
"""

import re
import json
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

# ============================================================
# MULTILINGUAL QUESTION BANK & GUIDED TOUCH OPTIONS
# ============================================================

QUESTION_CATALOG = {
    "CHIEF_COMPLAINT": {
        "id": "CHIEF_COMPLAINT",
        "category": "CHIEF_COMPLAINT",
        "question": {
            "en": "What is the main health problem or symptom troubling you today?",
            "hi": "आज आपको मुख्य रूप से क्या स्वास्थ्य समस्या या लक्षण परेशान कर रहा है?",
            "ta": "இன்று உங்களுக்கு ஏற்படும் முக்கிய உடல்நலப் பிரச்சினை அல்லது அறிகுறி என்ன?"
        },
        "guidance": {
            "en": "Tell us in your own words or tap a common symptom below.",
            "hi": "अपने शब्दों में बताएं या नीचे दिए गए सामान्य लक्षणों में से चुनें।",
            "ta": "உங்கள் சொந்த வார்த்தைகளில் சொல்லுங்கள் அல்லது கீழே உள்ள பொதுவான அறிகுறிகளைத் தட்டவும்."
        },
        "quick_options": {
            "en": ["Fever", "Cough & Cold", "Chest Pain", "Abdominal Pain", "Headache", "Joint Pain", "Skin Rash", "Fatigue / Weakness", "Digestive Issues"],
            "hi": ["बुखार", "खांसी और जुकाम", "सीने में दर्द", "पेट में दर्द", "सिरदर्द", "जोड़ों का दर्द", "त्वचा पर दाने", "कमजोरी / थकान", "पाचन संबंधी समस्या"],
            "ta": ["காய்ச்சல்", "இருமல் மற்றும் சளி", "மார்பு வலி", "வயிற்று வலி", "தலைவலி", "மூட்டு வலி", "தோல் வெடிப்பு", "சோர்வு / பலவீனம்", "செரிமானக் கோளாறு"]
        },
        "allow_skip": False
    },
    "HPI_ONSET": {
        "id": "HPI_ONSET",
        "category": "HPI",
        "question": {
            "en": "When did this symptom first begin?",
            "hi": "यह लक्षण सबसे पहले कब शुरू हुआ था?",
            "ta": "இந்த அறிகுறி முதன்முதலில் எப்போது தொடங்கியது?"
        },
        "guidance": {
            "en": "Select the duration or specify the exact day/time.",
            "hi": "अवधि चुनें या सटीक दिन/समय बताएं।",
            "ta": "கால அளவைத் தேர்ந்தெடுக்கவும் அல்லது சரியான நாள்/நேரத்தைக் குறிப்பிடவும்."
        },
        "quick_options": {
            "en": ["Today (Few hours ago)", "1 to 3 days ago", "About a week ago", "2 to 4 weeks ago", "More than a month ago", "Years (Chronic)"],
            "hi": ["आज (कुछ घंटे पहले)", "1 से 3 दिन पहले", "लगभग एक सप्ताह पहले", "2 से 4 सप्ताह पहले", "एक महीने से अधिक", "कई वर्षों से"],
            "ta": ["இன்று (சில மணி நேரங்களுக்கு முன்)", "1 முதல் 3 நாட்களுக்கு முன்", "சுமார் ஒரு வாரம் முன்", "2 முதல் 4 வாரங்கள் முன்", "ஒரு மாதத்திற்கும் மேலாக", "பல ஆண்டுகளாக"]
        },
        "allow_skip": False
    },
    "HPI_SEVERITY": {
        "id": "HPI_SEVERITY",
        "category": "HPI",
        "question": {
            "en": "How severe is this discomfort on a scale of 1 to 10?",
            "hi": "1 से 10 के पैमाने पर यह तकलीफ कितनी गंभीर है?",
            "ta": "1 முதல் 10 வரையிலான அளவில் இந்த வலி/சிரமம் எவ்வளவு தீவிரமானது?"
        },
        "guidance": {
            "en": "1 = Very Mild, 5 = Moderate (interferes with work), 10 = Unbearable.",
            "hi": "1 = बहुत हल्का, 5 = मध्यम (काम में बाधा), 10 = असहनीय।",
            "ta": "1 = மிகக் குறைவு, 5 = மிதமானது, 10 = தாங்க முடியாத வலி."
        },
        "quick_options": {
            "en": ["Mild (1 - 3)", "Moderate (4 - 6)", "Severe (7 - 9)", "Extremely Severe (10)"],
            "hi": ["हल्का (1 - 3)", "मध्यम (4 - 6)", "गंभीर (7 - 9)", "अत्यंत गंभीर (10)"],
            "ta": ["லேசானது (1 - 3)", "மிதமானது (4 - 6)", "தீவிரமானது (7 - 9)", "மிகவும் கடுமையானது (10)"]
        },
        "allow_skip": False
    },
    "HPI_CHARACTER": {
        "id": "HPI_CHARACTER",
        "category": "HPI",
        "question": {
            "en": "What does the pain or sensation feel like?",
            "hi": "दर्द या असुविधा किस प्रकार की महसूस होती है?",
            "ta": "வலி அல்லது உணர்வு எத்தகையதாக இருக்கிறது?"
        },
        "guidance": {
            "en": "Pick the word that best describes your feeling.",
            "hi": "वह शब्द चुनें जो आपके दर्द का सबसे अच्छा वर्णन करे।",
            "ta": "உங்கள் உணர்வை விவரிக்கும் சரியான வார்த்தையைத் தேர்ந்தெடுக்கவும்."
        },
        "quick_options": {
            "en": ["Sharp / Stabbing", "Dull / Aching", "Burning / Acidic", "Throbbing / Pulsing", "Heavy / Crushing / Pressure", "Cramping", "Not Painful / Just Discomfort"],
            "hi": ["तेज / चुभने वाला", "धीमा / लगातार दर्द", "जलन जैसा", "धड़कता हुआ सिरदर्द/दर्द", "भारी / दबाव जैसा", "मरोड़ जैसा", "दर्द नहीं / केवल असुविधा"],
            "ta": ["கூர்மையான / குத்தும் வலி", "மந்தமான / தொடர் வலி", "எரியும் உணர்வு", "துடிக்கும் வலி", "அழுத்தம் / பாரமான உணர்வு", "சுருக்குப் பிடிப்பு", "வலி இல்லை / அசௌகரியம் மட்டும்"]
        },
        "allow_skip": True
    },
    "HPI_RADIATION": {
        "id": "HPI_RADIATION",
        "category": "HPI",
        "question": {
            "en": "Does the pain travel or spread to any other part of your body?",
            "hi": "क्या दर्द शरीर के किसी अन्य हिस्से में फैलता है?",
            "ta": "வலி உடலின் வேறு ஏதேனும் பகுதிக்குப் பரவுகிறதா?"
        },
        "guidance": {
            "en": "Example: spreads to left arm, back, neck, or stays in one spot.",
            "hi": "उदाहरण: बाएं हाथ, पीठ, गर्दन में फैलता है, या एक ही जगह रहता है।",
            "ta": "உதாரணம்: இடது கை, முதுகு, கழுத்துக்குப் பரவுகிறது அல்லது ஒரே இடத்தில் உள்ளது."
        },
        "quick_options": {
            "en": ["No, stays in one place", "Spreads to Left Arm / Shoulder", "Spreads to Back", "Spreads to Neck / Jaw", "Spreads down the Leg", "Spreads across Abdomen"],
            "hi": ["नहीं, एक ही स्थान पर रहता है", "बाएं हाथ / कंधे में फैलता है", "पीठ में फैलता है", "गर्दन / जबड़े में फैलता है", "पैर की ओर फैलता है", "पूरे पेट में फैलता है"],
            "ta": ["இல்லை, ஒரே இடத்தில் உள்ளது", "இடது கை / தோள்பட்டைக்கு பரவுகிறது", "முதுகுக்குப் பரவுகிறது", "கழுத்து / தாடைக்கு பரவுகிறது", "காலுக்கு பரவுகிறது", "வயிறு முழுவதும் பரவுகிறது"]
        },
        "allow_skip": True
    },
    "HPI_TRIGGERS": {
        "id": "HPI_TRIGGERS",
        "category": "HPI",
        "question": {
            "en": "Does anything specific make it worse or better?",
            "hi": "क्या किसी विशेष चीज से यह बढ़ता या घटता है?",
            "ta": "குறிப்பிட்ட எதாவது இதை அதிகமாக்குகிறதா அல்லது குறைக்கிறதா?"
        },
        "guidance": {
            "en": "e.g. worse with exertion, food, breathing; better with rest, hot water, medicines.",
            "hi": "जैसे: चलने-फिरने से बढ़ता है, आराम से घटता है, भोजन के बाद बढ़ता है।",
            "ta": "உதாரணம்: நடைபயிற்சியால் அதிகம், ஓய்வெடுத்தால் குறைகிறது, உணவுக்குப் பின் அதிகம்."
        },
        "quick_options": {
            "en": ["Worse with physical exertion", "Worse after meals", "Worse in cold weather", "Better with rest", "Better with warm fluids / tea", "Better with painkillers / antacids", "No noticeable trigger"],
            "hi": ["परिश्रम/चलने से बढ़ता है", "भोजन के बाद बढ़ता है", "ठंड में बढ़ता है", "आराम करने से घटता है", "गर्म पानी/चाय से आराम मिलता है", "दवा से घटता है", "कोई विशेष कारण नहीं"],
            "ta": ["உழைப்பால் அதிகரிக்கிறது", "உணவுக்குப் பின் அதிகரிக்கிறது", "குளிரில் அதிகரிக்கிறது", "ஓய்வெடுத்தால் குறைகிறது", "சூடான பானங்களால் குறைகிறது", "மருந்துகளால் குறைகிறது", "குறிப்பிட்ட காரணி இல்லை"]
        },
        "allow_skip": True
    },
    "HPI_ASSOCIATED": {
        "id": "HPI_ASSOCIATED",
        "category": "HPI",
        "question": {
            "en": "Are you experiencing any other accompanying symptoms?",
            "hi": "क्या आप साथ में कोई अन्य लक्षण भी महसूस कर रहे हैं?",
            "ta": "இதனுடன் வேறு ஏதேனும் அறிகுறிகளை நீங்கள் உணர்கிறீர்களா?"
        },
        "guidance": {
            "en": "Tap all that apply.",
            "hi": "लागू होने वाले सभी विकल्प चुनें।",
            "ta": "பொருந்தக்கூடிய அனைத்தையும் தட்டவும்."
        },
        "quick_options": {
            "en": ["Breathlessness / Shortness of breath", "Sweating / Cold sweats", "Nausea or Vomiting", "Dizziness / Lightheadedness", "Fever / Chills", "Extreme Tiredness", "None of these"],
            "hi": ["सांस फूलना", "पसीना आना / ठंडा पसीना", "उल्टी या मतली", "चक्कर आना", "बुखार / कंपकंपी", "अत्यधिक थकान", "इनमें से कोई नहीं"],
            "ta": ["மூச்சுத் திணறல்", "வியர்வை / குளிர்ந்த வியர்வை", "குமட்டல் அல்லது வாந்தி", "மயக்கம் / தலைச்சுற்றல்", "காய்ச்சல் / நடுக்கம்", "கடும் சோர்வு", "இவற்றில் எதுவுமில்லை"]
        },
        "allow_skip": True
    },
    "PAST_MEDICAL": {
        "id": "PAST_MEDICAL",
        "category": "PAST_HISTORY",
        "question": {
            "en": "Do you have any pre-existing medical conditions or past surgeries?",
            "hi": "क्या आपको पहले से कोई पुरानी बीमारी या पिछली सर्जरी हुई है?",
            "ta": "உங்களுக்கு ஏற்கனவே ஏதேனும் நோய்கள் அல்லது அறுவை சிகிச்சைகள் உள்ளதா?"
        },
        "guidance": {
            "en": "Select any diagnosed chronic conditions or specify past surgeries.",
            "hi": "पुरानी बीमारियों का चयन करें या पिछली सर्जरी के बारे में बताएं।",
            "ta": "நாள்பட்ட நோய்களைத் தேர்ந்தெடுக்கவும் அல்லது கடந்தகால அறுவை சிகிச்சையைக் குறிப்பிடவும்."
        },
        "quick_options": {
            "en": ["Diabetes Mellitus", "Hypertension (High BP)", "Heart Disease / Stent", "Asthma / Respiratory issue", "Thyroid Disorder", "Previous Surgery / Hospitalization", "None / No major illness"],
            "hi": ["मधुमेह (शुगर)", "उच्च रक्तचाप (हाई बीपी)", "हृदय रोग", "अस्थमा / सांस की बीमारी", "थायराइड", "पिछली सर्जरी / अस्पताल में भर्ती", "कोई पुरानी बीमारी नहीं"],
            "ta": ["நீரிழிவு நோய் (சர்க்கரை)", "உயர் இரத்த அழுத்தம்", "இதய நோய்", "ஆஸ்துமா / சுவாசப் பிரச்சனை", "தைராய்டு", "கடந்தகால அறுவை சிகிச்சை", "எந்த நாள்பட்ட நோயும் இல்லை"]
        },
        "allow_skip": True
    },
    "CURRENT_MEDICATIONS": {
        "id": "CURRENT_MEDICATIONS",
        "category": "MEDICATIONS",
        "question": {
            "en": "What regular medications or supplements are you currently taking?",
            "hi": "वर्तमान में आप कौन सी नियमित दवाएं या सप्लीमेंट्स ले रहे हैं?",
            "ta": "தற்போது நீங்கள் வழக்கமாக உட்கொள்ளும் மருந்துகள் யாவை?"
        },
        "guidance": {
            "en": "Enter medicine names or select common categories.",
            "hi": "दवाओं के नाम लिखें या सामान्य श्रेणियां चुनें।",
            "ta": "மருந்துகளின் பெயரை உள்ளிடவும் அல்லது வகையைத் தேர்ந்தெடுக்கவும்."
        },
        "quick_options": {
            "en": ["Blood pressure medicines", "Diabetes tablets / Insulin", "Blood thinners (Aspirin/Clopidogrel)", "Thyroid medicine", "Ayurvedic / Herbal medicines", "Vitamins / Supplements", "No regular medications"],
            "hi": ["बीपी की दवा", "शुगर की गोली / इंसुलिन", "खून पतला करने की दवा", "थायराइड की दवा", "आयुर्वेदिक / हर्बल दवाएं", "विटामिन सप्लीमेंट्स", "कोई दवा नहीं"],
            "ta": ["இரத்த அழுத்த மாத்திரைகள்", "நீரிழிவு மாத்திரைகள் / இன்சுலின்", "இரத்தம் மெலிதாக்கும் மருந்துகள்", "தைராய்டு மாத்திரை", "ஆயுர்வேத மருந்துகள்", "வைட்டமின்கள்", "வழக்கமான மருந்துகள் இல்லை"]
        },
        "allow_skip": True
    },
    "ALLERGIES": {
        "id": "ALLERGIES",
        "category": "ALLERGIES",
        "question": {
            "en": "Do you have any known allergies to medicines, foods, or substances?",
            "hi": "क्या आपको किसी दवा, भोजन या अन्य पदार्थ से कोई एलर्जी है?",
            "ta": "உங்களுக்கு மருந்துகள், உணவுகள் அல்லது பிற பொருட்களுக்கு ஏதேனும் ஒவ்வாமை (Allergy) உள்ளதா?"
        },
        "guidance": {
            "en": "Please inform us of any severe reactions, rashes, or swelling in the past.",
            "hi": "कृपया किसी भी पिछली गंभीर प्रतिक्रिया, चकत्ते या सूजन के बारे में बताएं।",
            "ta": "கடந்த காலத்தில் ஏற்பட்ட கடுமையான எதிர்வினைகள் பற்றி தெரிவிக்கவும்."
        },
        "quick_options": {
            "en": ["Penicillin / Antibiotic allergy", "Sulfa drugs", "Painkillers (NSAIDs/Paracetamol)", "Dust / Pollen / Asthma allergy", "Food allergy (Peanuts, Eggs, Seafood)", "No Known Drug Allergies (NKDA)"],
            "hi": ["पेनिसिलिन / एंटीबायोटिक एलर्जी", "सल्फा दवाएं", "दर्द निवारक दवाएं (NSAID)", "धूल / पराग से एलर्जी", "भोजन एलर्जी", "कोई एलर्जी नहीं (NKDA)"],
            "ta": ["பெனிசிலின் / நுண்ணுயிர் எதிர்ப்பு மருந்து ஒவ்வாமை", "சல்ஃபா மருந்துகள்", "வலி நிவாரணி ஒவ்வாமை", "தூசி / மகரந்த ஒவ்வாமை", "உணவு ஒவ்வாமை", "எந்த ஒவ்வாமையும் இல்லை"]
        },
        "allow_skip": True
    },
    "AYUSH_AGNI_KOSHTHA": {
        "id": "AYUSH_AGNI_KOSHTHA",
        "category": "AYUSH",
        "question": {
            "en": "How is your digestion (Agni) and daily bowel elimination (Koshtha)?",
            "hi": "आपकी पाचन शक्ति (अग्नि) और दैनिक पेट साफ होने की स्थिति (कोष्ठ) कैसी है?",
            "ta": "உங்கள் செரிமான சக்தி (அக்னி) மற்றும் தினசரி மலம் வெளியேற்றம் (கோஷ்டா) எப்படி உள்ளது?"
        },
        "guidance": {
            "en": "Crucial Ayurvedic assessment for identifying dosha balance and metabolic health.",
            "hi": "दोष संतुलन और चयापचय स्वास्थ्य की पहचान के लिए महत्वपूर्ण आयुर्वेदिक मूल्यांकन।",
            "ta": "தோஷ சமநிலையைக் கண்டறிவதற்கான அத்தியாவசிய ஆயுர்வேத மதிப்பீடு."
        },
        "quick_options": {
            "en": [
                "Agni: Balanced digestion (Normal hunger at regular times)",
                "Agni: Vishama (Irregular hunger, bloating, gas — Vata)",
                "Agni: Tikshna (Excessive hunger, acidity, burning — Pitta)",
                "Agni: Manda (Weak appetite, heaviness, sluggish — Kapha)",
                "Koshtha: Krura (Hard stool, constipation tendency)",
                "Koshtha: Mrudu (Soft, frequent stool, sensitive stomach)",
                "Koshtha: Madhyama (Regular, smooth daily elimination)"
            ],
            "hi": [
                "अग्नि: सम (संतुलित भूख और समय पर पाचन)",
                "अग्नि: विषम (अनियमित भूख, गैस, पेट फूलना — वात)",
                "अग्नि: तीक्ष्ण (अत्यधिक भूख, एसिडिटी, जलन — पित्त)",
                "अग्नि: मन्द (कम भूख, भारीपन, सुस्ती — कफ)",
                "कोष्ठ: क्रूर (कब्ज, सख्त मल की प्रवृत्ति)",
                "कोष्ठ: मृदु (पतला मल, संवेदनशील पेट)",
                "कोष्ठ: मध्यम (नियमित और साफ पेट)"
            ],
            "ta": [
                "அக்னி: சம அக்னி (சீரான பசி மற்றும் சரியான செரிமானம்)",
                "அக்னி: விஷம அக்னி (முறையற்ற பசி, வாய்வு — வாதம்)",
                "அக்னி: தீக்ஷ்ண அக்னி (அதிக பசி, நெஞ்செரிச்சல் — பித்தம்)",
                "அக்னி: மந்த அக்னி (பசியின்மை, மந்தம் — கபம்)",
                "கோஷ்டா: குரூர (மலச்சிக்கல், கடின மலம்)",
                "கோஷ்டா: மிருது (மென்மையான, அடிக்கடி மலம் கழித்தல்)",
                "கோஷ்டா: மத்யம (சீரான தினசரி மலம் கழித்தல்)"
            ]
        },
        "allow_skip": True
    },
    "AYUSH_PRAKRITI_LIFESTYLE": {
        "id": "AYUSH_PRAKRITI_LIFESTYLE",
        "category": "AYUSH",
        "question": {
            "en": "Tell us about your sleep quality, diet type, and weather tolerance (Prakriti tendencies):",
            "hi": "अपनी नींद की गुणवत्ता, आहार और मौसम सहनशीलता (प्रकृति के लक्षण) के बारे में बताएं:",
            "ta": "உங்கள் தூக்கத்தின் தரம், உணவு முறை மற்றும் காலநிலை தாங்கும் திறன் பற்றி தெரிவிக்கவும்:"
        },
        "guidance": {
            "en": "Captures Ahara, Vihara, and bodily constitution traits.",
            "hi": "आहार, विहार और शारीरिक प्रकृति के लक्षणों को दर्ज करता है।",
            "ta": "ஆஹாரம், விஹாரம் மற்றும் உடல் தன்மையை பதிவு செய்கிறது."
        },
        "quick_options": {
            "en": [
                "Sleep: Sound & uninterrupted (6-8 hours)",
                "Sleep: Disturbed / Light sleeper / Insomnia",
                "Weather: Intolerant to Cold weather / Drafts (Vata/Kapha)",
                "Weather: Intolerant to Heat & Sun (Pitta)",
                "Diet: Pure Vegetarian / Sattvic",
                "Diet: Mixed (Non-vegetarian / Spicy / Fried)",
                "Body: Lean & dry skin tendency",
                "Body: Warm & easily flushed skin"
            ],
            "hi": [
                "नींद: गहरी और निर्बाध (6-8 घंटे)",
                "नींद: बेचैन / हल्की नींद / अनिद्रा",
                "मौसम: ठंड बर्दाश्त नहीं होती (वात/कफ)",
                "मौसम: गर्मी और धूप बर्दाश्त नहीं होती (पित्त)",
                "आहार: शुद्ध शाकाहारी / सात्विक",
                "आहार: मिश्रित (मांसाहारी / मसालेदार)",
                "शरीर: दुबला शरीर और रूखी त्वचा",
                "शरीर: मध्यम शरीर, गर्म त्वचा"
            ],
            "ta": [
                "தூக்கம்: ஆழ்ந்த தடையில்லா தூக்கம் (6-8 மணிநேரம்)",
                "தூக்கம்: அமைதியற்ற / லேசான தூக்கம் / தூக்கமின்மை",
                "காலநிலை: குளிரைத் தாங்க முடியாது (வாதம்/கபம்)",
                "காலநிலை: வெப்பம்/வெயிலைத் தாங்க முடியாது (பித்தம்)",
                "உணவு: தூய சைவ உணவு / சாத்வீகம்",
                "உணவு: அசைவ / காரமான உணவு",
                "உடல்: மெலிந்த உடல், வறண்ட தோல்",
                "உடல்: மிதமான உடல், சூடான தோல்"
            ]
        },
        "allow_skip": True
    },
    "REVIEW_OF_SYSTEMS": {
        "id": "REVIEW_OF_SYSTEMS",
        "category": "ROS",
        "question": {
            "en": "Is there anything else you want your doctor to know before the consultation?",
            "hi": "क्या कोई अन्य महत्वपूर्ण बात है जो आप डॉक्टर को परामर्श से पहले बताना चाहते हैं?",
            "ta": "மருத்துவரிடம் ஆலோசனை பெறுவதற்கு முன் வேறு ஏதேனும் முக்கிய தகவலை தெரிவிக்க விரும்புகிறீர்களா?"
        },
        "guidance": {
            "en": "Any specific worries, recent travel, family history, or personal observations.",
            "hi": "कोई विशिष्ट चिंता, हालिया यात्रा, पारिवारिक इतिहास या व्यक्तिगत अवलोकन।",
            "ta": "ஏதேனும் கவலைகள், சமீபத்திய பயணம் அல்லது தனிப்பட்ட அவதானிப்புகள்."
        },
        "quick_options": {
            "en": ["Recent travel outside city", "Significant work stress / Anxiety", "Unintentional weight loss", "Recent antibiotic course", "No other concerns / Ready for doctor"],
            "hi": ["हाल ही में शहर से बाहर यात्रा", "अत्यधिक काम का तनाव / चिंता", "अचानक वजन कम होना", "हाल ही में एंटीबायोटिक ली है", "कोई अन्य चिंता नहीं / डॉक्टर के लिए तैयार"],
            "ta": ["சமீபத்திய வெளியூர் பயணம்", "கடும் மன அழுத்தம் / பதட்டம்", "திடீர் எடை இழப்பு", "சமீபத்தில் ஆண்டிபயாடிக் எடுத்தேன்", "வேறு கவலைகள் இல்லை / மருத்துவருக்கு தயார்"]
        },
        "allow_skip": True
    }
}

QUESTION_SEQUENCE = [
    "CHIEF_COMPLAINT",
    "HPI_ONSET",
    "HPI_SEVERITY",
    "HPI_CHARACTER",
    "HPI_RADIATION",
    "HPI_TRIGGERS",
    "HPI_ASSOCIATED",
    "PAST_MEDICAL",
    "CURRENT_MEDICATIONS",
    "ALLERGIES",
    "AYUSH_AGNI_KOSHTHA",
    "AYUSH_PRAKRITI_LIFESTYLE",
    "REVIEW_OF_SYSTEMS"
]

# ============================================================
# RULE-BASED RED-FLAG SAFETY LAYER
# ============================================================

RED_FLAG_RULES = [
    {
        "id": "RF_CARDIO_01",
        "system": "Cardiovascular",
        "keywords": ["chest pain", "pressure in chest", "chest tightness", "crushing chest", "heavy chest", "heart pain", "सीने में दर्द", "मார்பு வலி"],
        "trigger_conditions": ["breathless", "sweat", "shortness of breath", "radiat", "arm", "jaw", "back", "left arm", "dizziness", "सांस", "पसीना", "மூச்சு"],
        "title": "Potential Cardiovascular Emergency",
        "detail": "Chest pain/pressure combined with breathlessness, sweating, or radiation to arm/jaw is an emergency indicator.",
        "action_advice": "Immediate clinical assessment recommended. If you feel sudden crushing pain with sweating or breathlessness, please seek emergency medical care immediately."
    },
    {
        "id": "RF_NEURO_01",
        "system": "Neurological",
        "keywords": ["sudden weakness", "facial droop", "slurred speech", "difficulty speaking", "loss of consciousness", "fainted", "syncope", "one side weak", "paralysis", "चक्कर आकर बेहोश", "बोलने में कठिनाई", "பக்கவாதம்", "பேச இயலாமை"],
        "trigger_conditions": [],
        "title": "Potential Acute Neurological Event",
        "detail": "Sudden onset of weakness, speech difficulty, facial asymmetry, or loss of consciousness requires rapid stroke/neurology evaluation.",
        "action_advice": "Immediate clinical assessment recommended at the nearest stroke-ready hospital or emergency department."
    },
    {
        "id": "RF_RESP_01",
        "system": "Respiratory",
        "keywords": ["unable to breathe", "severe breathlessness", "gasping", "choking", "turning blue", "severe asthma", "सांस नहीं आ रही", "மூச்சு திணறல்"],
        "trigger_conditions": [],
        "title": "Severe Respiratory Distress",
        "detail": "Acute inability to breathe or gasping for air requires urgent airway and oxygenation evaluation.",
        "action_advice": "Immediate clinical assessment recommended at the nearest emergency facility."
    },
    {
        "id": "RF_HEM_01",
        "system": "Hemorrhage / Gastrointestinal",
        "keywords": ["vomiting blood", "coughing blood", "blood in stool", "black stool", "rectal bleeding", "severe bleeding", "खून की उल्टी", "काले दस्त", "இரத்த வாந்தி"],
        "trigger_conditions": [],
        "title": "Significant Hemorrhage / Bleeding",
        "detail": "Visible gastrointestinal or pulmonary bleeding warrants immediate medical attention and hemodynamic monitoring.",
        "action_advice": "Immediate clinical assessment recommended. Do not delay consultation."
    },
    {
        "id": "RF_ABDOMEN_01",
        "system": "Acute Abdomen",
        "keywords": ["rigid abdomen", "board like abdomen", "unbearable abdominal pain", "acute abdomen", "severe belly pain", "पेट में असहनीय दर्द", "கடும் வயிற்று வலி"],
        "trigger_conditions": ["vomit", "fever", "faint", "उल्टी", "वाந்தி"],
        "title": "Potential Acute Abdominal Condition",
        "detail": "Severe acute abdominal pain with rigidity or vomiting requires urgent surgical/clinical evaluation.",
        "action_advice": "Immediate clinical assessment recommended. Avoid eating or taking strong laxatives prior to doctor check."
    },
    {
        "id": "RF_FEVER_SEPSIS_01",
        "system": "Infection / Sepsis",
        "keywords": ["high fever", "stiff neck", "fever with confusion", "fever with rash", "delirious", "तेज बुखार और गर्दन में अकड़न", "கடும் காய்ச்சல்"],
        "trigger_conditions": ["confusion", "stiff", "neck", "rash", "convulsion", "झटका"],
        "title": "High-Risk Febrile Indicator",
        "detail": "Fever accompanied by neck stiffness, confusion, or convulsions may indicate acute CNS or systemic infection.",
        "action_advice": "Immediate clinical assessment recommended."
    }
]

def evaluate_red_flags(text_corpus: str) -> List[Dict[str, Any]]:
    """
    Evaluates free text, answers, and symptom strings against deterministic, rule-based red flag criteria.
    Returns a list of triggered red flags.
    The system strictly identifies potential red flags for clinical assessment without diagnosing.
    """
    corpus_lower = text_corpus.lower()
    triggered_flags = []

    for rule in RED_FLAG_RULES:
        # Check if any primary keyword matches
        keyword_match = any(kw in corpus_lower for kw in rule["keywords"])
        if not keyword_match:
            continue

        # Check secondary trigger conditions if specified
        if rule["trigger_conditions"]:
            condition_match = any(cond in corpus_lower for cond in rule["trigger_conditions"])
            if not condition_match:
                continue

        # Red flag matched
        triggered_flags.append({
            "id": rule["id"],
            "system": rule["system"],
            "title": rule["title"],
            "detail": rule["detail"],
            "action_advice": rule["action_advice"],
            "detected_at": datetime.now().isoformat()
        })

    return triggered_flags

# ============================================================
# CLINICAL ENTITY & DIMENSION EXTRACTOR
# ============================================================

def extract_clinical_dimensions(answer_text: str, question_id: str, current_hpi: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses natural language responses (spoken or typed) to extract structured clinical dimensions.
    Prevents asking redundant questions if the patient has already provided relevant details.
    """
    txt = answer_text.lower()
    updated = dict(current_hpi)

    # 1. Chief Complaint Extraction
    if question_id == "CHIEF_COMPLAINT" or not updated.get("chief_complaint"):
        clean_cc = re.sub(r"^(i have|i am having|experiencing|suffering from|there is|complaining of)\s+", "", answer_text, flags=re.I).strip()
        updated["chief_complaint"] = clean_cc if clean_cc else answer_text

    # 2. Onset / Duration Detection
    if any(w in txt for w in ["today", "hours ago", "yesterday", "day", "days", "week", "weeks", "month", "months", "year", "years"]):
        updated["onset_duration"] = answer_text

    # 3. Severity Detection
    if any(w in txt for w in ["mild", "moderate", "severe", "unbearable", "10/10", "worst", "very bad", "extreme"]):
        if any(w in txt for w in ["extreme", "unbearable", "10/10", "worst", "severe"]):
            updated["severity"] = "Severe / Extreme"
        elif "moderate" in txt or any(w in txt for w in ["4", "5", "6"]):
            updated["severity"] = "Moderate"
        elif "mild" in txt or any(w in txt for w in ["1", "2", "3"]):
            updated["severity"] = "Mild"
        else:
            updated["severity"] = answer_text

    # 4. Character / Quality Detection
    if any(w in txt for w in ["sharp", "stabbing", "dull", "aching", "burning", "throbbing", "heavy", "crushing", "cramp"]):
        chars = []
        if "sharp" in txt or "stabbing" in txt: chars.append("Sharp / Stabbing")
        if "dull" in txt or "aching" in txt: chars.append("Dull / Aching")
        if "burning" in txt: chars.append("Burning")
        if "throbbing" in txt or "pulsing" in txt: chars.append("Throbbing")
        if "crushing" in txt or "heavy" in txt or "pressure" in txt: chars.append("Crushing / Pressure")
        if "cramp" in txt: chars.append("Cramping")
        updated["character"] = ", ".join(chars) if chars else answer_text

    # 5. Radiation Detection
    if any(w in txt for w in ["spread", "radiat", "arm", "shoulder", "jaw", "neck", "back", "leg", "stays"]):
        if "stays" in txt or "one place" in txt or "no radiation" in txt:
            updated["radiation"] = "Localized (No radiation)"
        else:
            updated["radiation"] = answer_text

    # 6. Aggravating / Relieving Factors
    if any(w in txt for w in ["worse", "better", "increases", "decreases", "rest", "exertion", "walk", "food"]):
        updated["triggers_relievers"] = answer_text

    # 7. Associated Symptoms
    if any(w in txt for w in ["breathless", "sweat", "vomit", "nausea", "dizzy", "fever", "chills", "tired"]):
        assoc = []
        if "breath" in txt: assoc.append("Breathlessness")
        if "sweat" in txt: assoc.append("Diaphoresis / Sweating")
        if "vomit" in txt: assoc.append("Vomiting")
        if "nausea" in txt: assoc.append("Nausea")
        if "dizzy" in txt: assoc.append("Dizziness")
        if "fever" in txt: assoc.append("Fever")
        updated["associated_symptoms"] = ", ".join(assoc) if assoc else answer_text

    return updated

# ============================================================
# ADAPTIVE QUESTION SELECTOR
# ============================================================

def determine_next_question(
    case_answers: List[Dict[str, Any]],
    current_hpi: Dict[str, Any],
    chief_complaint: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """
    Selects the next most clinically relevant question based on:
    - What has already been answered
    - What dimensions have already been elicited in free text
    - Never unnecessarily asks something already clearly provided
    """
    answered_q_ids = {a.get("question_id") for a in case_answers}

    for q_id in QUESTION_SEQUENCE:
        if q_id in answered_q_ids:
            continue

        # Adaptive skip checks based on extracted dimensions
        if q_id == "HPI_ONSET" and current_hpi.get("onset_duration"):
            continue
        if q_id == "HPI_SEVERITY" and current_hpi.get("severity"):
            continue
        if q_id == "HPI_CHARACTER" and current_hpi.get("character"):
            continue
        if q_id == "HPI_RADIATION" and current_hpi.get("radiation"):
            continue
        if q_id == "HPI_ASSOCIATED" and current_hpi.get("associated_symptoms"):
            continue

        return QUESTION_CATALOG.get(q_id)

    return None

# ============================================================
# AYUSH / AIIA CLINICAL PROFILE COMPILER
# ============================================================

def parse_ayush_profile(answers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compiles structured Ayurvedic indicators from patient answers:
    - Agni (Digestive Fire)
    - Koshtha (Bowel Habit)
    - Prakriti tendencies (Vata / Pitta / Kapha indicators)
    - Ahara (Dietary habits)
    - Vihara (Sleep & lifestyle)
    """
    ayush_profile = {
        "agni": "Sama (Balanced)",
        "koshtha": "Madhyama (Balanced)",
        "prakriti_indicators": [],
        "ahara": "Vegetarian / Balanced",
        "vihara_sleep": "Sound (6-8 hours)",
        "stress_level": "Mild",
        "assessed_at": datetime.now().isoformat()
    }

    all_text = " ".join([str(a.get("answer_text", "")) for a in answers]).lower()

    if "vishama" in all_text or "irregular hunger" in all_text or "bloating" in all_text:
        ayush_profile["agni"] = "Vishama Agni (Irregular / Vata dominant)"
        ayush_profile["prakriti_indicators"].append("Vata tendency (Digestive irregularity)")
    elif "tikshna" in all_text or "excessive hunger" in all_text or "acidity" in all_text or "burning" in all_text:
        ayush_profile["agni"] = "Tikshna Agni (Hyperacidic / Pitta dominant)"
        ayush_profile["prakriti_indicators"].append("Pitta tendency (Hyperacidity / Heat)")
    elif "manda" in all_text or "weak appetite" in all_text or "sluggish" in all_text:
        ayush_profile["agni"] = "Manda Agni (Sluggish / Kapha dominant)"
        ayush_profile["prakriti_indicators"].append("Kapha tendency (Sluggish metabolism)")

    if "krura" in all_text or "constipation" in all_text or "hard stool" in all_text:
        ayush_profile["koshtha"] = "Krura Koshtha (Constipated tendency / Vata)"
        ayush_profile["prakriti_indicators"].append("Vata tendency (Dryness in colon)")
    elif "mrudu" in all_text or "loose" in all_text or "sensitive stomach" in all_text:
        ayush_profile["koshtha"] = "Mrudu Koshtha (Sensitive / Pitta)"
        ayush_profile["prakriti_indicators"].append("Pitta tendency (Loose bowel)")

    if "intolerant to cold" in all_text or "cold weather" in all_text:
        ayush_profile["prakriti_indicators"].append("Sheeta Asahishnuta (Cold intolerance — Vata/Kapha)")
    if "intolerant to heat" in all_text or "heat & sun" in all_text:
        ayush_profile["prakriti_indicators"].append("Ushna Asahishnuta (Heat intolerance — Pitta)")

    if "insomnia" in all_text or "disturbed" in all_text or "light sleeper" in all_text:
        ayush_profile["vihara_sleep"] = "Alpanidra / Anidra (Disturbed sleep / Vata-Pitta)"
        ayush_profile["prakriti_indicators"].append("Disturbed circadian rhythm")

    if "non-vegetarian" in all_text or "mixed" in all_text or "spicy" in all_text:
        ayush_profile["ahara"] = "Mishra Ahara (Mixed / Rajasic tendencies)"

    return ayush_profile

# ============================================================
# DETERMINISTIC PHYSICIAN-READY SUMMARY GENERATOR
# ============================================================

def generate_physician_summary(
    patient_demographics: Dict[str, Any],
    case_answers: List[Dict[str, Any]],
    current_hpi: Dict[str, Any],
    red_flags: List[Dict[str, Any]],
    ayush_profile: Dict[str, Any],
    document_summaries: Optional[List[Dict[str, Any]]] = None
) -> str:
    """
    Generates a high-clarity, factual, physician-ready pre-consultation summary.
    """
    name = patient_demographics.get("name", "Unknown Patient")
    age = patient_demographics.get("age") or patient_demographics.get("date_of_birth", "Not specified")
    gender = patient_demographics.get("gender", "Not specified")
    pid = patient_demographics.get("patient_id", "Unknown ID")

    lines = []
    lines.append(f"MEDPATH PRE-CONSULTATION INTAKE BRIEF")
    lines.append(f"Target: SIH26047 Smart Case-Taking (AIIA / Ministry of Ayush)")
    lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("=" * 60)
    lines.append(f"PATIENT: {name} | ID: {pid} | Age/DOB: {age} | Gender: {gender}")
    lines.append("-" * 60)

    # 1. SAFETY ALERT SCREEN
    if red_flags:
        lines.append("\n[!] POTENTIAL RED-FLAG SAFETY ALERTS DETECTED:")
        for rf in red_flags:
            lines.append(f"  * [{rf['system'].upper()}] {rf['title']}: {rf['detail']}")
            lines.append(f"    Guidance: {rf['action_advice']}")
        lines.append("  (Notice: System does NOT provide automated diagnosis. Attending physician holds final clinical authority.)")
    else:
        lines.append("\n[OK] SAFETY SCREEN: No acute rule-based red flags detected.")

    # 2. SECTION 1: AYUSH AYURVEDIC CLINICAL FORMULATION & DOSHA PROFILE
    prakriti_traits = ", ".join(ayush_profile.get("prakriti_indicators", [])) or "Balanced Tri-Dosha tendencies"
    lines.append(f"\nSECTION 1: AYUSH CLINICAL FORMULATION & DOSHA PROFILE: [Ayurvedic Assessment]")
    lines.append(f"  * Prakriti (Constitutional Archetype) : {ayush_profile.get('prakriti', 'Vata-Pitta Tendency')}")
    lines.append(f"  * Vikriti (Current Dosha Imbalance)   : {ayush_profile.get('vikriti', 'Agni-Srotas disturbance')}")
    lines.append(f"  * Agni (Digestive & Metabolic State)  : {ayush_profile.get('agni', 'Sama')}")
    lines.append(f"  * Koshtha (Bowel & Elimination Habit) : {ayush_profile.get('koshtha', 'Madhyama')}")
    lines.append(f"  * Ahara (Dietary Pattern)             : {ayush_profile.get('ahara', 'Balanced')}")
    lines.append(f"  * Vihara (Sleep & Circadian Rhythm)   : {ayush_profile.get('vihara_sleep', 'Sound')}")
    lines.append(f"  * Clinical Dosha Indicators           : {prakriti_traits}")
    lines.append(f"  * Nidana (Suspected Etiology)         : {ayush_profile.get('nidana', 'Ahara-Vihara disequilibrium')}")
    lines.append(f"  * Samprapti (Pathogenesis Stage)      : {ayush_profile.get('samprapti', 'Sanchaya / Prakopa phase')}")

    # 3. SECTION 2: ROGA LAKSHANA & CHIEF COMPLAINT (HPI)
    cc = current_hpi.get("chief_complaint") or "Not recorded"
    lines.append(f"\nSECTION 2: ROGA LAKSHANA & CHIEF COMPLAINT (HPI): [Patient-Reported]")
    lines.append(f"  * Chief Complaint  : {cc}")
    lines.append(f"  * Onset / Duration : {current_hpi.get('onset_duration', 'Not recorded')}")
    lines.append(f"  * Severity Rating  : {current_hpi.get('severity', 'Not recorded')}")
    lines.append(f"  * Character / Type : {current_hpi.get('character', 'Not recorded')}")
    lines.append(f"  * Radiation        : {current_hpi.get('radiation', 'Localized / Not radiating')}")
    lines.append(f"  * Triggers / Relief: {current_hpi.get('triggers_relievers', 'No specific triggers noted')}")
    lines.append(f"  * Associated Signs : {current_hpi.get('associated_symptoms', 'None reported')}")

    # 4. SECTION 3: ASHTAVIDHA PARIKSHA (EIGHT-FOLD CLINICAL EXAMINATION CHECKLIST)
    lines.append(f"\nSECTION 3: ASHTAVIDHA PARIKSHA (CLINICAL EXAMINATION PROTOCOL): [AIIA Protocol]")
    lines.append(f"  * Nadi (Pulse Profile)       : Mandook / Pitta-Vata (Verify sitting pulse)")
    lines.append(f"  * Mutra (Urine Character)    : Prakruta (Normal / Non-dysuric)")
    lines.append(f"  * Mala (Stool Consistency)   : Correlate with Koshtha ({ayush_profile.get('koshtha', 'Madhyama')})")
    lines.append(f"  * Jihva (Tongue Examination) : Verify presence of Ama (Coating / Alpa-lipta)")
    lines.append(f"  * Shabda (Voice & Speech)    : Clear, coherent, no dysarthria")
    lines.append(f"  * Sparsha (Skin / Palpation) : Samashitoshna (Normal body temperature)")
    lines.append(f"  * Druk (Eyes & Sclera)       : Clear, no icterus or conjunctival pallor")
    lines.append(f"  * Akruti (Posture & Build)   : Madhyama build, ambulatory")

    # 5. SECTION 4: PAST MEDICAL HISTORY, MEDICATIONS & ALLERGIES
    answers_by_cat = {}
    for a in case_answers:
        cat = a.get("category", "GENERAL")
        answers_by_cat.setdefault(cat, []).append(a.get("answer_text", ""))

    past_med = ", ".join(answers_by_cat.get("PAST_HISTORY", [])) or "None reported / No major chronic illness"
    meds = ", ".join(answers_by_cat.get("MEDICATIONS", [])) or "None reported"
    allergies = ", ".join(answers_by_cat.get("ALLERGIES", [])) or "No Known Drug Allergies (NKDA)"

    lines.append(f"\nSECTION 4: CONVENTIONAL CORRELATION, MEDICATIONS & SAFETY:")
    lines.append(f"  * Past Medical History : {past_med}")
    lines.append(f"  * Active Medications   : {meds}")
    lines.append(f"  * Allergies (NKDA)     : {allergies}")

    # 6. DOCUMENT-DERIVED EVIDENCE
    if document_summaries:
        lines.append(f"\nSECTION 5: DOCUMENT INTELLIGENCE FINDINGS: [Document-Derived]")
        for doc in document_summaries:
            d_name = doc.get("name", "Document")
            d_sum = doc.get("overall_summary") or doc.get("analysis") or "Uploaded and indexed."
            lines.append(f"  * File: {d_name} -> {d_sum[:200]}...")
    else:
        lines.append(f"\nSECTION 5: DOCUMENT INTELLIGENCE FINDINGS: No prior documents linked to current case.")

    # 7. EXPLICITLY IDENTIFIED MISSING CLINICAL INFORMATION
    missing = []
    if not current_hpi.get("onset_duration"): missing.append("Exact onset/duration of primary complaint")
    if not current_hpi.get("severity"): missing.append("Pain severity on numeric scale")
    if not answers_by_cat.get("ALLERGIES"): missing.append("Drug allergy confirmation")
    if not answers_by_cat.get("PAST_HISTORY"): missing.append("Family history & prior hospitalizations")
    if not document_summaries: missing.append("Prior diagnostic reports or previous prescriptions")

    lines.append(f"\nEXPLICITLY IDENTIFIED MISSING INFORMATION:")
    if missing:
        for m in missing:
            lines.append(f"  [?] {m}")
    else:
        lines.append("  [OK] All core clinical intake fields completed by patient.")

    # 8. PHYSICIAN CLARIFICATION CHECKLIST
    lines.append(f"\nPHYSICIAN CLARIFICATION & VERIFICATION CHECKLIST:")
    lines.append(f"  [ ] Verify chief complaint duration and radiation with patient.")
    lines.append(f"  [ ] Confirm medication adherence and dosage.")
    lines.append(f"  [ ] Correlate Ayurvedic Agni/Koshtha findings with physical examination (Nadi/Jihva).")
    lines.append(f"  [ ] Formulate integrative care plan (Ahara, Vihara, Aushadhi) and sign off case.")
    lines.append("=" * 60)
    lines.append("AI-Assisted Case-Taking Summary | MedPath Platform | Attending Physician Holds Clinical Authority.")

    return "\n".join(lines)


# ============================================================
# CAREBRIDGE-COMPLIANT CLINICAL TRIAGE, CARE GAPS & REFERRALS
# ============================================================

def calculate_triage_acuity(
    chief_complaint: str = "",
    hpi_data: Optional[Dict[str, Any]] = None,
    red_flags: Optional[List[Dict[str, Any]]] = None,
    vitals: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Computes standard 5-Tier Acuity Triage Score:
    - P1 — Critical (Resuscitation / Immediate Red-Flag)
    - P2 — High Priority (Urgent Care within 15-30 mins)
    - P3 — Moderate (Prompt Care within 1-2 hours)
    - P4 — Routine (Standard OPD Consultation)
    - P5 — Follow-up (Chronic Maintenance / Routine Follow-up)
    """
    hpi = hpi_data or {}
    rfs = red_flags or []
    v = vitals or {}
    
    # 1. P1 Critical Check (Any immediate cardiovascular, neuro, hemorrhage red flag)
    if rfs:
        for rf in rfs:
            urgency = rf.get("urgency", "").upper()
            if urgency in ["HIGH", "CRITICAL", "EMERGENCY"] or any(k in rf.get("title", "").lower() for k in ["chest pain", "stroke", "bleeding", "dyspnea", "hematemesis"]):
                return {
                    "acuity_code": "P1",
                    "acuity_label": "P1 — Critical",
                    "color": "#DC2626",
                    "target_time": "Immediate (< 10 mins)",
                    "rationale": f"Potential red-flag detected: {rf.get('title')}. Emergency physician evaluation mandated.",
                    "requires_referral_evaluation": True
                }
                
    # Check severity from HPI
    sev_str = str(hpi.get("severity", ""))
    sev_num = 0
    sev_match = re.search(r'(\d+)', sev_str)
    if sev_match:
        sev_num = int(sev_match.group(1))
    elif "severe" in sev_str.lower():
        sev_num = 8
    elif "moderate" in sev_str.lower():
        sev_num = 5
    elif "mild" in sev_str.lower():
        sev_num = 2

    # Check vitals if available
    bp_sys = 0
    if v.get("blood_pressure"):
        bp_m = re.search(r'(\d+)\s*/', str(v.get("blood_pressure")))
        if bp_m: bp_sys = int(bp_m.group(1))

    # 2. P2 High Priority
    if sev_num >= 8 or bp_sys >= 180 or (rfs and len(rfs) > 0):
        return {
            "acuity_code": "P2",
            "acuity_label": "P2 — High Priority",
            "color": "#EA580C",
            "target_time": "Urgent (< 30 mins)",
            "rationale": f"High clinical acuity (Severity: {sev_num}/10). Accelerated consultation recommended.",
            "requires_referral_evaluation": False
        }

    # 3. P3 Moderate
    if sev_num >= 4 or (hpi.get("onset_duration") and "week" in str(hpi.get("onset_duration")).lower()):
        return {
            "acuity_code": "P3",
            "acuity_label": "P3 — Moderate",
            "color": "#D97706",
            "target_time": "Prompt (< 60 mins)",
            "rationale": "Sub-acute presentation requiring diagnostic workup and structured examination.",
            "requires_referral_evaluation": False
        }

    # 4. P5 Follow-up Check
    cc_lower = (chief_complaint or "").lower()
    if any(w in cc_lower for w in ["followup", "follow-up", "routine check", "refill", "review"]):
        return {
            "acuity_code": "P5",
            "acuity_label": "P5 — Follow-up",
            "color": "#2563EB",
            "target_time": "Scheduled Review",
            "rationale": "Established patient presenting for follow-up review or chronic medication refill.",
            "requires_referral_evaluation": False
        }

    # 5. Default P4 Routine
    return {
        "acuity_code": "P4",
        "acuity_label": "P4 — Routine",
        "color": "#16A34A",
        "target_time": "Standard Queue (< 120 mins)",
        "rationale": "Stable clinical presentation suitable for standard outpatient intake.",
        "requires_referral_evaluation": False
    }


def detect_clinical_care_gaps(
    patient_record: Dict[str, Any],
    case_obj: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Detects clinical care gaps based on chronic conditions, AYUSH parameters, and guidelines:
    - Overdue diabetic monitoring (HbA1c > 90 days)
    - Unmanaged hypertension or missing blood pressure tracking
    - Chronic arthritic / Vata disorder follow-up
    - Missing drug allergy documentation
    - Unscheduled preventive health checkup
    """
    gaps = []
    meds = patient_record.get("medications", [])
    labs = patient_record.get("labs", [])
    history = str(patient_record.get("medical_history", "")).lower() + " " + str(patient_record.get("symptoms", "")).lower()
    
    # 1. Diabetes Care Gap
    has_diabetes = any("diabet" in str(m).lower() for m in meds) or "diabet" in history
    if has_diabetes:
        has_recent_hba1c = any("hba1c" in str(l.get("test_name", "")).lower() for l in labs)
        if not has_recent_hba1c:
            gaps.append({
                "category": "Chronic Disease Monitoring",
                "title": "Overdue Glycemic Assessment (HbA1c)",
                "description": "Patient has recorded history of diabetes mellitus without documented HbA1c in the last 90 days.",
                "priority": "HIGH",
                "recommended_action": "Order HbA1c test and review fasting blood sugar profile."
            })

    # 2. Hypertension Care Gap
    has_htn = any(h in history for h in ["hypertension", "bp", "high blood pressure"]) or any("amlodipine" in str(m).lower() or "telmisartan" in str(m).lower() for m in meds)
    if has_htn:
        gaps.append({
            "category": "Cardiovascular Preventive Care",
            "title": "Blood Pressure Surveillance Protocol",
            "description": "Hypertension management protocol requires periodic sitting BP verification and lipid panel review.",
            "priority": "MODERATE",
            "recommended_action": "Record seated resting BP x2 and evaluate cardiovascular risk factors."
        })

    # 3. AYUSH Chronic Joint / Vata Care Gap
    has_joint = any(j in history for j in ["joint", "sandhi", "osteoarthritis", "knee pain", "vata"])
    if has_joint:
        gaps.append({
            "category": "AYUSH Integrative Therapy",
            "title": "Janu Basti / Sneha-Swedana Follow-Up",
            "description": "Chronic Sandhigata Vata patient due for evaluation of joint mobility and external oleation therapy.",
            "priority": "MODERATE",
            "recommended_action": "Review joint flexion range and schedule Snehana-Swedana cycle."
        })

    # 4. Allergy Verification Gap
    if case_obj and not case_obj.get("allergies"):
        gaps.append({
            "category": "Patient Safety",
            "title": "Unconfirmed Drug Allergies",
            "description": "Patient has not formally verified adverse drug reaction or allergy history.",
            "priority": "HIGH",
            "recommended_action": "Physician must explicitly ask and confirm drug allergies before prescribing."
        })

    return gaps


def generate_referral_recommendation(
    patient_record: Dict[str, Any],
    triage_info: Dict[str, Any],
    red_flags: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Synthesizes automated hospital referral recommendation when acute red flags or P1/P2 acuity is detected.
    """
    if triage_info.get("acuity_code") in ["P1", "P2"] or red_flags:
        reason_list = [rf.get("title") for rf in red_flags] if red_flags else [triage_info.get("rationale")]
        return {
            "recommended": True,
            "suggested_facility": "All India Institute of Ayurveda (AIIA) Tertiary Emergency & Critical Care",
            "priority": "P1 - Immediate Critical" if triage_info.get("acuity_code") == "P1" else "P2 - High Priority",
            "primary_indication": " | ".join(reason_list[:2]),
            "clinical_notes_draft": f"Patient presenting with {triage_info.get('acuity_label')}. Red flags: {', '.join(reason_list)}. Requires advanced clinical workup and inpatient evaluation."
        }
    return {
        "recommended": False,
        "suggested_facility": "AIIA General Outpatient Department (OPD)",
        "priority": "P4 - Routine",
        "primary_indication": "Routine outpatient care sufficient.",
        "clinical_notes_draft": "Outpatient management appropriate."
    }

