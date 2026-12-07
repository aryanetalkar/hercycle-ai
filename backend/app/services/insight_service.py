"""Rule-based personal insights service (observations only, never a diagnosis)."""

from collections import Counter, defaultdict
from datetime import timedelta

from app.extensions import db
from app.models.mood import Mood
from app.models.period import Period
from app.models.preference import UserPreference
from app.models.symptom import Symptom
from app.services.cycle_service import (
    PeriodEntry,
    calculate_cycle_stats,
    get_user_today,
)
from app.services.ownership import scoped_select

DISCLAIMER = "These are observational patterns from your logs, not a medical diagnosis."


def build_user_insights(user_id: int) -> dict:
    """Compute cycle variation, 90-day symptom/mood patterns, and education links."""
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    today = get_user_today(pref.timezone if pref else "Asia/Kolkata")
    cutoff_90d = today - timedelta(days=90)

    # 1. Cycle length variation
    period_rows = db.session.execute(
        scoped_select(Period, user_id).order_by(Period.start_date.asc())
    ).scalars().all()
    entries = [
        PeriodEntry(id=r.id, start_date=r.start_date, end_date=r.end_date)
        for r in period_rows
    ]
    stats = calculate_cycle_stats(entries, today)
    valid_lengths = stats["valid_cycle_lengths"]

    if len(valid_lengths) >= 2:
        min_len = min(valid_lengths)
        max_len = max(valid_lengths)
        cycle_variation = {
            "has_enough_data": True,
            "recent_lengths": valid_lengths,
            "average_length": stats["average_cycle_length"],
            "min_length": min_len,
            "max_length": max_len,
            "variation_days": max_len - min_len,
            "is_irregular": (max_len - min_len) > 7,
        }
    else:
        cycle_variation = {
            "has_enough_data": False,
            "message": "Record at least 3 period start dates (2 valid cycles) to view cycle variation.",
            "recent_lengths": valid_lengths,
            "average_length": stats["average_cycle_length"],
            "min_length": None,
            "max_length": None,
            "variation_days": None,
            "is_irregular": False,
        }

    # 2. Most frequent symptoms (last 90 days; minimum 2 logs to show a pattern)
    symptom_rows = db.session.execute(
        scoped_select(Symptom, user_id).where(Symptom.log_date >= cutoff_90d)
    ).scalars().all()

    sym_counts: Counter[str] = Counter()
    sym_intensities: dict[str, list[int]] = defaultdict(list)
    for s in symptom_rows:
        label = s.custom_name if s.symptom_type == "custom" else s.symptom_type
        sym_counts[label] += 1
        sym_intensities[label].append(s.intensity)

    top_symptoms = [
        {
            "symptom": name,
            "count": count,
            "avg_intensity": round(sum(sym_intensities[name]) / len(sym_intensities[name]), 1),
        }
        for name, count in sym_counts.most_common(5)
    ]

    # 3. Mood patterns (last 90 days; minimum 2 logs to show a pattern)
    mood_rows = db.session.execute(
        scoped_select(Mood, user_id).where(Mood.log_date >= cutoff_90d)
    ).scalars().all()
    mood_counts = Counter(m.mood for m in mood_rows)
    mood_patterns = [
        {"mood": mood, "count": count}
        for mood, count in mood_counts.most_common()
    ]

    # 4. Rule-based educational suggestions (no cause-and-effect claims)
    suggestions: list[dict] = []
    if cycle_variation["is_irregular"]:
        suggestions.append(
            {
                "title": "Understanding PCOS & PCOD",
                "slug": "pcos-pcod",
                "reason": "Your recorded cycle lengths vary by more than 7 days.",
            }
        )
        suggestions.append(
            {
                "title": "Understanding the Phases of the Menstrual Cycle",
                "slug": "cycle-phases",
                "reason": "Helpful overview of typical cycle lengths and variations.",
            }
        )
    if sym_counts.get("cramps", 0) >= 1:
        suggestions.append(
            {
                "title": "Managing Period Pain (Dysmenorrhea)",
                "slug": "period-pain",
                "reason": "You logged cramps in the last 90 days.",
            }
        )
    if sym_counts.get("fatigue", 0) >= 1:
        suggestions.append(
            {
                "title": "Nutrition & Iron for Menstrual Health",
                "slug": "nutrition",
                "reason": "You logged fatigue in the last 90 days.",
            }
        )
    if mood_counts.get("stressed", 0) >= 1 or mood_counts.get("tired", 0) >= 1:
        suggestions.append(
            {
                "title": "Exercise, Movement & Yoga",
                "slug": "exercise-and-yoga",
                "reason": "Gentle movement can support overall well-being.",
            }
        )

    return {
        "disclaimer": DISCLAIMER,
        "window_days": 90,
        "cycle_variation": cycle_variation,
        "symptoms_summary": {
            "has_enough_data": len(symptom_rows) >= 2,
            "total_logs": len(symptom_rows),
            "top_symptoms": top_symptoms if len(symptom_rows) >= 2 else [],
        },
        "mood_summary": {
            "has_enough_data": len(mood_rows) >= 2,
            "total_logs": len(mood_rows),
            "patterns": mood_patterns if len(mood_rows) >= 2 else [],
        },
        "suggestions": suggestions,
    }
