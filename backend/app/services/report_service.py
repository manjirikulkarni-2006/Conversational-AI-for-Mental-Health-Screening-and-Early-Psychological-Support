from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import (
    ActivityPlan,
    Assessment,
    CBTExerciseSession,
    ConversationMemory,
    MoodEntry,
    User,
    UserConsentSetting,
)


class NumberedCanvas(canvas.Canvas):
    """Canvas that adds consistent MindCare AI header/footer and 'Page X of Y' numbering."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_footer(num_pages)
            super().showPage()
        super().save()

    def _draw_page_footer(self, page_count: int):
        self.saveState()
        self.setStrokeColor(colors.HexColor("#E5E1D8"))
        self.setLineWidth(0.6)
        self.line(0.65 * inch, 0.58 * inch, A4[0] - 0.65 * inch, 0.58 * inch)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#5A626A"))
        self.drawString(
            0.65 * inch,
            0.40 * inch,
            "MindCare AI · User-Prepared Therapy Summary (Non-Diagnostic) · Confidential",
        )
        self.drawRightString(
            A4[0] - 0.65 * inch,
            0.40 * inch,
            f"Page {self._pageNumber} of {page_count}",
        )
        self.restoreState()


def _date_bounds(date_from: date, date_to: date):
    start_dt = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
    return start_dt, end_dt


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def build_report_preview_data(
    db: Session,
    user: User,
    date_from: date,
    date_to: date,
) -> Dict[str, Any]:
    """
    Gather actual database records for the user within [date_from, date_to].
    Strictly excludes emergency contacts and complete AI conversations.
    """
    start_dt, end_dt = _date_bounds(date_from, date_to)

    all_moods = (
        db.query(MoodEntry)
        .filter(MoodEntry.user_id == user.id)
        .order_by(MoodEntry.recorded_at.asc())
        .all()
    )
    moods = [
        m
        for m in all_moods
        if start_dt <= _ensure_aware(m.recorded_at) <= end_dt
    ]

    all_assessments = (
        db.query(Assessment)
        .filter(Assessment.user_id == user.id, Assessment.status == "completed")
        .order_by(Assessment.completed_at.asc())
        .all()
    )
    assessments = [
        a
        for a in all_assessments
        if a.completed_at and start_dt <= _ensure_aware(a.completed_at) <= end_dt
    ]

    all_exercises = (
        db.query(CBTExerciseSession)
        .filter(CBTExerciseSession.user_id == user.id)
        .order_by(CBTExerciseSession.started_at.desc())
        .all()
    )
    exercises = [
        ex
        for ex in all_exercises
        if start_dt <= _ensure_aware(ex.started_at) <= end_dt
    ]

    plans = (
        db.query(ActivityPlan)
        .filter(ActivityPlan.user_id == user.id)
        .order_by(ActivityPlan.created_at.desc())
        .all()
    )
    plans_in_range = [
        p
        for p in plans
        if start_dt <= _ensure_aware(p.created_at) <= end_dt
    ]

    consent = (
        db.query(UserConsentSetting)
        .filter(UserConsentSetting.user_id == user.id)
        .first()
    )
    memories = []
    if consent and consent.memory_enabled:
        memories = (
            db.query(ConversationMemory)
            .filter(
                ConversationMemory.user_id == user.id,
                ConversationMemory.approved_by_user.is_(True),
            )
            .order_by(ConversationMemory.updated_at.desc())
            .limit(10)
            .all()
        )

    # Aggregate triggers from recorded moods
    trigger_counts: Dict[str, int] = {}
    for m in moods:
        for trig in m.triggers or []:
            t = str(trig).strip()
            if t:
                trigger_counts[t] = trigger_counts.get(t, 0) + 1
    top_triggers = sorted(trigger_counts.items(), key=lambda x: x[1], reverse=True)

    # Suggested main concerns from triggers + consented memory key concerns
    suggested_concerns: List[str] = []
    for mem in memories:
        for c in mem.key_concerns or []:
            c_clean = str(c).strip()
            if c_clean and c_clean not in suggested_concerns:
                suggested_concerns.append(c_clean)
    for t_name, _ in top_triggers[:5]:
        if t_name not in suggested_concerns:
            suggested_concerns.append(t_name)

    mood_scores = [m.mood_score for m in moods]
    mood_summary = {
        "count": len(moods),
        "average_score": round(sum(mood_scores) / len(mood_scores), 2) if mood_scores else None,
        "min_score": min(mood_scores) if mood_scores else None,
        "max_score": max(mood_scores) if mood_scores else None,
    }

    mood_records = [
        {
            "id": m.id,
            "recorded_at": m.recorded_at.isoformat(),
            "date": m.recorded_at.strftime("%Y-%m-%d"),
            "mood_label": m.mood_label,
            "mood_score": m.mood_score,
            "energy_level": m.energy_level,
            "triggers": m.triggers or [],
        }
        for m in moods
    ]

    screening_records = [
        {
            "id": a.id,
            "assessment_type": a.assessment_type,
            "total_score": a.total_score,
            "severity_level": a.severity_level,
            "item9_flagged": a.item9_flagged,
            "completed_at": a.completed_at.isoformat() if a.completed_at else None,
            "date": a.completed_at.strftime("%Y-%m-%d") if a.completed_at else None,
            "interpretation": a.interpretation,
            "disclaimer": "Self-report screening score only; not a clinical diagnosis.",
        }
        for a in assessments
    ]

    activity_records = [
        {
            "id": ex.id,
            "title": ex.title,
            "category": ex.category,
            "status": ex.status,
            "duration_seconds": ex.duration_seconds,
            "started_at": ex.started_at.isoformat(),
            "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
            "date": ex.started_at.strftime("%Y-%m-%d"),
        }
        for ex in exercises
    ]

    # Journal entries from MoodEntry.journal_text and CBTExerciseSession journaling
    journal_entries: List[Dict[str, Any]] = []
    for m in moods:
        if m.journal_text and m.journal_text.strip():
            journal_entries.append(
                {
                    "key": f"mood_{m.id}",
                    "source_type": "mood_journal",
                    "date": m.recorded_at.strftime("%Y-%m-%d"),
                    "label": f"Mood Check-in ({m.mood_label}, {m.mood_score}/10)",
                    "text": m.journal_text.strip(),
                }
            )
    for ex in exercises:
        sdata = ex.session_data or {}
        if isinstance(sdata, dict):
            text_parts = []
            for field_key in ("journal_entry", "reflection", "automatic_thought", "balanced_thought", "notes"):
                val = sdata.get(field_key)
                if isinstance(val, str) and val.strip():
                    text_parts.append(f"{field_key.replace('_', ' ').title()}: {val.strip()}")
            if text_parts:
                journal_entries.append(
                    {
                        "key": f"exercise_{ex.id}",
                        "source_type": "cbt_reflection",
                        "date": ex.started_at.strftime("%Y-%m-%d"),
                        "label": ex.title,
                        "text": " | ".join(text_parts),
                    }
                )

    # AI/System-generated factual pattern summaries (clearly distinguished from user statements)
    ai_observations: List[str] = []
    if moods:
        ai_observations.append(
            f"[System/AI Summary] Recorded {len(moods)} mood check-in(s) between {date_from.isoformat()} and {date_to.isoformat()} "
            f"with an average mood score of {mood_summary['average_score']}/10 (range {mood_summary['min_score']}–{mood_summary['max_score']})."
        )
    if top_triggers:
        trig_text = ", ".join(f"{name} ({cnt}x)" for name, cnt in top_triggers[:4])
        ai_observations.append(
            f"[System/AI Summary] Most frequently logged mood triggers in this period: {trig_text}."
        )
    if assessments:
        latest = assessments[-1]
        ai_observations.append(
            f"[System/AI Summary] Completed {len(assessments)} self-report screening(s); most recent was {latest.assessment_type} "
            f"with score {latest.total_score} ({latest.severity_level}, non-diagnostic)."
        )
    completed_ex = [ex for ex in exercises if ex.status == "completed"]
    if completed_ex:
        ai_observations.append(
            f"[System/AI Summary] Completed {len(completed_ex)} CBT/self-help exercise session(s) during this date range."
        )
    if not ai_observations:
        ai_observations.append(
            "[System/AI Summary] No mood, screening, or CBT activity records were found in the selected date range."
        )

    default_topics: List[str] = []
    if top_triggers:
        default_topics.append(f"Exploring coping strategies for {top_triggers[0][0]}")
    if any(a.assessment_type == "GAD-7" for a in assessments):
        default_topics.append("Reviewing recent anxiety/worry patterns noted on GAD-7 check-in")
    if any(a.assessment_type == "PHQ-9" for a in assessments):
        default_topics.append("Discussing mood, energy, and sleep patterns from PHQ-9 check-in")
    if not default_topics:
        default_topics.append("General mental well-being check-in and support goals")

    return {
        "user_info": {
            "full_name": user.full_name,
            "email": user.email,
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
        },
        "suggested_concerns": suggested_concerns,
        "recorded_triggers": [{"trigger": k, "count": v} for k, v in top_triggers],
        "mood_summary": mood_summary,
        "mood_records": mood_records,
        "screening_records": screening_records,
        "activity_records": activity_records,
        "activity_plans_count": len(plans_in_range),
        "journal_entries": journal_entries,
        "ai_observations": ai_observations,
        "default_discussion_topics": default_topics,
    }


def generate_therapy_report_pdf(
    user_id: int,
    title: str,
    payload: Dict[str, Any],
) -> Path:
    """Render a professionally formatted multi-page therapy summary PDF via ReportLab."""
    settings = get_settings()
    out_dir = Path(settings.REPORTS_DIR) / f"user_{user_id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / f"therapy_report_{uuid4().hex}.pdf"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.75 * inch,
        title=title,
        author="MindCare AI",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "MCTitle",
        parent=styles["Heading1"],
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#4C3E73"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "MCSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#5A626A"),
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "MCH2",
        parent=styles["Heading2"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#375345"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "MCBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#222629"),
        spaceAfter=4,
    )
    tag_user_style = ParagraphStyle(
        "MCTagUser",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#4C3E73"),
        spaceAfter=3,
    )
    tag_ai_style = ParagraphStyle(
        "MCTagAI",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#375345"),
        spaceAfter=3,
    )
    disclaimer_style = ParagraphStyle(
        "MCDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#7A2E3A"),
    )

    story: List[Any] = []
    included = set(payload.get("included_sections") or [])
    user_info = payload.get("user_info") or {}

    story.append(Paragraph(escape(title), title_style))
    story.append(
        Paragraph(
            f"Prepared with MindCare AI · Generated {escape(payload.get('generated_at', '')[:10])} · "
            f"Reporting Period: {escape(str(user_info.get('date_from', '')))} to {escape(str(user_info.get('date_to', '')))}",
            subtitle_style,
        )
    )

    # Mandatory Non-Diagnostic & Privacy Disclaimer Box
    disclaimer_box = Table(
        [
            [
                Paragraph(
                    "<b>IMPORTANT CLINICAL &amp; PRIVACY NOTICE:</b> This report was compiled and reviewed by the user "
                    "from self-reported MindCare AI wellness records. PHQ-9 and GAD-7 screening scores are preliminary "
                    "self-report indicators and <b>must NOT be interpreted as medical or psychiatric diagnoses</b>. "
                    "Private emergency/guardian contacts and unapproved AI chats are excluded.",
                    disclaimer_style,
                )
            ]
        ],
        colWidths=[A4[0] - 1.3 * inch],
    )
    disclaimer_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FDF2F4")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#E8B4BC")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(disclaimer_box)
    story.append(Spacer(1, 10))

    # 1. User Information
    if "user_info" in included:
        story.append(Paragraph("1. Client &amp; Report Overview", h2_style))
        info_table = Table(
            [
                ["Client Name", escape(str(user_info.get("full_name", "")))],
                ["Email", escape(str(user_info.get("email", "")))],
                ["Date Range", f"{escape(str(user_info.get('date_from', '')))} to {escape(str(user_info.get('date_to', '')))}"],
            ],
            colWidths=[1.7 * inch, A4[0] - 3.0 * inch],
        )
        info_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F3FC")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E1D8")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(info_table)

    # 2. Main Concerns & User-Reported Triggers
    if "concerns_triggers" in included:
        story.append(Paragraph("2. Main Concerns &amp; Reported Triggers", h2_style))
        story.append(Paragraph("<b>Provenance:</b> User-Confirmed Statements &amp; Logged Triggers", tag_user_style))
        concerns = payload.get("main_concerns") or []
        triggers = payload.get("user_reported_triggers") or []
        user_stmt = (payload.get("user_statements") or "").strip()
        if concerns:
            story.append(Paragraph(f"<b>Main Concerns:</b> {escape(', '.join(concerns))}", body_style))
        if triggers:
            story.append(Paragraph(f"<b>Reported Triggers:</b> {escape(', '.join(triggers))}", body_style))
        if user_stmt:
            story.append(Paragraph(f"<b>User Statement:</b> {escape(user_stmt)}", body_style))
        if not concerns and not triggers and not user_stmt:
            story.append(Paragraph("No concerns or triggers specified in this report.", body_style))

    # 3. Mood History & Trends
    if "mood_history" in included:
        story.append(Paragraph("3. Mood History &amp; Trends (Recorded Check-ins)", h2_style))
        story.append(Paragraph("<b>Provenance:</b> Recorded User Activity Logs", tag_user_style))
        mood_summary = payload.get("mood_summary") or {}
        moods = payload.get("mood_records") or []
        if moods:
            story.append(
                Paragraph(
                    f"Entries included: <b>{len(moods)}</b> · Average Mood: <b>{mood_summary.get('average_score', 'N/A')}/10</b> "
                    f"(Min: {mood_summary.get('min_score', 'N/A')}, Max: {mood_summary.get('max_score', 'N/A')})",
                    body_style,
                )
            )
            rows = [["Date", "Mood Label", "Score (1-10)", "Energy", "Triggers"]]
            for m in moods[:25]:
                rows.append(
                    [
                        escape(str(m.get("date", ""))),
                        escape(str(m.get("mood_label", ""))),
                        str(m.get("mood_score", "")),
                        str(m.get("energy_level") or "-"),
                        escape(", ".join(m.get("triggers") or []) or "-"),
                    ]
                )
            t = Table(rows, colWidths=[1.0 * inch, 1.25 * inch, 0.9 * inch, 0.7 * inch, 3.0 * inch])
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0F5F2")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E1D8")),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(t)
        else:
            story.append(Paragraph("No mood entries included for this period.", body_style))

    # 4. PHQ-9 & GAD-7 Screening History
    if "screenings" in included:
        story.append(Paragraph("4. PHQ-9 &amp; GAD-7 Screening History (Non-Diagnostic)", h2_style))
        story.append(Paragraph("<b>Provenance:</b> Validated Self-Report Screening Tools (Not a Diagnosis)", tag_user_style))
        screenings = payload.get("screening_records") or []
        if screenings:
            rows = [["Date", "Screening", "Score", "Severity Range", "Item 9 Flag"]]
            for s in screenings:
                rows.append(
                    [
                        escape(str(s.get("date", ""))),
                        escape(str(s.get("assessment_type", ""))),
                        str(s.get("total_score", "")),
                        escape(str(s.get("severity_level", ""))),
                        "Yes (Safety Follow-up)" if s.get("item9_flagged") else "No",
                    ]
                )
            t = Table(rows, colWidths=[1.05 * inch, 1.0 * inch, 0.75 * inch, 1.8 * inch, 2.25 * inch])
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F5F3FC")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E1D8")),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(t)
        else:
            story.append(Paragraph("No screening records included for this period.", body_style))

    # 5. Completed CBT & Self-Help Activities
    if "cbt_activities" in included:
        story.append(Paragraph("5. CBT &amp; Self-Help Activities", h2_style))
        story.append(Paragraph("<b>Provenance:</b> Recorded Self-Help Exercise Sessions", tag_user_style))
        acts = payload.get("activity_records") or []
        if acts:
            rows = [["Date", "Exercise", "Category", "Status", "Duration"]]
            for a in acts[:20]:
                dur = f"{int(a['duration_seconds']) // 60}m" if a.get("duration_seconds") else "-"
                rows.append(
                    [
                        escape(str(a.get("date", ""))),
                        escape(str(a.get("title", ""))),
                        escape(str(a.get("category", "")).replace("_", " ").title()),
                        escape(str(a.get("status", "")).replace("_", " ").title()),
                        dur,
                    ]
                )
            t = Table(rows, colWidths=[1.0 * inch, 2.3 * inch, 1.55 * inch, 1.0 * inch, 1.0 * inch])
            t.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F0F5F2")),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E5E1D8")),
                        ("PADDING", (0, 0), (-1, -1), 5),
                    ]
                )
            )
            story.append(t)
        else:
            story.append(Paragraph("No CBT activity records included for this period.", body_style))

    # 6. Selected Journal Entries
    if "journal_entries" in included:
        story.append(Paragraph("6. Selected Journal &amp; Reflection Entries", h2_style))
        story.append(Paragraph("<b>Provenance:</b> Direct User-Authored Entries (Explicitly Selected)", tag_user_style))
        journals = payload.get("journal_entries") or []
        if journals:
            for j in journals[:15]:
                story.append(
                    Paragraph(
                        f"<b>{escape(str(j.get('date', '')))} · {escape(str(j.get('label', '')))}:</b> "
                        f"{escape(str(j.get('text', '')))}",
                        body_style,
                    )
                )
        else:
            story.append(Paragraph("No journal entries selected for inclusion.", body_style))

    # 7. User-Approved Observations & Therapist Discussion Topics
    if "observations_topics" in included:
        story.append(Paragraph("7. Observations &amp; Therapist Discussion Topics", h2_style))
        topics = payload.get("discussion_topics") or []
        if topics:
            story.append(Paragraph("<b>[USER-SELECTED DISCUSSION TOPICS]</b>", tag_user_style))
            for idx, topic in enumerate(topics, start=1):
                story.append(Paragraph(f"{idx}. {escape(str(topic))}", body_style))

        ai_obs = payload.get("approved_ai_observations") or []
        if ai_obs:
            story.append(Spacer(1, 4))
            story.append(Paragraph("<b>[AI / SYSTEM-GENERATED PATTERN SUMMARIES — USER APPROVED]</b>", tag_ai_style))
            for obs in ai_obs:
                story.append(Paragraph(f"• {escape(str(obs))}", body_style))

    doc.build(story, canvasmaker=NumberedCanvas)
    return pdf_path
