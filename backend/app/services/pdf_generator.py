import textwrap
import zlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

IST = timezone(timedelta(hours=5, minutes=30))

PAGE_WIDTH = 595.0   # A4 width in points
PAGE_HEIGHT = 842.0  # A4 height in points
MARGIN_X = 44.0
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN_X
TOP_Y = PAGE_HEIGHT - 44.0
BOTTOM_Y = 56.0

# MindCare AI palette normalized RGB
COLOR_LAVENDER = (0.396, 0.333, 0.561)      # #65558F
COLOR_LAVENDER_SOFT = (0.961, 0.953, 0.988) # #F5F3FC
COLOR_SAGE = (0.267, 0.396, 0.329)          # #446554
COLOR_SAGE_SOFT = (0.941, 0.961, 0.949)     # #F0F5F2
COLOR_AMBER_SOFT = (1.0, 0.976, 0.914)
COLOR_AMBER_BORDER = (0.91, 0.72, 0.34)
COLOR_CHARCOAL = (0.133, 0.149, 0.161)      # #222629
COLOR_MUTED = (0.353, 0.384, 0.416)         # #5A626A
COLOR_BORDER = (0.898, 0.882, 0.847)        # #E5E1D8
COLOR_CREAM = (0.980, 0.976, 0.965)         # #FAF9F6
COLOR_WHITE = (1.0, 1.0, 1.0)
COLOR_ROSE = (0.745, 0.149, 0.278)

UNICODE_REPLACEMENTS = {
    "\u2013": "-",
    "\u2014": "-",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "*",
    "\u00b7": "|",
    "\u2265": ">=",
    "\u2264": "<=",
    "\u2192": "->",
    "\u00a0": " ",
}


def _to_winansi_safe(text: Any) -> str:
    s = "" if text is None else str(text)
    for src, dst in UNICODE_REPLACEMENTS.items():
        s = s.replace(src, dst)
    s = s.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    return s.encode("cp1252", errors="replace").decode("cp1252")


def _pdf_escape(text: str) -> str:
    safe = _to_winansi_safe(text)
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _format_ist_timestamp(iso_str: Any) -> str:
    if not iso_str:
        return "N/A"
    try:
        raw = str(iso_str)
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    except Exception:
        return str(iso_str)


