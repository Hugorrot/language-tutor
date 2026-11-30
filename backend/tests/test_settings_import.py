import asyncio
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException, Request, UploadFile

import api
import config
from settings_import import MAX_BYTES, install_environment, validate_environment


class EnvironmentImportTests(unittest.TestCase):
    def test_provider_switch_and_atomic_file_replacement(self):
        source = b"AI_PROVIDER=openai\nOPENAI_API_KEY=sk-test\nOPENAI_LLM_MODEL=gpt-4o-mini\n"
        self.assertEqual(validate_environment(source), "openai")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text("AI_PROVIDER=openrouter\n", encoding="utf-8")
            self.assertEqual(install_environment(path, source), "openai")
            self.assertEqual(path.read_bytes(), source)

    def test_rejects_unsafe_or_incomplete_files(self):
        for source in (b"", b"x" * (MAX_BYTES + 1), b"PYTHONPATH=bad\n",
                       b"AI_PROVIDER=openai\nOPENAI_API_KEY=sk-...\n",
                       b"AI_PROVIDER=openrouter\nOPENROUTER_API_KEY=${SECRET}\n",
                       b"AI_PROVIDER=openrouter\nOPENROUTER_API_KEY=sk-test\nTTS_PROVIDER=elevenlabs\n"):
            with self.subTest(source=source[:35]), self.assertRaises(ValueError):
                validate_environment(source)

    def test_import_endpoint_requires_local_client_and_origin(self):
        def request(client, origin):
            headers = [(b"origin", origin.encode())] if origin else []
            return Request({"type": "http", "method": "POST", "path": "/api/settings/environment",
                            "headers": headers, "client": (client, 12345), "server": ("localhost", 8000),
                            "scheme": "http"})
        payload = b"AI_PROVIDER=openai\nOPENAI_API_KEY=sk-test\n"
        with tempfile.TemporaryDirectory() as directory, patch.object(config, "BASE_DIR", Path(directory)):
            for client, origin in (("192.168.1.20", ""), ("127.0.0.1", "https://other.example")):
                with self.subTest(client=client, origin=origin), self.assertRaises(HTTPException) as caught:
                    asyncio.run(api.import_environment(request(client, origin), UploadFile(BytesIO(payload), filename=".env")))
                self.assertEqual(caught.exception.status_code, 403)
            result = asyncio.run(api.import_environment(
                request("127.0.0.1", "http://localhost:5173"), UploadFile(BytesIO(payload), filename=".env")))
            self.assertEqual(result, {"provider": "openai", "restart_required": True})
            self.assertEqual((Path(directory) / ".env").read_bytes(), payload)
