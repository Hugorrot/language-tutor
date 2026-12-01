"""Focused checks for generated study material, placement, and streamed speech chunks."""
import unittest
import json
from io import BytesIO
import os
import subprocess
import sys
from urllib.error import HTTPError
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
from fastapi import HTTPException
from openai import APIStatusError

sys.path.insert(0, str(Path(__file__).parent))
from isolated import IsolatedTest  # noqa: E402


def complete(coroutine):
    """Text-only handlers have no await points; run them without a socket-backed event loop."""
    try:
        coroutine.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("The handler unexpectedly suspended")


class LearningLoopTests(IsolatedTest):
    def test_switch_to_openai_overrides_legacy_openrouter_settings(self):
        env = {**os.environ, "AI_PROVIDER": "openai", "TEXT_ONLY": "1", "LLM_MODEL": "openrouter/free",
               "OPENAI_LLM_MODEL": "gpt-4o-mini", "TTS_PROVIDER": "auto", "TTS_VOICE": "marin"}
        result = subprocess.run([sys.executable, "-c",
                                 "import config; print(config.TEXT_ONLY, config.LLM_MODEL, config.TTS_PROVIDER, config.DATA_DIR.name)"],
                                env=env, text=True, capture_output=True, check=True)
        self.assertEqual(result.stdout.strip(), "False gpt-4o-mini openai data")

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
             patch.object(config, "OPENROUTER_VOICE", False), \
             patch.object(config, "TTS_PROVIDER", "browser"), \
             patch.object(config, "OPENROUTER_API_KEY", "test-key"), \
             patch.object(llm, "_chat_client", None), patch.object(llm, "OpenAI") as sdk:
            llm.chat_client()
            sdk.assert_called_once_with(base_url="https://openrouter.ai/api/v1", api_key="test-key")
            self.assertTrue(llm.embed(["ciao"])[0])
            self.assertEqual(llm.synthesize("ciao"), b"")

    def test_openrouter_voice_uses_speech_and_transcription_endpoints(self):
        paths = []
        def respond(request):
            paths.append(request.url.path)
            self.assertEqual(request.headers["authorization"], "Bearer test-key")
            if request.url.path.endswith("/transcriptions"):
                self.assertIn(b'openai/whisper-1', request.content)
                return httpx.Response(200, json={"text": "Ciao!"})
            payload = json.loads(request.content)
            self.assertEqual(payload["model"], "openai/gpt-4o-mini-tts-2025-12-15")
            self.assertEqual(payload["voice"], "alloy")
            return httpx.Response(200, content=b"mp3-bytes", headers={"content-type": "audio/mpeg"})
        with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
            client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key="test-key", http_client=http_client)
            with patch.object(config, "TEXT_ONLY", True), patch.object(config, "FAKE_LLM", False), \
                 patch.object(config, "OPENROUTER_VOICE", True), \
                 patch.object(config, "TTS_PROVIDER", "openrouter"), \
                 patch.object(config, "TTS_VOICE", "alloy"), \
                 patch.object(llm, "chat_client", return_value=client):
                self.assertEqual(llm.transcribe(b"audio", "speech.webm", "it"), "Ciao!")
                self.assertEqual(llm.synthesize("Ciao!"), b"mp3-bytes")
        self.assertEqual(paths, ["/api/v1/audio/transcriptions", "/api/v1/audio/speech"])

    def test_elevenlabs_free_tts_does_not_change_chat_provider(self):
        class AudioResponse:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self): return b"eleven-mp3"
        def respond(request, timeout):
            self.assertEqual(request.full_url.split("?")[0],
                             "https://api.elevenlabs.io/v1/text-to-speech/test-voice")
            self.assertEqual(request.get_header("Xi-api-key"), "test-eleven-key")
            self.assertEqual(json.loads(request.data), {"text": "Ciao!", "model_id": "eleven_flash_v2_5"})
            return AudioResponse()
        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TTS_PROVIDER", "elevenlabs"), \
             patch.object(config, "ELEVENLABS_API_KEY", "test-eleven-key"), \
             patch.object(config, "ELEVENLABS_VOICE_ID", "test-voice"), \
             patch.object(llm, "urlopen", side_effect=respond):
            self.assertEqual(llm.synthesize("Ciao!"), b"eleven-mp3")

    def test_elevenlabs_key_quota_error_is_actionable(self):
        error = HTTPError("https://api.elevenlabs.io", 401, "Unauthorized", {},
                          BytesIO(b'{"detail":{"status":"quota_exceeded"}}'))
        with patch.object(config, "FAKE_LLM", False), patch.object(config, "TTS_PROVIDER", "elevenlabs"), \
             patch.object(config, "ELEVENLABS_API_KEY", "test-key"), \
             patch.object(config, "ELEVENLABS_VOICE_ID", "test-voice"), \
             patch.object(llm, "urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "credit limit"):
                llm.synthesize("Ciao!")

    def test_openai_chat_transcription_and_natural_speech(self):
        paths = []
        def respond(request):
            paths.append(request.url.path)
            self.assertEqual(request.headers["authorization"], "Bearer test-openai-key")
            if request.url.path.endswith("/chat/completions"):
                self.assertEqual(json.loads(request.content)["model"], "gpt-4o-mini")
                return httpx.Response(200, json={"choices": [{"message": {"content": "Ciao!"}}]})
            if request.url.path.endswith("/transcriptions"):
                self.assertIn(b"gpt-4o-mini-transcribe", request.content)
                return httpx.Response(200, json={"text": "Ciao!"})
            body = json.loads(request.content)
            self.assertEqual((body["model"], body["voice"]), ("gpt-4o-mini-tts", "marin"))
            self.assertIn("natural", body["instructions"])
            return httpx.Response(200, content=b"openai-mp3", headers={"content-type": "audio/mpeg"})
        with httpx.Client(transport=httpx.MockTransport(respond)) as http_client:
            openai_client = OpenAI(api_key="test-openai-key", http_client=http_client)
            with patch.object(config, "TEXT_ONLY", False), patch.object(config, "FAKE_LLM", False), \
                 patch.object(config, "TTS_PROVIDER", "openai"), patch.object(config, "TTS_VOICE", "marin"), \
                 patch.object(config, "LLM_MODEL", "gpt-4o-mini"), patch.object(llm, "client", return_value=openai_client):
                self.assertEqual(llm.call_llm([{"role": "user", "content": "Ciao"}]), "Ciao!")
                self.assertEqual(llm.transcribe(b"audio", "speech.webm", "it"), "Ciao!")
                self.assertEqual(llm.synthesize("Ciao!", instructions="Speak natural Italian"), b"openai-mp3")
        self.assertEqual(paths, ["/v1/chat/completions", "/v1/audio/transcriptions", "/v1/audio/speech"])

    def test_voice_provider_failure_is_reported_without_asgi_exception(self):
        class Audio:
            filename = "speech.webm"
            async def read(self):
                return b"audio"

        request = httpx.Request("POST", "https://openrouter.ai/api/v1/audio/transcriptions")
        error = APIStatusError("payment required", response=httpx.Response(402, request=request), body={})
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, \
             patch.object(db, "DB_PATH", Path(tmp) / "test.db"), \
             patch.object(config, "FAKE_LLM", True), patch.object(config, "MEMORY_MODE", "sql"):
            api.startup()
            learner_id = api.create_learner(api.LearnerCreate(name="Test"))["learner_id"]
            session_id = api.start_session(api.SessionStart(learner_id=learner_id))["session_id"]
            with patch.object(api.asr, "speech_to_text", side_effect=error):
                with self.assertRaises(HTTPException) as raised:
                    complete(api.session_turn(session_id=session_id, text=None,
                                              audio=Audio()))
            self.assertEqual(raised.exception.status_code, 502)
            self.assertIn("credits", raised.exception.detail)
            self.assertEqual(len(db.get_messages(session_id)), 1)
            with patch.object(api.tts, "text_to_speech_b64", side_effect=error):
                # The typed message still succeeds, and the stream carries a useful audio error.
                with patch.object(api, "StreamingResponse", side_effect=lambda events, media_type: events):
                    events = complete(api.session_turn_stream(session_id=session_id, text="Ciao!", audio=None))
                    messages = [json.loads(line) for line in events]
                    self.assertTrue(any("credits" in item.get("message", "") for item in messages))
                # The legacy JSON endpoint must also preserve the reply when TTS is unavailable.
                result = complete(api.session_turn(session_id=session_id, text="Ancora!", audio=None))
                self.assertEqual(result["audio_b64"], "")
                self.assertIn("credits", result["audio_error"])
                self.assertEqual(db.get_messages(session_id)[-1]["text"], result["tutor_text"])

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

    def test_completed_conversation_creates_cards_and_progress(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, \
             patch.object(db, "DB_PATH", Path(tmp) / "test.db"), \
             patch.object(config, "FAKE_LLM", True), patch.object(config, "MEMORY_MODE", "sql"):
            api.startup()
            learner_id = api.create_learner(api.LearnerCreate(name="Test"))["learner_id"]
            session_id = api.start_session(api.SessionStart(learner_id=learner_id))["session_id"]
            self.assertEqual(api.progress(learner_id)["sessions_in_progress"], 1)
            self.assertEqual(api.review_due(learner_id)["cards_total"], 0)
            complete(api.session_turn(session_id=session_id, text="Ieri ho andato al cinema.", audio=None))
            result = api.end_session(api.SessionEnd(session_id=session_id))
            self.assertGreater(len(result["cards"]), 0)
            due = api.review_due(learner_id)
            self.assertEqual(due["due_count"], len(result["cards"]))
            progress = api.progress(learner_id)
            self.assertEqual(progress["sessions"], 1)
            self.assertEqual(progress["sessions_in_progress"], 0)
            self.assertGreater(progress["minutes_spoken"], 0)
            api.review_answer(api.ReviewAnswer(card_id=result["cards"][0]["card_id"], rating=3))
            self.assertEqual(api.progress(learner_id)["review_accuracy"], 1.0)

            # A batch is capped at 20, but the due badge must report the full count.
            state, due_at = api.scheduler.new_card_state()
            for number in range(21):
                db.execute("""INSERT INTO cards (learner_id, language, kind, front, back, fsrs_state, due)
                              VALUES (?, 'Italian', 'vocab', ?, 'answer', ?, ?)""",
                           (learner_id, f"Question {number}", state, due_at))
            batch = api.review_due(learner_id, "Italian")
            self.assertEqual(len(batch["cards"]), 20)
            self.assertGreater(batch["due_count"], 20)

    def test_resume_retry_and_edit_without_duplicate_cards(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, \
             patch.object(db, "DB_PATH", Path(tmp) / "test.db"), \
             patch.object(config, "FAKE_LLM", True), patch.object(config, "MEMORY_MODE", "sql"):
            api.startup()
            learner_id = api.create_learner(api.LearnerCreate(name="Test"))["learner_id"]
            session_id = api.start_session(api.SessionStart(learner_id=learner_id))["session_id"]
            complete(api.session_turn(session_id=session_id, text="Ieri ho andato al cinema.", audio=None))
            active = api.active_session(learner_id)["session"]
            self.assertEqual(active["session_id"], session_id)
            self.assertEqual(len(active["messages"]), 3)
            with patch.object(api, "generate_cards", side_effect=RuntimeError("Provider unavailable")):
                with self.assertRaises(RuntimeError):
                    api.end_session(api.SessionEnd(session_id=session_id))
            self.assertEqual(db.query_one("SELECT COUNT(*) AS n FROM errors")["n"], 1)
            first = api.end_session(api.SessionEnd(session_id=session_id))
            again = api.end_session(api.SessionEnd(session_id=session_id))
            self.assertEqual(first, again)
            self.assertEqual(db.query_one("SELECT COUNT(*) AS n FROM errors")["n"], 1)
            self.assertEqual(db.query_one("SELECT COUNT(*) AS n FROM cards")["n"], len(first["cards"]))
            self.assertIsNone(api.active_session(learner_id)["session"])
            card_id = first["cards"][0]["card_id"]
            updated = api.update_card(card_id, api.CardUpdate(front="___ andato", back="sono", explanation="Corrected"))
            self.assertEqual(updated["explanation"], "Corrected")
            with self.assertRaises(HTTPException):
                api.update_card(card_id, api.CardUpdate(front="No gap", back="sono"))

            discarded_id = api.start_session(api.SessionStart(learner_id=learner_id))["session_id"]
            self.assertTrue(api.discard_session(discarded_id, learner_id)["ok"])
            self.assertEqual(api.progress(learner_id)["sessions"], 1)
            self.assertIsNone(api.active_session(learner_id)["session"])

            with patch.object(api.tts, "text_to_speech_b64", side_effect=RuntimeError("Speech unavailable")):
                next_session = api.start_session(api.SessionStart(learner_id=learner_id))
            self.assertTrue(next_session["audio_error"])
            self.assertEqual(api.active_session(learner_id)["session"]["session_id"], next_session["session_id"])
            complete(api.session_turn(session_id=next_session["session_id"], text="Ieri ho andato al cinema.", audio=None))
            with patch.object(api, "session_summary", side_effect=RuntimeError("Provider outage")):
                with self.assertRaises(RuntimeError):
                    api.end_session(api.SessionEnd(session_id=next_session["session_id"]))
            cards_before = db.query_one("SELECT COUNT(*) AS n FROM cards")["n"]
            api.end_session(api.SessionEnd(session_id=next_session["session_id"]))
            self.assertEqual(db.query_one("SELECT COUNT(*) AS n FROM cards")["n"], cards_before)

if __name__ == "__main__":
    unittest.main()