def _format_date_only(iso_str: Any) -> str:
    if not iso_str:
        return "N/A"
    try:
        raw = str(iso_str)
        if "T" in raw:
            if raw.endswith("Z"):
                raw = raw[:-1] + "+00:00"
            dt = datetime.fromisoformat(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(IST).strftime("%d %b %Y")
        dt = datetime.strptime(raw[:10], "%Y-%m-%d")
        return dt.strftime("%d %b %Y")
    except Exception:
        return str(iso_str)


def _wrap_text(text: str, max_width_pts: float, font_size: float) -> List[str]:
    clean = _to_winansi_safe(text).strip()
    if not clean:
        return [""]
    # Conservative average Helvetica char width ~0.51 * font_size
    max_chars = max(18, int(max_width_pts / (font_size * 0.51)))
    return textwrap.wrap(
        clean,
        width=max_chars,
        break_long_words=True,
        break_on_hyphens=True,
    ) or [clean]


class _PdfCanvas:
    """Minimal multi-page PDF 1.4 layout builder using standard Type1 Helvetica fonts."""

    def __init__(self):
        self.pages: List[List[str]] = []
        self.y = TOP_Y
        self._new_page(is_first=True)

    def _new_page(self, is_first: bool = False):
        self.pages.append([])
        self.y = TOP_Y
        if not is_first:
            self.draw_text(
                "MindCare AI - Mental Health Screening Report (Non-Diagnostic)",
                MARGIN_X,
                PAGE_HEIGHT - 28.0,
                font="F2",
                size=8.5,
                color=COLOR_MUTED,
            )
            self.draw_line(MARGIN_X, PAGE_HEIGHT - 34.0, PAGE_WIDTH - MARGIN_X, PAGE_HEIGHT - 34.0, COLOR_BORDER, 0.6)
            self.y = PAGE_HEIGHT - 52.0

    def _ops(self) -> List[str]:
        return self.pages[-1]

    def ensure_space(self, needed_height: float):
        if self.y - needed_height < BOTTOM_Y:
            self._new_page(is_first=False)

    def draw_rect(
        self,
        x: float,
        y_bottom: float,
        w: float,
        h: float,
        *,
        fill: Tuple[float, float, float] | None = None,
        stroke: Tuple[float, float, float] | None = None,
        line_width: float = 0.75,
    ):
        ops = self._ops()
        ops.append("q")
        if fill is not None:
            ops.append(f"{fill[0]:.3f} {fill[1]:.3f} {fill[2]:.3f} rg")
        if stroke is not None:
            ops.append(f"{stroke[0]:.3f} {stroke[1]:.3f} {stroke[2]:.3f} RG")
            ops.append(f"{line_width:.2f} w")
        ops.append(f"{x:.2f} {y_bottom:.2f} {w:.2f} {h:.2f} re")
        if fill is not None and stroke is not None:
            ops.append("B")
        elif fill is not None:
            ops.append("f")
        else:
            ops.append("S")
        ops.append("Q")

    def draw_line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: Tuple[float, float, float] = COLOR_BORDER,
        width: float = 0.75,
    ):
        ops = self._ops()
        ops.append(f"q {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} RG {width:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S Q")

    def draw_text(
        self,
        text: str,
        x: float,
        y: float,
        *,
        font: str = "F1",
        size: float = 10.0,
        color: Tuple[float, float, float] = COLOR_CHARCOAL,
    ):
        escaped = _pdf_escape(text)
        ops = self._ops()
        ops.append(
            f"BT /{font} {size:.2f} Tf {color[0]:.3f} {color[1]:.3f} {color[2]:.3f} rg "
            f"1 0 0 1 {x:.2f} {y:.2f} Tm ({escaped}) Tj ET"
        )

    def add_section_header(self, title: str):
        self.ensure_space(34.0)
        self.y -= 6.0
        self.draw_rect(MARGIN_X, self.y - 14.0, 3.5, 14.0, fill=COLOR_LAVENDER)
        self.draw_text(title, MARGIN_X + 10.0, self.y - 11.0, font="F2", size=12.0, color=COLOR_LAVENDER)
        self.draw_line(MARGIN_X, self.y - 18.0, PAGE_WIDTH - MARGIN_X, self.y - 18.0, COLOR_BORDER, 0.8)
        self.y -= 28.0

    def add_wrapped_paragraph(
        self,
        text: str,
        *,
        x: float = MARGIN_X,
        max_width: float = CONTENT_WIDTH,
        font: str = "F1",
        size: float = 9.5,
        leading: float = 13.5,
        color: Tuple[float, float, float] = COLOR_CHARCOAL,
        space_after: float = 4.0,
    ):
        lines = _wrap_text(text, max_width, size)
        for line in lines:
            self.ensure_space(leading + 2.0)
            self.draw_text(line, x, self.y, font=font, size=size, color=color)
            self.y -= leading
        self.y -= space_after

    def add_key_value_box(self, pairs: List[Tuple[str, str]], *, fill=COLOR_CREAM):
        row_h = 15.0
        cols = 2
        rows = (len(pairs) + 1) // cols
        box_h = rows * row_h + 14.0
        self.ensure_space(box_h + 6.0)
        y_bottom = self.y - box_h
        self.draw_rect(MARGIN_X, y_bottom, CONTENT_WIDTH, box_h, fill=fill, stroke=COLOR_BORDER, line_width=0.7)
        col_w = CONTENT_WIDTH / 2.0
        for idx, (label, val) in enumerate(pairs):
            r = idx // cols
            c = idx % cols
            px = MARGIN_X + 12.0 + c * col_w
            py = self.y - 16.0 - r * row_h
            self.draw_text(f"{label}: ", px, py, font="F2", size=8.8, color=COLOR_MUTED)
            label_offset = min(len(label) * 4.8 + 8.0, 108.0)
            val_lines = _wrap_text(val, col_w - label_offset - 16.0, 8.8)
            self.draw_text(val_lines[0], px + label_offset, py, font="F1", size=8.8, color=COLOR_CHARCOAL)
        self.y = y_bottom - 10.0

    def add_callout_box(self, title: str, body: str, *, fill=COLOR_AMBER_SOFT, stroke=COLOR_AMBER_BORDER):
        lines = _wrap_text(body, CONTENT_WIDTH - 24.0, 8.8)
        box_h = 26.0 + len(lines) * 12.0 + 8.0
        self.ensure_space(box_h + 6.0)
        y_bottom = self.y - box_h
        self.draw_rect(MARGIN_X, y_bottom, CONTENT_WIDTH, box_h, fill=fill, stroke=stroke, line_width=0.8)
        self.draw_text(title, MARGIN_X + 12.0, self.y - 16.0, font="F2", size=9.2, color=COLOR_CHARCOAL)
        cur_y = self.y - 30.0
        for ln in lines:
            self.draw_text(ln, MARGIN_X + 12.0, cur_y, font="F1", size=8.8, color=COLOR_CHARCOAL)
            cur_y -= 12.0
        self.y = y_bottom - 10.0

    def render_pdf_bytes(self, footer_note: str) -> bytes:
        total_pages = len(self.pages)
        for idx, page_ops in enumerate(self.pages, start=1):
            y_line = 38.0
            page_ops.append(
                f"q {COLOR_BORDER[0]:.3f} {COLOR_BORDER[1]:.3f} {COLOR_BORDER[2]:.3f} RG "
                f"0.6 w {MARGIN_X:.2f} {y_line:.2f} m {PAGE_WIDTH - MARGIN_X:.2f} {y_line:.2f} l S Q"
            )
            left_text = _pdf_escape(footer_note)
            right_text = _pdf_escape(f"Page {idx} of {total_pages}")
            page_ops.append(
                f"BT /F1 8.00 Tf {COLOR_MUTED[0]:.3f} {COLOR_MUTED[1]:.3f} {COLOR_MUTED[2]:.3f} rg "
                f"1 0 0 1 {MARGIN_X:.2f} 25.00 Tm ({left_text}) Tj ET"
            )
            page_ops.append(
                f"BT /F2 8.00 Tf {COLOR_MUTED[0]:.3f} {COLOR_MUTED[1]:.3f} {COLOR_MUTED[2]:.3f} rg "
                f"1 0 0 1 {PAGE_WIDTH - MARGIN_X - 54.0:.2f} 25.00 Tm ({right_text}) Tj ET"
            )

        # Build PDF objects
        # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold
        objects: List[bytes] = []
        page_obj_ids: List[int] = []

        # Placeholder for 1..4
        objects.append(b"")
        objects.append(b"")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

        next_id = 5
        for page_ops in self.pages:
            stream_data = "\n".join(page_ops).encode("latin-1", errors="replace")
            compressed = zlib.compress(stream_data)
            content_id = next_id
            page_id = next_id + 1
            next_id += 2

            content_obj = (
                f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
                + compressed
                + b"\nendstream"
            )
            page_obj = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {int(PAGE_WIDTH)} {int(PAGE_HEIGHT)}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")

            objects.append(content_obj)
            objects.append(page_obj)
            page_obj_ids.append(page_id)

        kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
        objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objects[1] = f"<< /Type /Pages /Kids [{kids_ref}] /Count {len(page_obj_ids)} >>".encode("ascii")

        buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: List[int] = [0]
        for idx, obj_bytes in enumerate(objects, start=1):
            offsets.append(len(buf))
            buf.extend(f"{idx} 0 obj\n".encode("ascii"))
            buf.extend(obj_bytes)
            buf.extend(b"\nendobj\n")

        xref_offset = len(buf)
        buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        buf.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

        buf.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
                f"startxref\n{xref_offset}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(buf)


