"""The policy PDFs, so a citation can open the PDF at its page."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.api.schemas import DocumentInfo
from app.api.views import DOCUMENT_FILES, pdf_path
from app.core.config import settings
from app.core.documents import policy_documents

router = APIRouter()


@router.get("/documents", response_model=list[DocumentInfo])
def list_documents() -> list[DocumentInfo]:
    return [DocumentInfo(code=d.code, title=d.title, pdf_url=pdf_path(d.code)) for d in policy_documents()]


@router.get("/documents/{code}.pdf")
def document_pdf(code: str) -> FileResponse:
    if code not in DOCUMENT_FILES:
        raise HTTPException(status_code=404, detail="unknown document")
    # inline, so "#page=N" opens the browser's PDF viewer at the cited page
    return FileResponse(
        settings.raw_pdf_dir / DOCUMENT_FILES[code], media_type="application/pdf", content_disposition_type="inline"
    )
