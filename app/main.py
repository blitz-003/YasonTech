from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from app import db
from app.models import ApplicationRequest
from app.services import build_context, convert_to_pdf, render_document

app = FastAPI(title="Application Document Generator")

db.init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/generate")
def generate(request: ApplicationRequest):
    data = request.model_dump()
    context = build_context(data)
    file_path = render_document(context)
    # FEAT-6: always try to produce the PDF next to the DOCX. convert_to_pdf()
    # returns None when LibreOffice is not installed, so DOCX still succeeds.
    pdf_path = convert_to_pdf(file_path)
    doc_id = db.save_document(
        context["applicant_name"],
        str(file_path),
        context["total"],
        request.application_date,
    )
    return {
        "id": doc_id,
        "file_path": str(file_path),
        "pdf_path": str(pdf_path) if pdf_path else None,
        "total": context["total_display"],
    }


@app.get("/documents")
def documents(name: Optional[str] = None):
    if name:
        return db.search_documents(name)
    return db.list_documents()


@app.get("/reports/monthly")
def monthly_report(year: int = Query(..., ge=1900, le=9999)):
    # FEAT-4b: grouping and summing happen in db.monthly_report() with SQL.
    return db.monthly_report(year)


@app.get("/documents/{doc_id}/download")
def download_document(doc_id: int):
    # FEAT-5: serve the generated .docx, or 404 if the row/file is missing.
    record = db.get_document(doc_id)
    if not record:
        raise HTTPException(status_code=404, detail="Document not found")
    file_path = Path(record["file_path"])
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Document file not found")
    return FileResponse(
        file_path,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        filename=file_path.name,
    )