def generate_mental_health_report_pdf(report_data: Dict[str, Any]) -> bytes:
    """Render a structured, non-diagnostic MindCare AI patient report as PDF bytes."""
    canvas = _PdfCanvas()
    meta = report_data.get("report_meta", {})
    patient = report_data.get("patient_details", {})
    screening = report_data.get("screening_summary", {})
    assessments = report_data.get("assessment_history", [])
    mood = report_data.get("mood_analysis", {})
    chatbot = report_data.get("chatbot_screening_summaries", {})
    progress = report_data.get("progress_history", {})

    # Header Banner
    banner_h = 66.0
    y_bottom = canvas.y - banner_h
    canvas.draw_rect(MARGIN_X, y_bottom, CONTENT_WIDTH, banner_h, fill=COLOR_LAVENDER)
    canvas.draw_text(
        "MindCare AI - Mental Health Screening Report",
        MARGIN_X + 16.0,
        canvas.y - 25.0,
        font="F2",
        size=15.0,
        color=COLOR_WHITE,
    )
    canvas.draw_text(
        f"Report Code: {meta.get('report_code', 'N/A')}   |   Version: v{meta.get('version', 1)}   |   Generated: {_format_ist_timestamp(meta.get('generated_at'))}",
        MARGIN_X + 16.0,
        canvas.y - 45.0,
        font="F1",
        size=8.8,
        color=COLOR_LAVENDER_SOFT,
    )
    canvas.y = y_bottom - 14.0

    # Non-Diagnostic Disclaimer
    canvas.add_callout_box(
        "NON-DIAGNOSTIC SCREENING REPORT DISCLAIMER",
        report_data.get(
            "disclaimer",
            "This report is generated automatically from self-reported screenings, mood check-ins, and progress records. It is NOT a medical or clinical diagnosis.",
        ),
    )

    # 1. Patient Details
    canvas.add_section_header("1. Patient Details")
    canvas.add_key_value_box(
        [
            ("Patient Name", str(patient.get("full_name", "N/A"))),
            ("Patient ID", f"#{patient.get('patient_id', 'N/A')}"),
            ("Account Created", _format_date_only(patient.get("account_created_at"))),
            ("Report Generated", _format_ist_timestamp(meta.get("generated_at"))),
            ("Generation Trigger", str(meta.get("trigger_source", "auto")).replace("_", " ").title()),
            ("Report Status", "Non-Diagnostic Screening Summary"),
        ]
    )

    # 2. Screening Summary
    canvas.add_section_header("2. Screening Summary (PHQ-9 & GAD-7)")
    phq9 = screening.get("latest_phq9")
    gad7 = screening.get("latest_gad7")
    phq9_text = (
        f"Score {phq9['total_score']}/27 - {phq9['severity_level']} ({_format_date_only(phq9.get('completed_at'))})"
        if phq9
        else "No completed PHQ-9 recorded"
    )
    gad7_text = (
        f"Score {gad7['total_score']}/21 - {gad7['severity_level']} ({_format_date_only(gad7.get('completed_at'))})"
        if gad7
        else "No completed GAD-7 recorded"
    )
    canvas.add_key_value_box(
        [
            ("Latest PHQ-9", phq9_text),
            ("Latest GAD-7", gad7_text),
            ("Total Completed", str(screening.get("total_completed", 0))),
            ("PHQ-9 Item 9 Flag", "YES - Safety Flagged" if screening.get("any_item9_flagged") else "No"),
        ],
        fill=COLOR_LAVENDER_SOFT,
    )
    if phq9 and phq9.get("interpretation"):
        canvas.add_wrapped_paragraph(
            f"PHQ-9 Interpretation: {phq9['interpretation']}",
            size=9.0,
            color=COLOR_MUTED,
        )
    if gad7 and gad7.get("interpretation"):
        canvas.add_wrapped_paragraph(
            f"GAD-7 Interpretation: {gad7['interpretation']}",
            size=9.0,
            color=COLOR_MUTED,
        )

    # 3. Assessment History
    canvas.add_section_header("3. Assessment History")
    if not assessments:
        canvas.add_wrapped_paragraph("No completed PHQ-9 or GAD-7 assessments have been recorded yet.", color=COLOR_MUTED)
    else:
        for item in assessments[:15]:
            flag_note = " | [PHQ-9 Item 9 Safety Flag]" if item.get("item9_flagged") else ""
            max_score = 27 if item.get("assessment_type") == "PHQ-9" else 21
            canvas.add_wrapped_paragraph(
                f"* {_format_date_only(item.get('completed_at'))} - {item.get('assessment_type')}: "
                f"Score {item.get('total_score')}/{max_score} ({item.get('severity_level')}){flag_note}",
                font="F2",
                size=9.2,
                space_after=1.0,
            )
            if item.get("interpretation"):
                canvas.add_wrapped_paragraph(
                    item["interpretation"],
                    x=MARGIN_X + 12.0,
                    max_width=CONTENT_WIDTH - 12.0,
                    size=8.6,
                    leading=11.5,
                    color=COLOR_MUTED,
                    space_after=4.0,
                )

    # 4. Mood Tracking Analysis & History
    canvas.add_section_header("4. Mood Tracking Analysis & History")
    avg_30 = mood.get("average_score_30d")
    avg_all = mood.get("average_score_all_time")
    canvas.add_key_value_box(
        [
            ("Total Mood Entries", str(mood.get("total_entries", 0))),
            ("30-Day Entries", str(mood.get("entries_last_30d", 0))),
            ("30-Day Avg Mood", f"{avg_30}/10" if avg_30 is not None else "N/A"),
            ("All-Time Avg Mood", f"{avg_all}/10" if avg_all is not None else "N/A"),
            ("Score Range (30d)", f"{mood.get('min_score_30d', 'N/A')} - {mood.get('max_score_30d', 'N/A')}" if mood.get("entries_last_30d") else "N/A"),
            ("Avg Energy (30d)", f"{mood.get('average_energy_30d')}/10" if mood.get("average_energy_30d") is not None else "N/A"),
        ],
        fill=COLOR_SAGE_SOFT,
    )
    top_triggers = mood.get("top_triggers", [])
    if top_triggers:
        trig_str = ", ".join(f"{t['trigger']} ({t['count']}x)" for t in top_triggers)
        canvas.add_wrapped_paragraph(f"Top Recorded Triggers: {trig_str}", size=9.0, color=COLOR_CHARCOAL)

    recent_moods = mood.get("recent_entries", [])
    if not recent_moods:
        canvas.add_wrapped_paragraph("No mood entries recorded yet.", color=COLOR_MUTED)
    else:
        for entry in recent_moods[:12]:
            trigs = f" | Triggers: {', '.join(entry['triggers'])}" if entry.get("triggers") else ""
            energy = f" | Energy: {entry['energy_level']}/10" if entry.get("energy_level") is not None else ""
            canvas.add_wrapped_paragraph(
                f"* {_format_date_only(entry.get('recorded_at'))} - {entry.get('mood_label')} "
                f"(Mood: {entry.get('mood_score')}/10{energy}{trigs})",
                size=8.8,
                leading=12.0,
                space_after=2.0,
            )

    # 5. Chatbot Screening Summaries
    canvas.add_section_header("5. Relevant Chatbot Screening Summaries")
    canvas.add_key_value_box(
        [
            ("Total AI Chat Sessions", str(chatbot.get("total_conversations", 0))),
            ("Memory Consent", "Enabled" if chatbot.get("memory_consent_enabled") else "Disabled"),
            ("Approved Summaries", str(len(chatbot.get("approved_summaries", [])))),
            ("Safety Alerts Logged", str(chatbot.get("safety_triggered_count", 0))),
        ]
    )
    themes = chatbot.get("identified_themes", [])
    if themes:
        canvas.add_wrapped_paragraph(
            f"Recurring Screening Themes: {', '.join(themes)}",
            font="F2",
            size=9.0,
        )
    summaries = chatbot.get("approved_summaries", [])
    if not summaries:
        canvas.add_wrapped_paragraph(
            chatbot.get("notice", "No consent-approved chatbot screening summaries available."),
            size=8.9,
            color=COLOR_MUTED,
        )
    else:
        for mem in summaries[:6]:
            concerns = f" [{', '.join(mem['key_concerns'])}]" if mem.get("key_concerns") else ""
            canvas.add_wrapped_paragraph(
                f"* {_format_date_only(mem.get('updated_at'))}{concerns}: {mem.get('summary')}",
                size=8.8,
                leading=12.0,
                space_after=3.0,
            )

    # 6. Progress & CBT Activity History
    canvas.add_section_header("6. Progress & CBT Activity History")
    ex_sum = progress.get("exercise_summary", {})
    canvas.add_key_value_box(
        [
            ("CBT Sessions Started", str(ex_sum.get("total", 0))),
            ("CBT Sessions Completed", str(ex_sum.get("completed", 0))),
            ("In-Progress Sessions", str(ex_sum.get("in_progress", 0))),
            ("Activity Plans", str(len(progress.get("activity_plans", [])))),
        ],
        fill=COLOR_SAGE_SOFT,
    )
    for obs in progress.get("observations", []):
        canvas.add_wrapped_paragraph(f"* {obs}", size=8.9, leading=12.5, space_after=2.0)

    recent_ex = progress.get("recent_exercises", [])
    if recent_ex:
        canvas.add_wrapped_paragraph("Recent CBT Exercises:", font="F2", size=9.2, space_after=2.0)
        for ex in recent_ex[:8]:
            canvas.add_wrapped_paragraph(
                f"  - {ex.get('title')} ({ex.get('category')}) - {str(ex.get('status', '')).replace('_', ' ').title()}",
                size=8.7,
                leading=11.8,
                color=COLOR_MUTED,
                space_after=1.5,
            )

    return canvas.render_pdf_bytes(
        "MindCare AI | Non-Diagnostic Mental Health Screening Report - For informational & professional review only."
    )
