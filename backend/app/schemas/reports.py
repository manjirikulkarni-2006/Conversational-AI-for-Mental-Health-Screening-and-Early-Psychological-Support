from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class ReportVersionItem(BaseModel):
    id: int
    report_code: str
    version: int
    trigger_source: str
    pdf_available: bool
    pdf_size_bytes: int
    generated_at: datetime


class PatientMentalHealthReportResponse(BaseModel):
    id: int
    patient_id: int
    report_code: str
    version: int
    trigger_source: str
    generated_at: datetime
    is_diagnostic: bool = False
    disclaimer: str
    pdf_available: bool
    pdf_size_bytes: int
    report_data: Dict[str, Any]


class TherapistPatientReportSummary(BaseModel):
    connection_id: int
    patient_id: int
    patient_name: str
    connected_at: datetime
    share_assessments: bool
    share_mood_summary: bool
    share_full_report: bool
    report_ready: bool
    latest_report_code: Optional[str] = None
    latest_report_version: Optional[int] = None
    latest_report_generated_at: Optional[datetime] = None
    latest_phq9_score: Optional[int] = None
    latest_phq9_severity: Optional[str] = None
    latest_gad7_score: Optional[int] = None
    latest_gad7_severity: Optional[str] = None
    item9_flagged: bool = False
    recent_mood_average: Optional[float] = None


class TherapistPatientReportEnvelope(BaseModel):
    connection_id: int
    patient_id: int
    patient_name: str
    connected_at: datetime
    consent: Dict[str, Any]
    report_available: bool
    report: Optional[PatientMentalHealthReportResponse] = None
    access_notice: str


class ReportAccessLogItem(BaseModel):
    id: int
    report_id: Optional[int] = None
    accessor_user_id: Optional[int] = None
    accessor_name: Optional[str] = None
    accessor_role: str
    access_type: str
    authorized: bool
    accessed_at: datetime
