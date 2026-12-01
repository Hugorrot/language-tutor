"""Keep the tests away from the real data in backend/data."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from memory import store
from voice import tts


class IsolatedTest(unittest.TestCase):
    """Sends the vector DB, the usage log and the audio cache to a temporary folder.

    Tests that turn on FAKE_LLM do it after config.py chose its folders, so without this their offline
    vectors (256 numbers) land in the real vector DB. OpenAI vectors have 1536, and Chroma then refuses
    every search of the real app."""
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        for target, name, value in ((store, "_client", None), (store, "_path", self.data / "chroma"),
                                    (config, "USAGE_LOG", self.data / "usage.jsonl"),
                                    (tts, "CACHE_DIR", self.data / "audio_cache")):
            p = patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
