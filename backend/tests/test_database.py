"""Database connectivity and ORM model persistence tests."""

import uuid

import pytest
from sqlalchemy import select

from app.database.session import check_database_health, get_session_factory
from app.models import (
    AuditEvent,
    Complaint,
    Evidence,
    Indicator,
    Investigation,
    Role,
    User,
)
from app.core.security import hash_password


@pytest.mark.asyncio
async def test_database_health_check_reports_real_connection() -> None:
    health = await check_database_health()
    assert health["status"] == "connected"
    assert health["source"] == "real"


@pytest.mark.asyncio
async def test_core_orm_models_persist_and_relate() -> None:
    factory = get_session_factory()
    async with factory() as session:
        role = Role(name=f"analyst-{uuid.uuid4().hex[:6]}", permissions={"read": True})
        session.add(role)
        await session.flush()

        user = User(
            email=f"analyst-{uuid.uuid4().hex[:6]}@aegis.local",
            full_name="Test Analyst",
            hashed_password=hash_password("TestPass123!"),
            role_id=role.id,
        )
        complaint = Complaint(
            reference_number=f"NCRP-{uuid.uuid4().hex[:8]}",
            category="Phishing",
            summary="Synthetic Phase 0 test complaint.",
        )
        session.add_all([user, complaint])
        await session.flush()

        investigation = Investigation(
            case_number=f"CASE-{uuid.uuid4().hex[:8]}",
            title="Synthetic Phase 0 Case",
            complaint_id=complaint.id,
            lead_investigator_id=user.id,
        )
        session.add(investigation)
        await session.flush()

        indicator = Indicator(
            indicator_type="domain",
            value="example-phish.invalid",
            investigation_id=investigation.id,
        )
        evidence = Evidence(
            title="Synthetic Header",
            evidence_type="http_header",
            sha256_hash="0" * 64,
            collected_by="pytest",
            investigation_id=investigation.id,
        )
        audit = AuditEvent(
            actor_user_id=user.id,
            action="investigation.created",
            resource_type="investigation",
            resource_id=str(investigation.id),
        )
        session.add_all([indicator, evidence, audit])
        await session.commit()

        fetched = (
            await session.execute(
                select(Investigation).where(Investigation.id == investigation.id)
            )
        ).scalar_one()
        assert fetched.case_number == investigation.case_number
