"""BLP-023 — user.record permissions: mutating set, HMAC, user.get read."""

import pytest

from arqux.handlers.workspace import init_workspace
from arqux.permissions import (
    HMAC_REQUIRED,
    MUTATING_HANDLERS,
    PermissionContext,
    PermissionDenied,
)


@pytest.fixture
def ws(tmp_path):
    ctx = PermissionContext(agent_id="alfred", role="governor")
    assert init_workspace(path=str(tmp_path), ctx=ctx).profile == "OUT-MIN"
    return tmp_path


class TestHandlerClassification:
    def test_record_is_mutating(self):
        assert "user.record" in MUTATING_HANDLERS

    def test_record_requires_hmac(self):
        assert "user.record" in HMAC_REQUIRED

    def test_get_is_not_mutating(self):
        assert "user.get" not in MUTATING_HANDLERS
        assert "user.get" not in HMAC_REQUIRED


class TestRoleEnforcement:
    def test_auditor_denied_record(self, ws):
        auditor = PermissionContext(agent_id="heimdall", role="auditor")
        with pytest.raises(PermissionDenied):
            auditor.check("user.record", path=str(ws))

    def test_governor_allowed_record(self, ws):
        governor = PermissionContext(agent_id="alfred", role="governor")
        governor.check("user.record", path=str(ws))  # no raise

    def test_auditor_allowed_get(self, ws):
        auditor = PermissionContext(agent_id="heimdall", role="auditor")
        auditor.check("user.get", path=str(ws))  # no raise

    def test_executor_allowed_record(self, ws):
        # EXECUTOR has universal access except GOVERNOR_ONLY — mutating
        # handlers are allowed; only the auditor role is denied.
        executor = PermissionContext(agent_id="jarvis", role="executor")
        executor.check("user.record", path=str(ws))  # no raise
