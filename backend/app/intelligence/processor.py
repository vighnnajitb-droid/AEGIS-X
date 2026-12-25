"""Intelligence processing service: normalization, deduplication, persistence, and correlation."""

from datetime import datetime, timezone
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.extractor import extract_indicators_from_fields
from app.models.investigation import Complaint, ComplaintIndicator, Indicator


async def process_complaint_indicators(
    db: AsyncSession,
    complaint: Complaint,
    text_fields: dict[str, str],
) -> int:
    """Extract, normalize, deduplicate, and link indicators for a single complaint.

    Returns the number of new ComplaintIndicator links created.
    """
    extracted = extract_indicators_from_fields(text_fields)
    now = datetime.now(timezone.utc)
    links_created = 0

    for item in extracted:
        # Global deduplication by (indicator_type, normalized_value)
        existing_ind = (
            await db.execute(
                select(Indicator).where(
                    Indicator.indicator_type == item.indicator_type,
                    Indicator.normalized_value == item.normalized_value,
                )
            )
        ).scalars().first()

        if existing_ind is None:
            existing_ind = Indicator(
                indicator_type=item.indicator_type,
                value=item.normalized_value,
                original_value=item.original_value,
                normalized_value=item.normalized_value,
                confidence_score=item.confidence_score,
                source_type="complaint_extraction",
                extraction_method=item.extraction_method,
                validation_status=item.validation_status,
                verification_status=item.verification_status,
                extracted_at=now,
                enrichment_data={
                    "disclaimer": "Extracted deterministically; unverified lead, not confirmed malicious."
                },
            )
            db.add(existing_ind)
            await db.flush()

        existing_link = (
            await db.execute(
                select(ComplaintIndicator).where(
                    ComplaintIndicator.complaint_id == complaint.id,
                    ComplaintIndicator.indicator_id == existing_ind.id,
                    ComplaintIndicator.source_field == item.source_field,
                )
            )
        ).scalars().first()

        if existing_link is None:
            db.add(
                ComplaintIndicator(
                    complaint_id=complaint.id,
                    indicator_id=existing_ind.id,
                    source_field=item.source_field,
                    original_value=item.original_value,
                    extraction_method=item.extraction_method,
                    evidence_excerpt=item.evidence_excerpt,
                    extracted_at=now,
                )
            )
            links_created += 1

    complaint.extraction_status = "completed"
    await db.flush()
    return links_created


async def get_shared_complaint_counts(
    db: AsyncSession,
    indicator_ids: list[uuid.UUID],
) -> dict[uuid.UUID, int]:
    """Return distinct complaint counts linked to each indicator ID."""
    if not indicator_ids:
        return {}
    rows = (
        await db.execute(
            select(
                ComplaintIndicator.indicator_id,
                func.count(func.distinct(ComplaintIndicator.complaint_id)),
            )
            .where(ComplaintIndicator.indicator_id.in_(indicator_ids))
            .group_by(ComplaintIndicator.indicator_id)
        )
    ).all()
    return {row[0]: int(row[1]) for row in rows}
