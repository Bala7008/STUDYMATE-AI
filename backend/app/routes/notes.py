"""AI Notes Generator routes supporting short, detailed, definitions, key points, and 2/6/12/16-mark answers."""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import GeneratedNote, Subject, UploadedDocument, User
from app.models.schemas import NoteGenerateRequest, NoteOut
from app.security import enforce_ai_rate_limit, get_current_user
from app.services.ai_service import AIService
from app.services.openai_service import ProviderError
from app.services.progress_service import record_progress
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/notes", tags=["AI Notes Generator"])
ai_service = AIService()
rag_service = RAGService(ai_service)


@router.get("", response_model=List[NoteOut])
def list_notes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(GeneratedNote)
        .filter(GeneratedNote.user_id == current_user.id)
        .order_by(GeneratedNote.created_at.desc())
        .limit(50)
        .all()
    )
    return [NoteOut.model_validate(r) for r in rows]


@router.post("/generate", response_model=NoteOut, status_code=201)
def generate_note(
    payload: NoteGenerateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_ai_rate_limit(request)

    subject = None
    if payload.subject_id:
        subject = (
            db.query(Subject)
            .filter(Subject.id == payload.subject_id, Subject.user_id == current_user.id)
            .first()
        )

    rag_context = ""
    doc_id = None
    if payload.document_id:
        doc = (
            db.query(UploadedDocument)
            .filter(UploadedDocument.id == payload.document_id, UploadedDocument.user_id == current_user.id)
            .first()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Referenced document not found.")
        doc_id = doc.id
        rag_context, _ = rag_service.retrieve(db, doc, payload.topic, top_k=4)

    try:
        res = ai_service.generate_notes(
            topic=payload.topic.strip(),
            note_type=payload.note_type,
            provider=payload.provider or current_user.preferred_provider,
            subject_name=subject.name if subject else None,
            rag_context=rag_context,
            extra_instructions=payload.extra_instructions or "",
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    note = GeneratedNote(
        user_id=current_user.id,
        subject_id=subject.id if subject else None,
        document_id=doc_id,
        title=f"{payload.topic.strip()} ({payload.note_type.replace('_', ' ').upper()})",
        topic=payload.topic.strip(),
        note_type=payload.note_type,
        content=res["content"],
        provider=res["provider"],
        is_demo=res.get("is_demo", False),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    record_progress(db, current_user.id, study_minutes=10, notes_generated=1, topics_studied=1)
    return NoteOut.model_validate(note)


@router.get("/{note_id}/download")
def download_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = (
        db.query(GeneratedNote)
        .filter(GeneratedNote.id == note_id, GeneratedNote.user_id == current_user.id)
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    slug = "".join(c if c.isalnum() or c in "-_" else "_" for c in note.topic)[:40]
    return PlainTextResponse(
        content=note.content,
        headers={"Content-Disposition": f'attachment; filename="{slug}_{note.note_type}.md"'},
    )


@router.delete("/{note_id}")
def delete_note(
    note_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = (
        db.query(GeneratedNote)
        .filter(GeneratedNote.id == note_id, GeneratedNote.user_id == current_user.id)
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Note not found.")
    db.delete(note)
    db.commit()
    return {"message": "Note deleted."}
