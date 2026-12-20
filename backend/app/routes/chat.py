"""AI Chat Tutor routes with conversation history, provider selection, and optional RAG."""

from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Conversation, Message, Subject, UploadedDocument, User
from app.models.schemas import ChatRequest, ConversationOut, MessageOut
from app.security import enforce_ai_rate_limit, get_current_user
from app.services.ai_service import AIService
from app.services.openai_service import ProviderError
from app.services.progress_service import record_progress
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/chat", tags=["AI Chat Tutor"])
ai_service = AIService()
rag_service = RAGService(ai_service)


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id, Conversation.is_archived == False)  # noqa: E712
        .order_by(Conversation.updated_at.desc())
        .limit(40)
        .all()
    )
    return [ConversationOut.model_validate(r) for r in rows]


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageOut])
def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return [MessageOut.model_validate(m) for m in conv.messages]


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted."}


@router.post("/send")
def send_message(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_ai_rate_limit(request)

    chosen_provider = payload.provider or current_user.preferred_provider or "demo"

    # Subject context
    subject = None
    if payload.subject_id:
        subject = (
            db.query(Subject)
            .filter(Subject.id == payload.subject_id, Subject.user_id == current_user.id)
            .first()
        )

    # Document RAG grounding (strict ownership check)
    doc = None
    rag_context = ""
    source_refs = []
    if payload.document_id:
        doc = (
            db.query(UploadedDocument)
            .filter(UploadedDocument.id == payload.document_id, UploadedDocument.user_id == current_user.id)
            .first()
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Referenced document not found.")
        rag_context, source_refs = rag_service.retrieve(db, doc, payload.message)

    # Get or create conversation
    if payload.conversation_id:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == payload.conversation_id, Conversation.user_id == current_user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found.")
    else:
        title = payload.message.strip()[:72]
        conv = Conversation(
            user_id=current_user.id,
            subject_id=subject.id if subject else None,
            document_id=doc.id if doc else None,
            title=title,
            provider=chosen_provider,
            model_name="",
        )
        db.add(conv)
        db.flush()

    # Load prior history (up to last 12 turns for context window efficiency)
    prior_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.id.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in prior_msgs[-12:]]
    history.append({"role": "user", "content": payload.message.strip()})

    try:
        result = ai_service.generate_chat(
            messages=history,
            provider=chosen_provider,
            subject_name=subject.name if subject else None,
            mode=payload.mode,
            rag_context=rag_context,
            source_refs=source_refs,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    # Save user & assistant messages only after AI succeeds
    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
        provider=result["provider"],
        is_grounded=False,
        is_demo=False,
        tokens_used=len(payload.message.split()),
    )
    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=result["content"],
        provider=result["provider"],
        is_grounded=result.get("is_grounded", False),
        is_demo=result.get("is_demo", False),
        source_references=result.get("source_references") or None,
        tokens_used=result.get("tokens_used", 0),
    )
    conv.provider = result["provider"]
    conv.model_name = result.get("model", "")
    conv.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)
    db.refresh(conv)

    record_progress(db, current_user.id, study_minutes=5, topics_studied=1 if len(prior_msgs) == 0 else 0)

    return {
        "conversation": ConversationOut.model_validate(conv),
        "user_message": MessageOut.model_validate(user_msg),
        "assistant_message": MessageOut.model_validate(assistant_msg),
    }
