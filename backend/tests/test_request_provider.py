"""Personal API keys must not leak between requests or replace server credentials."""
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from request_provider import ProviderMiddleware, current_provider
from tutor import llm


class PersonalProviderTests(unittest.TestCase):
    def test_scoped_headers_and_rejection(self):
        app = FastAPI()
        app.add_middleware(ProviderMiddleware)

        @app.get("/provider")
        def provider():
            selected = current_provider.get()
            return {"name": selected.name if selected else None, "key": selected.key if selected else None}

        with TestClient(app) as browser:
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Provider": "openai", "X-Tutor-Api-Key": "user-a"}).json(),
                             {"name": "openai", "key": "user-a"})
            self.assertEqual(browser.get("/provider").json(), {"name": None, "key": None})
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Provider": "openrouter", "X-Tutor-Api-Key": "user-b"}).json(),
                             {"name": "openrouter", "key": "user-b"})
            self.assertEqual(browser.get("/provider", headers={"X-Tutor-Api-Key": "orphan"}).status_code, 400)

    def test_personal_openai_selects_own_client_and_models(self):
        from request_provider import Provider
        token = current_provider.set(Provider("openai", "personal-secret"))
        try:
            with patch.object(llm, "OpenAI") as factory:
                instance = factory.return_value
                instance.chat.completions.create.return_value.choices = [type("Choice", (), {"message": type("Message", (), {"content": "Hello"})()})()]
                instance.chat.completions.create.return_value.usage = None
                self.assertEqual(llm.call_llm([{"role": "user", "content": "Hi"}]), "Hello")
                self.assertEqual(factory.call_args.kwargs["api_key"], "personal-secret")
                self.assertEqual(instance.chat.completions.create.call_args.kwargs["model"], "gpt-4o-mini")
        finally:
            current_provider.reset(token)


if __name__ == "__main__":
    unittest.main()
