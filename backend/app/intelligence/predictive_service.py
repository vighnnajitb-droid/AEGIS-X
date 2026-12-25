"""Phase 6 predictive trend analysis and explainable statistical forecasting."""

from collections import Counter
from datetime import datetime, timezone
import math
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.investigation import Complaint, Indicator


async def compute_trends_and_forecast(db: AsyncSession) -> dict[str, Any]:
    """Compute real complaint/indicator trends and a transparent moving-average forecast."""
    complaints = (
        await db.execute(select(Complaint).order_by(Complaint.created_at.asc()))
    ).scalars().all()
    indicators_by_type = dict(
        (
            await db.execute(
                select(Indicator.indicator_type, func.count()).group_by(
                    Indicator.indicator_type
                )
            )
        ).all()
    )
    categories_counter = Counter(c.category for c in complaints)

    # Group complaints by YYYY-MM-DD date bucket
    daily_counter: Counter[str] = Counter(
        c.created_at.strftime("%Y-%m-%d") for c in complaints
    )
    historical_series = [
        {"date": day, "count": count}
        for day, count in sorted(daily_counter.items())
    ]

    counts = [p["count"] for p in historical_series]
    n = len(counts)
    forecast: dict[str, Any]
    if n == 0:
        forecast = {
            "status": "insufficient_data",
            "method": "moving_average",
            "next_period_estimate": None,
            "confidence_interval_low": None,
            "confidence_interval_high": None,
            "data_points": 0,
            "limitations": "No historical complaint records exist yet. Import data to enable statistical forecasting.",
        }
    elif n < 3:
        avg = sum(counts) / n
        forecast = {
            "status": "low_sample_baseline",
            "method": "simple_mean",
            "next_period_estimate": round(avg, 2),
            "confidence_interval_low": None,
            "confidence_interval_high": None,
            "data_points": n,
            "limitations": "Fewer than 3 time buckets available; confidence intervals are withheld until more history exists.",
        }
    else:
        window = counts[-min(7, n) :]
        mean = sum(window) / len(window)
        variance = sum((x - mean) ** 2 for x in window) / len(window)
        std = math.sqrt(variance)
        ci_low = max(0.0, mean - 1.96 * std)
        ci_high = mean + 1.96 * std
        forecast = {
            "status": "computed",
            "method": "rolling_7d_moving_average",
            "next_period_estimate": round(mean, 2),
            "confidence_interval_low": round(ci_low, 2),
            "confidence_interval_high": round(ci_high, 2),
            "data_points": n,
            "limitations": (
                "Statistical projection assumes stationarity over recent historical buckets. "
                "Predictions are NOT verified future events."
            ),
        }

    return {
        "source": "real",
        "data_period": {
            "start": historical_series[0]["date"] if historical_series else None,
            "end": historical_series[-1]["date"] if historical_series else None,
        },
        "total_complaints_analyzed": len(complaints),
        "complaint_categories": [
            {"category": k, "count": v} for k, v in categories_counter.most_common()
        ],
        "indicator_type_frequencies": [
            {"indicator_type": str(k), "count": int(v)}
            for k, v in sorted(indicators_by_type.items(), key=lambda x: x[1], reverse=True)
        ],
        "historical_daily_series": historical_series,
        "forecast": forecast,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": (
            "Predictive estimates are statistical summaries of historical database records "
            "and must never be treated as verified future incidents."
        ),
    }
