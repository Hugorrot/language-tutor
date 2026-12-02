"""The tutor's voice: sentences are synthesised in parallel, and a slow one is left to the browser."""
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voice import tts  # noqa: E402


def fake_speech(delays: dict[str, float]):
    def synthesise(text: str, language: str) -> str:
        time.sleep(delays.get(text, 0))
        return f"audio:{text}"
    return synthesise


class SpeechChunks(unittest.TestCase):
    def test_sentences_come_back_in_order(self):
        with patch.object(tts, "text_to_speech_b64", fake_speech({"Ciao!": 0.2})):
            chunks = list(tts.speech_chunks("Ciao! Come stai? Bene.", "Italian", deadline=2))
        self.assertEqual(chunks, [("Ciao!", "audio:Ciao!"), ("Come stai?", "audio:Come stai?"), ("Bene.", "audio:Bene.")])

    def test_sentences_are_synthesised_at_the_same_time(self):
        with patch.object(tts, "text_to_speech_b64", fake_speech({"Uno.": 0.3, "Due.": 0.3, "Tre.": 0.3})):
            started = time.perf_counter()
            list(tts.speech_chunks("Uno. Due. Tre.", "Italian", deadline=2))
            elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 0.6)          # one after the other it would take 0.9 s

    def test_a_slow_sentence_is_left_to_the_browser_and_the_rest_still_play(self):
        with patch.object(tts, "text_to_speech_b64", fake_speech({"Lenta.": 1.0})):
            chunks = list(tts.speech_chunks("Lenta. Veloce.", "Italian", deadline=0.2))
        self.assertEqual(chunks, [("Lenta.", None), ("Veloce.", "audio:Veloce.")])

    def test_a_provider_error_is_still_raised(self):
        def broken(text, language):
            raise RuntimeError("no credits")
        with patch.object(tts, "text_to_speech_b64", broken):
            with self.assertRaises(RuntimeError):
                list(tts.speech_chunks("Ciao.", "Italian", deadline=1))

    def test_a_slow_opening_line_is_left_to_the_browser(self):
        with patch.object(tts, "text_to_speech_b64", fake_speech({"Ciao Matteo!": 1.0})), \
             patch.object(tts.config, "TTS_SENTENCE_TIMEOUT", 0.2):
            self.assertEqual(tts.opening_speech_b64("Ciao Matteo!", "Italian"), "")


if __name__ == "__main__":
    unittest.main()
