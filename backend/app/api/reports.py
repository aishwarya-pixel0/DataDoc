import json
from fastapi import APIRouter
from fastapi.responses import Response

from app.services.code_generator import generate_preprocessing_script
from app.services.dataset_service import dataset_service
from app.services.profiling_service import profile_dataset
from app.services.quality_service import evaluate_data_quality
from app.services.report_service import (
    build_comprehensive_summary,
    export_cleaned_csv,
    export_cleaned_excel,
    generate_pdf_report,
)
from app.utils.serialization import safe_filename

router = APIRouter(prefix="/reports", tags=["Reports & Export"])


def _attachment_headers(filename: str) -> dict:
    clean = safe_filename(filename)
    return {"Content-Disposition": f'attachment; filename="{clean}"'}


@router.get("/{session_id}/export/csv")
def download_cleaned_csv(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    data, fname = export_cleaned_csv(session)
    return Response(content=data, media_type="text/csv; charset=utf-8", headers=_attachment_headers(fname))


@router.get("/{session_id}/export/excel")
def download_cleaned_excel(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    data, fname = export_cleaned_excel(session)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=_attachment_headers(fname),
    )


@router.get("/{session_id}/export/profiling")
def download_profiling_report(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    payload = json.dumps(profile_dataset(session.working_df), indent=2)
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return Response(
        content=payload.encode("utf-8"),
        media_type="application/json",
        headers=_attachment_headers(f"profiling_{stem}.json"),
    )


@router.get("/{session_id}/export/quality")
def download_quality_report(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    payload = json.dumps(
        evaluate_data_quality(session.working_df, validation_rules=session.validation_rules),
        indent=2,
    )
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return Response(
        content=payload.encode("utf-8"),
        media_type="application/json",
        headers=_attachment_headers(f"quality_{stem}.json"),
    )


@router.get("/{session_id}/export/history")
def download_history_report(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    payload = json.dumps(session.history.get_timeline(), indent=2)
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return Response(
        content=payload.encode("utf-8"),
        media_type="application/json",
        headers=_attachment_headers(f"history_{stem}.json"),
    )


@router.get("/{session_id}/export/python")
def download_python_script(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    bundle = generate_preprocessing_script(session)
    return Response(
        content=bundle["script"].encode("utf-8"),
        media_type="text/x-python; charset=utf-8",
        headers=_attachment_headers(bundle["filename"]),
    )


@router.get("/{session_id}/export/ml")
def download_ml_report(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    payload = json.dumps({"experiments": session.ml_experiments}, indent=2)
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return Response(
        content=payload.encode("utf-8"),
        media_type="application/json",
        headers=_attachment_headers(f"ml_evaluation_{stem}.json"),
    )


@router.get("/{session_id}/export/summary")
def download_summary_json(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    payload = json.dumps(build_comprehensive_summary(session), indent=2)
    stem = safe_filename(session.filename).rsplit(".", 1)[0]
    return Response(
        content=payload.encode("utf-8"),
        media_type="application/json",
        headers=_attachment_headers(f"summary_{stem}.json"),
    )


@router.get("/{session_id}/export/pdf")
def download_pdf_report(session_id: str) -> Response:
    session = dataset_service.get_session(session_id)
    pdf_bytes, fname = generate_pdf_report(session)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers=_attachment_headers(fname),
    )
