"""Validation helpers for narrowly scoped, conversational voice changes."""
from __future__ import annotations

from typing import Any

GEMINI_VOICES = {
    "kore": ("Kore", "female"),
    "aoede": ("Aoede", "female"),
    "charon": ("Charon", "male"),
    "puck": ("Puck", "male"),
    "fenrir": ("Fenrir", "male"),
}


def resolve_gemini_voice(requested: str = "", gender: str = "") -> tuple[str | None, str | None]:
    """Resolve only known Gemini Live names and supported gender preferences."""
    wanted = (requested or "").strip().casefold()
    preference = (gender or "").strip().casefold()
    if wanted in GEMINI_VOICES:
        return GEMINI_VOICES[wanted][0], None
    if wanted in ("female", "female voice", "a female voice", "woman", "woman's voice",
                  "girl", "பெண்", "ponnu", "ponnu voice"):
        preference, wanted = "female", ""
    elif wanted in ("male", "male voice", "a male voice", "man", "man's voice",
                    "boy", "ஆண்", "paiyan", "paiyan voice"):
        preference, wanted = "male", ""
    elif wanted:
        return None, "Gemini Live does not offer that voice. Available voices: Kore, Aoede, Charon, Puck, Fenrir."

    if preference in ("female", "woman", "பெண்", "ponnu"):
        return "Kore", None
    if preference in ("male", "man", "ஆண்", "paiyan"):
        return "Charon", None
    return None, "Please name a voice (Kore, Aoede, Charon, Puck, or Fenrir) or request a female or male voice."


def resolve_pipeline_voice(provider_id: str, tts: Any, requested: str = "",
                           gender: str = "") -> tuple[str | None, dict, str | None]:
    """Validate against the active provider without downloading or changing it.

    Returns (provider voice value, extra voice-related config, error). The
    providers currently expose names/IDs, but not reliable gender metadata, so
    gender-only requests are deliberately not guessed for pipeline voices.
    """
    pid = (provider_id or "").split("@", 1)[0].casefold()
    wanted = (requested or "").strip()
    preference = (gender or "").strip()
    if wanted.casefold() in ("female", "female voice", "a female voice", "woman", "woman's voice",
                             "girl", "பெண்", "ponnu", "ponnu voice"):
        preference, wanted = "female", ""
    elif wanted.casefold() in ("male", "male voice", "a male voice", "man", "man's voice",
                               "boy", "ஆண்", "paiyan", "paiyan voice"):
        preference, wanted = "male", ""

    if preference:
        if pid == "piper":
            from providers.tts_piper import installed
            available = installed()
        elif pid == "system_tts":
            from providers.tts_system import list_voices
            available = list_voices()
        elif pid == "elevenlabs":
            if not getattr(tts, "key", ""):
                return None, {}, "ElevenLabs is not configured with an API key."
            try:
                available = [name for _voice_id, name in tts.voices()]
            except Exception:
                available = []
        else:
            return None, {}, "The active TTS provider does not expose selectable voices."
        labels = ", ".join(str(v) for v in available[:12])
        detail = f" Available voices: {labels}." if labels else " No selectable voices are currently available."
        return None, {}, "This provider does not report voice gender reliably, so I cannot choose a " + preference + " voice safely." + detail

    if not wanted:
        return None, {}, "Please name a voice available from the active TTS provider."

    if pid == "piper":
        from providers.tts_piper import installed
        available = installed()
        selected = next((v for v in available if v.casefold() == wanted.casefold()), None)
        if selected is None:
            return None, {}, "That Piper model is not installed. Choose an installed voice or download one in provider settings."
        try:
            tts._load(selected)  # validate/load locally before persisting
        except Exception as exc:
            return None, {}, f"Piper could not load that installed model ({type(exc).__name__})."
        return selected, {"follow_language": False}, None

    if pid == "system_tts":
        from providers.tts_system import list_voices
        available = list_voices()
        selected = next((v for v in available if v.casefold() == wanted.casefold()), None)
        if selected is None:
            return None, {}, "That Windows speech voice is not installed. Available voices: " + (", ".join(available) or "none found")
        return selected, {}, None

    if pid == "elevenlabs":
        if not getattr(tts, "key", ""):
            return None, {}, "ElevenLabs is not configured with an API key."
        try:
            voices = tts.voices()
            from providers.tts_elevenlabs import _match_voice
            voice_id = _match_voice(wanted, voices)
        except Exception as exc:
            return None, {}, f"I could not validate the ElevenLabs voice ({type(exc).__name__})."
        if voice_id:
            return voice_id, {}, None
        labels = ", ".join(name for _voice_id, name in voices[:12])
        return None, {}, "That voice is not on the configured ElevenLabs account. Available voices: " + (labels or "none returned")

    return None, {}, "The active TTS provider does not support voice selection."
