"""AI Flashcard Generator & Spaced Revision Tracking routes."""

from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Flashcard, Subject, UploadedDocument, User
from app.models.schemas import (
    FlashcardCreateRequest,
    FlashcardGenerateRequest,
    FlashcardReviewRequest,
)
from app.security import enforce_ai_rate_limit, get_current_user
from app.services.ai_service import AIService
from app.services.openai_service import ProviderError
from app.services.progress_service import record_progress
from app.services.quiz_service import QuizService
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/flashcards", tags=["AI Flashcards"])
ai_service = AIService()
quiz_service = QuizService(ai_service)
rag_service = RAGService(ai_service)


def _serialize_card(c: Flashcard) -> dict:
    return {
        "id": c.id,
        "subject_id": c.subject_id,
        "document_id": c.document_id,
        "deck_name": c.deck_name,
        "front_question": c.front_question,
        "back_answer": c.back_answer,
        "difficulty": c.difficulty,
        "review_count": c.review_count,
        "mastery_score": c.mastery_score,
        "next_review_at": c.next_review_at,
        "last_reviewed_at": c.last_reviewed_at,
        "created_at": c.created_at,
    }


@router.get("")
def list_flashcards(
    deck_name: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Flashcard).filter(Flashcard.user_id == current_user.id)
    if deck_name:
        q = q.filter(Flashcard.deck_name == deck_name)
    cards = q.order_by(Flashcard.created_at.desc()).all()
    decks = sorted({c.deck_name for c in db.query(Flashcard).filter(Flashcard.user_id == current_user.id).all()})
    counts = {
        "total": len(cards),
        "easy": sum(1 for c in cards if c.difficulty == "easy"),
        "medium": sum(1 for c in cards if c.difficulty == "medium"),
        "hard": sum(1 for c in cards if c.difficulty == "hard"),
        "unrated": sum(1 for c in cards if c.difficulty == "unrated"),
        "avg_mastery": round(sum(c.mastery_score for c in cards) / len(cards), 1) if cards else 0.0,
    }
    return {"cards": [_serialize_card(c) for c in cards], "decks": decks, "stats": counts}


@router.post("", status_code=201)
def create_flashcard(
    payload: FlashcardCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = Flashcard(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        deck_name=payload.deck_name.strip() or "General Revision",
        front_question=payload.front_question.strip(),
        back_answer=payload.back_answer.strip(),
        difficulty="unrated",
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return _serialize_card(card)


@router.post("/generate", status_code=201)
def generate_flashcards(
    payload: FlashcardGenerateRequest,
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

    source_text = payload.source_notes or ""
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
        rag_ctx, _ = rag_service.retrieve(db, doc, payload.topic, top_k=5)
        source_text = rag_ctx or (doc.extracted_text or "")[:6000]

    try:
        gen = quiz_service.generate_flashcards(
            topic=payload.topic.strip(),
            count=payload.count,
            subject_name=subject.name if subject else None,
            source_text=source_text,
            provider=payload.provider or current_user.preferred_provider,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    deck = (payload.deck_name or payload.topic).strip()[:150]
    created = []
    for item in gen["cards"]:
        c = Flashcard(
            user_id=current_user.id,
            subject_id=subject.id if subject else None,
            document_id=doc_id,
            deck_name=deck,
            front_question=item["front_question"],
            back_answer=item["back_answer"],
            difficulty="unrated",
        )
        db.add(c)
        db.flush()
        created.append(_serialize_card(c))
    db.commit()
    return {"cards": created, "provider": gen["provider"], "is_demo": gen["is_demo"], "deck_name": deck}


@router.post("/{card_id}/review")
def review_flashcard(
    card_id: int,
    payload: FlashcardReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = db.query(Flashcard).filter(Flashcard.id == card_id, Flashcard.user_id == current_user.id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found.")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    card.difficulty = payload.difficulty
    card.review_count = int(card.review_count or 0) + 1
    card.last_reviewed_at = now

    if payload.difficulty == "easy":
        card.mastery_score = min(100, max(card.mastery_score + 20, 85))
        card.next_review_at = now + timedelta(days=5)
    elif payload.difficulty == "medium":
        card.mastery_score = min(90, max(card.mastery_score + 10, 60))
        card.next_review_at = now + timedelta(days=2)
    else:
        card.mastery_score = max(15, min(card.mastery_score, 40))
        card.next_review_at = now + timedelta(hours=8)

    db.commit()
    db.refresh(card)
    record_progress(db, current_user.id, study_minutes=2, flashcards_revised=1)
    return _serialize_card(card)


@router.delete("/{card_id}")
def delete_flashcard(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = db.query(Flashcard).filter(Flashcard.id == card_id, Flashcard.user_id == current_user.id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Flashcard not found.")
    db.delete(card)
    db.commit()
    return {"message": "Flashcard deleted."}
