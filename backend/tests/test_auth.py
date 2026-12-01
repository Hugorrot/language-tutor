"""Auth gate and ownership checks before public deployment."""

import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID

import api
from auth import AuthMiddleware, current_user_id
from schemas import AdminDecision


class AuthGateTests(unittest.IsolatedAsyncioTestCase):
    async def test_premium_member_cannot_call_admin_api(self):
        app = AsyncMock()
        client = MagicMock()
        client.get = AsyncMock(return_value=MagicMock(status_code=200, json=lambda: {"id": "account-a"}))
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        sent = []
        async def send(message):
            sent.append(message)
        scope = {"type": "http", "path": "/api/admin/accounts", "method": "GET",
                 "headers": [(b"authorization", b"Bearer valid-token")]}
        with patch("config.AUTH_ENABLED", True), patch("config.ADMIN_ENABLED", True), \
             patch("auth.is_admin", return_value=False), patch("auth.premium_access", return_value=True), \
             patch("auth.httpx.AsyncClient", return_value=client):
            await AuthMiddleware(app)(scope, None, send)
        self.assertEqual(sent[0]["status"], 403)
        app.assert_not_awaited()

    async def test_unapproved_user_can_check_access_but_not_use_private_api(self):
        app = AsyncMock()
        client = MagicMock()
        client.get = AsyncMock(return_value=MagicMock(status_code=200, json=lambda: {"id": "account-a"}))
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        sent = []
        async def send(message):
            sent.append(message)
        scope = {"type": "http", "path": "/api/learners", "method": "GET",
                 "headers": [(b"authorization", b"Bearer valid-token")]}
        with patch("config.AUTH_ENABLED", True), patch("config.APPROVAL_REQUIRED", True), \
             patch("auth.premium_access", return_value=False) as access, \
             patch("auth.httpx.AsyncClient", return_value=client):
            await AuthMiddleware(app)(scope, None, send)
            self.assertEqual(sent[0]["status"], 403)
            app.assert_not_awaited()
            access.assert_called_once_with("account-a")
            scope["path"] = "/api/auth/access"
            await AuthMiddleware(app)(scope, None, send)
            app.assert_awaited_once()

    async def test_missing_token_is_rejected_before_private_api(self):
        app = AsyncMock()
        sent = []
        async def send(message):
            sent.append(message)
        scope = {"type": "http", "path": "/api/learners", "method": "GET", "headers": []}
        with patch("config.AUTH_ENABLED", True):
            await AuthMiddleware(app)(scope, None, send)
        app.assert_not_awaited()
        self.assertEqual(sent[0]["status"], 401)

    async def test_verified_identity_is_scoped_to_one_request(self):
        captured = []
        async def app(scope, receive, send):
            captured.append(current_user_id.get())
        client = MagicMock()
        client.get = AsyncMock(return_value=MagicMock(status_code=200, json=lambda: {"id": "account-a"}))
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        scope = {"type": "http", "path": "/api/learners", "method": "GET",
                 "headers": [(b"authorization", b"Bearer valid-token")]}
        with patch("config.AUTH_ENABLED", True), patch("config.APPROVAL_REQUIRED", False), \
             patch("config.SUPABASE_URL", "https://example.supabase.co"), \
             patch("config.SUPABASE_PUBLISHABLE_KEY", "public-key"), patch("auth.httpx.AsyncClient", return_value=client):
            await AuthMiddleware(app)(scope, None, None)
        self.assertEqual(captured, ["account-a"])
        self.assertIsNone(current_user_id.get())


class OwnershipTests(unittest.TestCase):
    def test_profile_switcher_only_lists_the_current_account(self):
        token = current_user_id.set("account-a")
        try:
            with patch("config.AUTH_ENABLED", True), patch("api.db.query", return_value=[]) as query:
                self.assertEqual(api.list_learners(), {"learners": []})
                query.assert_called_once_with(
                    "SELECT id, name FROM learners WHERE owner_id = ? ORDER BY id", ("account-a",))
        finally:
            current_user_id.reset(token)


class AdminDecisionTests(unittest.TestCase):
    def test_non_admin_cannot_list_or_modify_accounts(self):
        with patch("api.is_admin", return_value=False), patch("api.db.query_one") as query:
            with self.assertRaises(api.HTTPException) as error:
                api.admin_accounts()
            self.assertEqual(error.exception.status_code, 403)
            with self.assertRaises(api.HTTPException):
                api.admin_decision(UUID("34047f41-483d-4798-b708-20006e17f52c"), AdminDecision(action="approve"))
            query.assert_not_called()

    def test_admin_can_approve_existing_account_but_cannot_change_an_admin(self):
        target = UUID("34047f41-483d-4798-b708-20006e17f52c")
        with patch("api.is_admin", side_effect=[True, False, True, True]), \
             patch("api.db.query_one", side_effect=[{"id": target}, {"user_id": target}]) as query:
            self.assertEqual(api.admin_decision(target, AdminDecision(action="approve"))["status"], "active")
            with self.assertRaises(api.HTTPException) as error:
                api.admin_decision(target, AdminDecision(action="deny"))
            self.assertEqual(error.exception.status_code, 400)
            self.assertEqual(query.call_count, 2)

    def test_other_accounts_cannot_read_a_learner_or_delete_their_card(self):
        token = current_user_id.set("account-a")
        try:
            with patch("config.AUTH_ENABLED", True), \
                 patch("api.db.get_learner", return_value={"id": 2, "owner_id": "account-b"}), \
                 patch("api.db.query_one", return_value={"id": 4, "learner_id": 2}), \
                 patch("api.db.execute") as write:
                with self.assertRaises(api.HTTPException) as error:
                    api._learner_or_404(2)
                self.assertEqual(error.exception.status_code, 404)
                with self.assertRaises(api.HTTPException):
                    api.delete_card(4)
                write.assert_not_called()
        finally:
            current_user_id.reset(token)
