from typing import List

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.security import get_current_patient_user, get_current_therapist_user
from app.database.database import get_db
from app.database.models import User
from app.schemas.reports import (
    PatientMentalHealthReportResponse,
    ReportAccessLogItem,
    ReportVersionItem,
    TherapistPatientReportEnvelope,
    TherapistPatientReportSummary,
)
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Mental Health Reports"])


# ---------------------------------------------------------------------------
# Patient / User Report Endpoints
# ---------------------------------------------------------------------------


@router.get("/my/latest", response_model=PatientMentalHealthReportResponse)
def get_my_latest_report(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Retrieve or automatically generate the patient's latest mental health report."""
    report = report_service.get_or_generate_latest_report(
        db, current_user.id, trigger_source="patient_view"
    )
    report_service.record_report_access(
        db,
        report=report,
        patient_id=current_user.id,
        accessor=current_user,
        access_type="view",
        authorized=True,
        details={"report_code": report.report_code},
    )
    return report_service.serialize_report_response(report)


@router.get("/my/latest/pdf")
def download_my_latest_report_pdf(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Download the patient's latest mental health screening report as a PDF."""
    report = report_service.get_or_generate_latest_report(
        db, current_user.id, trigger_source="patient_pdf_download"
    )
    pdf_bytes, filename = report_service.get_report_pdf_bytes_for_report(db, report)
    report_service.record_report_access(
        db,
        report=report,
        patient_id=current_user.id,
        accessor=current_user,
        access_type="download_pdf",
        authorized=True,
        details={"report_code": report.report_code},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/my/history", response_model=List[ReportVersionItem])
def get_my_report_history(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """List generated report versions for the authenticated patient."""
    return report_service.list_patient_report_versions(db, current_user.id)


@router.get("/my/access-logs", response_model=List[ReportAccessLogItem])
def get_my_report_access_logs(
    current_user: User = Depends(get_current_patient_user),
    db: Session = Depends(get_db),
):
    """Return recent report view and PDF download audit logs for the authenticated patient."""
    return report_service.list_patient_report_access_logs(db, current_user.id)


# ---------------------------------------------------------------------------
# Therapist Portal Report Endpoints (Authorized & Consent-Gated Only)
# ---------------------------------------------------------------------------


@router.get("/therapist/patients", response_model=List[TherapistPatientReportSummary])
def list_therapist_patient_reports(
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """List connected patients with automated report status for the therapist dashboard."""
    return report_service.list_therapist_connected_patient_reports(db, current_user)


@router.get(
    "/therapist/patients/{connection_id}",
    response_model=TherapistPatientReportEnvelope,
)
def get_connected_patient_report(
    connection_id: int,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Return the connected patient's automated report if patient consent is granted."""
    return report_service.get_patient_report_for_therapist(db, connection_id, current_user)


@router.get("/therapist/patients/{connection_id}/pdf")
def download_connected_patient_report_pdf(
    connection_id: int,
    current_user: User = Depends(get_current_therapist_user),
    db: Session = Depends(get_db),
):
    """Download the connected patient's PDF report if patient consent is granted."""
    pdf_bytes, filename = report_service.download_patient_report_pdf_for_therapist(
        db, connection_id, current_user
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
