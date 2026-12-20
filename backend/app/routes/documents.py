"""PDF & Notes Analyzer routes: upload, extract, summarize, RAG Q&A, topic explain, and notes export."""

from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import GeneratedNote, Subject, UploadedDocument, User
from app.models.schemas import DocumentAskRequest, DocumentExplainRequest, DocumentOut
from app.security import enforce_ai_rate_limit, get_current_user
from app.services.ai_service import AIService
from app.services.document_service import extract_pages, validate_and_save_upload
from app.services.openai_service import ProviderError
from app.services.progress_service import record_progress
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/documents", tags=["PDF & Notes Analyzer"])
ai_service = AIService()
rag_service = RAGService(ai_service)


@router.get("", response_model=List[DocumentOut])
def list_documents(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.user_id == current_user.id)
        .order_by(UploadedDocument.created_at.desc())
        .all()
    )
    return [DocumentOut.model_validate(d) for d in docs]


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    subject_id: Optional[int] = Form(default=None),
    provider: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if subject_id:
        subj = db.query(Subject).filter(Subject.id == subject_id, Subject.user_id == current_user.id).first()
        if not subj:
            subject_id = None

    original_name, stored_name, dest_path, size_bytes, mime_type = await validate_and_save_upload(
        file, current_user.id
    )

    doc = UploadedDocument(
        user_id=current_user.id,
        subject_id=subject_id,
        original_filename=original_name,
        stored_filename=stored_name,
        file_path=str(dest_path),
        mime_type=mime_type,
        file_size_bytes=size_bytes,
        status="processing",
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        pages, full_text = extract_pages(dest_path)
        doc.page_count = len(pages)
        doc.extracted_text = full_text[:250000]
        chunk_count, emb_provider = rag_service.index_document(db, doc, pages)
        summary_res = ai_service.summarize_document(original_name, full_text, provider=provider or current_user.preferred_provider)
        doc.summary = summary_res["content"]
        doc.chunk_count = chunk_count
        doc.embedding_provider = emb_provider
        doc.status = "indexed" if chunk_count > 0 else "failed"
        if chunk_count == 0:
            doc.error_message = "No selectable text found (scanned image PDF? OCR required)."
        db.commit()
        db.refresh(doc)
        record_progress(db, current_user.id, study_minutes=10, documents_processed=1, topics_studied=1)
    except Exception as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]
        db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to process document: {exc}")

    return DocumentOut.model_validate(doc)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentOut.model_validate(doc)


@router.post("/{document_id}/summarize")
def summarize_document(
    document_id: int,
    request: Request,
    provider: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_ai_rate_limit(request)
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    res = ai_service.summarize_document(
        doc.original_filename, doc.extracted_text or "", provider=provider or current_user.preferred_provider
    )
    doc.summary = res["content"]
    db.commit()

    # Save summary into generated_notes for easy export/history
    note = GeneratedNote(
        user_id=current_user.id,
        subject_id=doc.subject_id,
        document_id=doc.id,
        title=f"Summary: {doc.original_filename}",
        topic=doc.original_filename,
        note_type="summary",
        content=res["content"],
        provider=res["provider"],
        is_demo=res.get("is_demo", False),
    )
    db.add(note)
    db.commit()
    record_progress(db, current_user.id, study_minutes=5, notes_generated=1)
    return {
        "document_id": doc.id,
        "summary": res["content"],
        "provider": res["provider"],
        "is_demo": res.get("is_demo", False),
        "note_id": note.id,
    }


@router.post("/{document_id}/ask")
def ask_document(
    document_id: int,
    payload: DocumentAskRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_ai_rate_limit(request)
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.chunk_count == 0:
        raise HTTPException(status_code=400, detail="Document has no indexed text chunks to query.")

    rag_context, refs = rag_service.retrieve(db, doc, payload.question)
    subject = db.query(Subject).filter(Subject.id == doc.subject_id).first() if doc.subject_id else None
    try:
        res = ai_service.generate_chat(
            messages=[{"role": "user", "content": payload.question}],
            provider=payload.provider or current_user.preferred_provider,
            subject_name=subject.name if subject else None,
            mode="simple",
            rag_context=rag_context,
            source_refs=refs,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    record_progress(db, current_user.id, study_minutes=5, topics_studied=1)
    return {
        "document_id": doc.id,
        "filename": doc.original_filename,
        "question": payload.question,
        "answer": res["content"],
        "provider": res["provider"],
        "is_demo": res.get("is_demo", False),
        "is_grounded": True,
        "source_references": refs,
    }


@router.post("/{document_id}/explain")
def explain_topic_from_document(
    document_id: int,
    payload: DocumentExplainRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_ai_rate_limit(request)
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    rag_context, refs = rag_service.retrieve(db, doc, payload.topic)
    try:
        res = ai_service.generate_chat(
            messages=[{"role": "user", "content": f"Explain the topic '{payload.topic}' step by step with examples."}],
            provider=payload.provider or current_user.preferred_provider,
            mode="step_by_step",
            rag_context=rag_context,
            source_refs=refs,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return {
        "topic": payload.topic,
        "explanation": res["content"],
        "provider": res["provider"],
        "is_demo": res.get("is_demo", False),
        "is_grounded": bool(refs),
        "source_references": refs,
    }


@router.get("/{document_id}/download-notes")
def download_document_notes(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    notes = (
        db.query(GeneratedNote)
        .filter(GeneratedNote.document_id == doc.id, GeneratedNote.user_id == current_user.id)
        .order_by(GeneratedNote.created_at.desc())
        .all()
    )
    parts = [f"# StudyMate AI Notes — {doc.original_filename}\n"]
    if doc.summary:
        parts.append(f"## Document Summary\n{doc.summary}\n")
    for n in notes:
        parts.append(f"\n---\n## {n.title} ({n.note_type})\n{n.content}\n")
    if len(parts) == 1:
        parts.append("\nNo generated notes yet for this document.\n")
    body = "\n".join(parts)
    safe_name = Path(doc.original_filename).stem.replace(" ", "_")
    return PlainTextResponse(
        content=body,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_studymate_notes.md"'},
    )


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(UploadedDocument)
        .filter(UploadedDocument.id == document_id, UploadedDocument.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        fp = Path(doc.file_path)
        if fp.exists():
            fp.unlink()
    except Exception:
        pass
    rag_service.delete_local_index(doc.id)
    db.delete(doc)
    db.commit()
    return {"message": "Document deleted successfully."}
