"""Speech to text keeps the learner's mistakes and drops transcriptions in another alphabet."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voice import asr  # noqa: E402


class SpeechToText(unittest.TestCase):
    def transcribe(self, heard: str) -> tuple[str, dict]:
        with patch.object(asr.llm, "transcribe", return_value=heard) as call:
            text = asr.speech_to_text(b"audio", "speech.webm", "Italian")
        return text, call.call_args.kwargs

    def test_asks_for_a_verbatim_transcription_in_the_target_language(self):
        text, kwargs = self.transcribe("Si si andato tutto bene.")
        self.assertEqual(text, "Si si andato tutto bene.")
        self.assertEqual(kwargs["language_code"], "it")
        self.assertIn("keeping every grammar mistake", kwargs["prompt"])
        self.assertIn("Italian learner", kwargs["prompt"])

    def test_another_alphabet_means_the_learner_has_to_repeat(self):
        for heard in ("是", "Да, конечно", "Sì 是"):
            self.assertEqual(self.transcribe(heard)[0], "", heard)

    def test_italian_with_accents_is_kept(self):
        self.assertEqual(self.transcribe("Perché è già città, così più però")[0], "Perché è già città, così più però")

    def test_an_echo_of_the_prompt_is_dropped(self):
        echo = "A Italian learner is speaking. Transcribe exactly what they say, word for word."
        self.assertEqual(self.transcribe(echo)[0], "")


if __name__ == "__main__":
    unittest.main()
