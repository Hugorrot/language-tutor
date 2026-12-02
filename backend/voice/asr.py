"""Speech to text. Owner: voice pipeline."""
import unicodedata

import config
from tutor import llm

# Context for the transcription model: the tutor exists to see the learner's mistakes, so they must
# not be tidied up. In a test on 2 December (gpt-4o-mini-transcribe, synthesised learner sentences)
# the mistakes were kept with and without this prompt ("ho andato", "mia amica", "sono ventidue anni",
# "c'è molti negozi"); "sì sì andato" came back as "sì sì è andato" both ways, because the two sound
# almost the same. So this is a cheap safeguard, not a measured improvement.
VERBATIM_PROMPT = ("A {language} learner is speaking. Transcribe exactly what they say, word for word, keeping "
                   "every grammar mistake and wrong word. Do not correct, complete or translate anything.")
PROMPT_MARKER = "transcribe exactly what they say"   # if this comes back, the model echoed the prompt


def foreign_script(text: str) -> bool:
    """True if the text has letters outside the Latin alphabet. Every target language of the app is
    written in it, so such a transcription is a misheard short answer ("Sì" came back as "是")."""
    return any(ch.isalpha() and not unicodedata.name(ch, "").startswith("LATIN") for ch in text)


def speech_to_text(audio_bytes: bytes, filename: str, target_language: str) -> str:
    """Transcribe the learner's audio, mistakes included.

    We pass the target language as a hint and ask for a verbatim transcription. A transcription in
    another alphabet, or an echo of the prompt, is returned as "": the learner is asked to repeat
    (the same message as for empty audio) instead of the app saving a mistake they never made.
    A misheard answer in the Latin alphabet ("pago insieme" -> "Pagoń ziemi") is not caught here.
    """
    code = config.SUPPORTED_LANGUAGES.get(target_language)
    text = llm.transcribe(audio_bytes, filename, language_code=code,
                          prompt=VERBATIM_PROMPT.format(language=target_language)).strip()
    if foreign_script(text) or PROMPT_MARKER in text.lower():
        return ""
    return text
