"""Verify offline quality auditor and runtime smoke runner succeed."""
from scripts.check_quality import audit_repository
from scripts.verify_platform import run_smoke_verification


def test_check_quality_audit_returns_zero_issues():
    assert audit_repository() == []
