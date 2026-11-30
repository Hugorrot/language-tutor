"""Focused checks for generated study material, placement, and streamed speech chunks."""
import unittest
import json
import tempfile
from pathlib import Path
from unittest.mock import patch
import httpx
from openai import OpenAI

import api
import config
from analysis import placement
from analysis.error_extractor import MALFORMED_ITEMS, extract_errors
from cards.generator import generate_cards
from schemas import LearnerError
from voice.tts import sentences
from data import db
from tutor import llm


def complete(coroutine):
    """Text-only handlers have no await points; run them without a socket-backed event loop."""
    try:
        coroutine.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("The handler unexpectedly suspended")


class LearningLoopTests(unittest.TestCase):
    def test_card_requires_a_valid_error_link_and_one_gap(self):
        error = LearnerError(type="grammar", original="con mia amica", correction="con la mia amica",
                             rule="Use the article")
        data = {"cards": [
            {"error_index": 0, "kind": "cloze", "front": "Con ___ mia amica", "back": "la"},
            {"error_index": 9, "kind": "cloze", "front": "Con ___ mia amica", "back": "la"},
            {"kind": "cloze", "front": "Con ___ mia amica", "back": "la"},
            {"error_index": 0, "kind": "cloze", "front": "___ ___", "back": "la"},
            {"error_index": 0, "kind": "cloze", "front": "Con ___ mia amica", "back": "la / una"},
        ]}
        with patch("cards.generator.llm.call_llm_json", return_value=data):
            cards = generate_cards([error], [42], "Italian", "English", "A2")
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0].error_id, 42)

    def test_malformed_extraction_is_counted_without_breaking_the_session(self):
        before = MALFORMED_ITEMS["count"]
        with patch("analysis.error_extractor.llm.call_llm_json", return_value={"errors": [None, {"type": "bad"}]}):
            self.assertEqual(extract_errors("LEARNER: Ciao", "Italian", "English", "A2"), [])
        self.assertEqual(MALFORMED_ITEMS["count"] - before, 2)

    def test_placement_only_saves_after_enough_speech(self):
        with patch("analysis.placement.estimate_level", return_value="B1"), patch("analysis.placement.db.set_level") as save:
            self.assertIsNone(placement.finish_placement(1, "Italian", "", ["Ciao"] * 4))
            save.assert_not_called()
            result = placement.finish_placement(1, "Italian", "", ["Ho parlato ieri con amici"] * 4)
            self.assertEqual(result, {"level": "B1", "language": "Italian"})
            save.assert_called_once_with(1, "Italian", "B1")

    def test_voice_is_divided_into_playable_sentences(self):
        self.assertEqual(sentences("Ciao! Come stai? Bene."), ["Ciao!", "Come stai?", "Bene."])

    def test_openrouter_text_mode_routes_chat_and_uses_local_embeddings(self):
        with patch.object(config, "TEXT_ONLY", True), patch.object(config, "FAKE_LLM", False), \
             patch.object(config, "OPENROUTER_API_KEY", "test-key"), \
             patch.object(llm, "_chat_client", None), patch.object(llm, "OpenAI") as sdk:
            llm.chat_client()
            sdk.assert_called_once_with(base_url="https://openrouter.ai/api/v1", api_key="test-key")
            self.assertTrue(llm.embed(["ciao"])[0])
            self.assertEqual(llm.synthesize("ciao"), b"")

    def test_openrouter_chat_request_and_response_contract(self):
        requests = []

        def respond(request):
            self.assertEqual(request.url.path, "/api/v1/chat/completions")
            self.assertEqual(request.headers["authorization"], "Bearer test-key")
            body = json.loads(request.content)
            requests.append(body)
            message = '{"errors": []}' if body.get("response_format") else "Ciao!"
            return httpx.Response(200, json={
                "id": "test", "object": "chat.completion", "created": 1,
                "model": "example/free", "choices": [{"index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": message}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 3, "total_tokens": 7},
            })

        with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
            client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="test-key", http_client=http_client)
            with patch.object(config, "TEXT_ONLY", True), patch.object(config, "FAKE_LLM", False), \
                 patch.object(config, "LLM_MODEL", "openrouter/free"), patch.object(llm, "chat_client", return_value=client):
                messages = [{"role": "user", "content": "Ciao"}]
                self.assertEqual(llm.call_llm(messages), "Ciao!")
                self.assertEqual(llm.call_llm_json(messages), {"errors": []})
        self.assertEqual([body["model"] for body in requests], ["openrouter/free"] * 2)
        self.assertEqual(requests[1]["response_format"], {"type": "json_object"})

    def test_offline_placement_and_streamed_turn(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(db, "DB_PATH", Path(tmp) / "test.db"), \
             patch.object(config, "MEMORY_MODE", "sql"), patch.object(config, "FAKE_LLM", True), \
             patch.object(api.tts, "text_to_speech_b64", return_value="bXAz"):
            api.startup()
            learner_id = api.create_learner(api.LearnerCreate(name="Test"))["learner_id"]
            early = api.start_session(api.SessionStart(learner_id=learner_id, scenario=placement.SCENARIO))
            self.assertIsNone(api.end_session(api.SessionEnd(session_id=early["session_id"]))["placement_result"])
            self.assertEqual(db.get_level(learner_id, "Italian"), "A2")

            started = api.start_session(api.SessionStart(learner_id=learner_id, scenario=placement.SCENARIO))
            session_id = started["session_id"]
            for answer in ["Mi chiamo Lucia e studio a Roma.", "Ieri sono andata al cinema con amici.",
                           "Mi piace vivere qui perché posso imparare.", "Se avessi tempo viaggerei in Italia."]:
                complete(api.session_turn(session_id=session_id, text=answer, audio=None))
            result = api.end_session(api.SessionEnd(session_id=session_id))
            self.assertIn(result["placement_result"]["level"], placement.VALID_LEVELS)
            self.assertEqual(db.get_level(learner_id, "Italian"), result["placement_result"]["level"])
            self.assertFalse(result["cards"])

            normal = api.start_session(api.SessionStart(learner_id=learner_id))
            with patch.object(api, "StreamingResponse", side_effect=lambda events, media_type: events):
                events = complete(api.session_turn_stream(session_id=normal["session_id"],
                                                          text="Ieri ho andato al cinema.", audio=None))
            messages = [json.loads(line) for line in events]
            self.assertEqual(messages[0]["type"], "reply")
            self.assertEqual(messages[-1]["type"], "done")
            self.assertGreaterEqual(sum(m["type"] == "audio" for m in messages), 2)
            self.assertEqual(db.get_messages(normal["session_id"])[-1]["role"], "tutor")

            with patch.object(api.tts, "text_to_speech_b64", side_effect=RuntimeError("TTS unavailable")), \
                 patch.object(api, "StreamingResponse", side_effect=lambda events, media_type: events):
                events = complete(api.session_turn_stream(session_id=normal["session_id"],
                                                          text="Buongiorno!", audio=None))
                self.assertIn("audio_error", [json.loads(line)["type"] for line in events])
            self.assertEqual(db.get_messages(normal["session_id"])[-1]["role"], "tutor")


if __name__ == "__main__":
    unittest.main()
