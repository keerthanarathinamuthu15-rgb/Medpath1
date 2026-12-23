"""
MedPath — ElevenLabs voice engine.
Text-to-speech for reading questions/content aloud, and speech-to-text
for transcribing patient voice answers. Falls back gracefully (returns
None / empty string) if no API key is configured or the call fails, so
the rest of the app keeps working without voice.

Set your key as an environment variable before running Streamlit:
    export ELEVENLABS_API_KEY="sk_..."
or in .streamlit/secrets.toml:
    ELEVENLABS_API_KEY = "sk_..."
"""
import os
import requests
import streamlit as st

ELEVEN_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
ELEVEN_STT_URL = "https://api.elevenlabs.io/v1/speech-to-text"

# Premade voices supported on ElevenLabs free and paid tiers:
# "EXAVITQu4vr4xnSDxMaL" (Sarah - soft news / conversational)
# "JBFqnCBsd6RMkjVDRZzb" (George - warm storyteller)
# "Xb7hH8MSUJpSbSDYk0k2" (Alice - confident news)
DEFAULT_VOICE_ID = "EXAVITQu4vr4xnSDxMaL"
PREMADE_VOICES = ["EXAVITQu4vr4xnSDxMaL", "JBFqnCBsd6RMkjVDRZzb", "Xb7hH8MSUJpSbSDYk0k2"]

LANG_CODE_MAP = {"en": "en", "hi": "hi", "ta": "ta"}


def get_api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if key and key.strip():
        return key.strip()
    try:
        if hasattr(st, "secrets") and "ELEVENLABS_API_KEY" in st.secrets:
            s_key = st.secrets.get("ELEVENLABS_API_KEY", "")
            if s_key and str(s_key).strip():
                return str(s_key).strip()
    except Exception:
        pass
    # Optional .env check
    try:
        if os.path.exists(".env"):
            with open(".env", "r", encoding="utf-8") as env_file:
                for line in env_file:
                    if line.strip().startswith("ELEVENLABS_API_KEY="):
                        val = line.strip().split("=", 1)[1].strip(' "\'')
                        if val:
                            return val
    except Exception:
        pass
    return ""


def is_configured() -> bool:
    return bool(get_api_key() or get_openai_api_key())


def synthesize_speech(text: str, lang: str = "en", voice_id: str = DEFAULT_VOICE_ID) -> bytes:
    """Returns MP3 audio bytes for the given text, or b"" on failure."""
    api_key = get_api_key()
    if not api_key or not text or not text.strip():
        return b""
    clean_text = text.strip()[:2500]
    target_lang = LANG_CODE_MAP.get(lang, "en")
    
    voices_to_try = [voice_id]
    for v in PREMADE_VOICES:
        if v not in voices_to_try:
            voices_to_try.append(v)

    for vid in voices_to_try:
        try:
            payload = {
                "text": clean_text,
                "model_id": "eleven_multilingual_v2",
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75
                }
            }
            if target_lang != "en":
                payload["language_code"] = target_lang

            resp = requests.post(
                ELEVEN_TTS_URL.format(voice_id=vid) + "?output_format=mp3_44100_128",
                headers={"xi-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=25,
            )
            if resp.status_code == 200 and resp.content:
                return resp.content
            
            # Retry with simpler payload if language_code caused a 422
            if resp.status_code == 422 and "language_code" in payload:
                payload.pop("language_code", None)
                resp2 = requests.post(
                    ELEVEN_TTS_URL.format(voice_id=vid) + "?output_format=mp3_44100_128",
                    headers={"xi-api-key": api_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=25,
                )
                if resp2.status_code == 200 and resp2.content:
                    return resp2.content
        except Exception:
            continue
    return b""


def get_openai_api_key() -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if key and key.strip():
        return key.strip()
    try:
        if hasattr(st, "secrets") and "OPENAI_API_KEY" in st.secrets:
            s_key = st.secrets.get("OPENAI_API_KEY", "")
            if s_key and str(s_key).strip():
                return str(s_key).strip()
    except Exception:
        pass
    try:
        if os.path.exists(".env"):
            with open(".env", "r", encoding="utf-8") as env_file:
                for line in env_file:
                    if line.strip().startswith("OPENAI_API_KEY="):
                        val = line.strip().split("=", 1)[1].strip(' "\'')
                        if val:
                            return val
    except Exception:
        pass
    return ""


def transcribe_speech(audio_bytes: bytes, lang: str = "en") -> str:
    """
    Accurately transcribes recorded voice audio to text.
    Primary: OpenAI Whisper API (whisper-1) with clinical medical vocabulary prompting.
    Secondary: Google Speech Recognition / ElevenLabs STT.
    Preserves clinical meaning: symptoms, medications, dosages, durations, dates, English and Tamil/Hindi.
    """
    if not audio_bytes:
        return ""

    # 1. Primary: OpenAI Whisper STT (best accuracy for medical terms & multilingual Tamil/Hindi/English)
    openai_key = get_openai_api_key()
    if openai_key:
        try:
            import io
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            audio_file = io.BytesIO(audio_bytes)
            
            # Detect audio format from magic bytes for OpenAI Whisper
            ext = "wav"
            if audio_bytes.startswith(b"\x1aE\xdf\xa3"):
                ext = "webm"
            elif audio_bytes.startswith(b"OggS"):
                ext = "ogg"
            elif audio_bytes.startswith(b"RIFF"):
                ext = "wav"
            elif audio_bytes.startswith(b"ID3") or audio_bytes.startswith(b"\xff\xfb") or audio_bytes.startswith(b"\xff\xf3"):
                ext = "mp3"
            elif len(audio_bytes) > 8 and audio_bytes[4:8] == b"ftyp":
                ext = "m4a"

            audio_file.name = f"recording.{ext}"

            target_lang = LANG_CODE_MAP.get(lang, "en")
            clinical_prompt = (
                "Patient medical intake consultation: symptoms, medications, dosages, "
                "vital signs, clinical conditions, duration, dates, body parts, Tamil and English medical terms."
            )
            transcript_obj = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                prompt=clinical_prompt,
                language=target_lang if target_lang in ("en", "ta", "hi") else None,
                temperature=0.0
            )
            text = getattr(transcript_obj, "text", "") or ""
            if text and text.strip():
                return text.strip()
        except Exception as e:
            # Fallback smoothly without crashing
            pass

    # 2. Secondary: Google Web Speech Recognition (Free fallback)
    try:
        import speech_recognition as sr
        import io
        lang_map = {"en": "en-IN", "ta": "ta-IN", "hi": "hi-IN"}
        stt_lang = lang_map.get(lang, "en-IN")
        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio_data = recognizer.record(source)
        res = recognizer.recognize_google(audio_data, language=stt_lang)
        if res and res.strip():
            return res.strip()
    except Exception:
        pass

    # 3. Tertiary: ElevenLabs Speech-to-Text
    eleven_key = get_api_key()
    if eleven_key:
        try:
            resp = requests.post(
                ELEVEN_STT_URL,
                headers={"xi-api-key": eleven_key},
                files={"file": ("audio.wav", audio_bytes, "audio/wav")},
                data={"model_id": "scribe_v1", "language_code": LANG_CODE_MAP.get(lang, "en")},
                timeout=25,
            )
            if resp.status_code == 200:
                text = resp.json().get("text", "").strip()
                if text:
                    return text
        except Exception:
            pass

    return ""
