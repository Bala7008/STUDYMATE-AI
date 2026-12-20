"""AI Quiz Generator, submission grading, and attempt history routes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Quiz, QuizAttempt, QuizQuestion, Subject, UploadedDocument, User
from app.models.schemas import QuizGenerateRequest, QuizSubmitRequest
from app.security import enforce_ai_rate_limit, get_current_user
from app.services.ai_service import AIService
from app.services.openai_service import ProviderError
from app.services.progress_service import record_progress
from app.services.quiz_service import QuizService
from app.services.rag_service import RAGService

router = APIRouter(prefix="/api/quizzes", tags=["AI Quiz Generator"])
ai_service = AIService()
quiz_service = QuizService(ai_service)
rag_service = RAGService(ai_service)


def _serialize_quiz(quiz: Quiz, include_answers: bool = False) -> dict:
    attempts = sorted(quiz.attempts, key=lambda a: a.completed_at, reverse=True)
    return {
        "id": quiz.id,
        "title": quiz.title,
        "topic": quiz.topic,
        "difficulty": quiz.difficulty,
        "question_count": quiz.question_count,
        "question_types": quiz.question_types,
        "subject_id": quiz.subject_id,
        "document_id": quiz.document_id,
        "provider": quiz.provider,
        "is_demo": quiz.is_demo,
        "created_at": quiz.created_at,
        "best_score": max((float(a.percentage) for a in attempts), default=None),
        "attempt_count": len(attempts),
        "questions": [
            {
                "id": q.id,
                "question_index": q.question_index,
                "question_type": q.question_type,
                "question_text": q.question_text,
                "options": q.options_json,
                "marks": float(q.marks),
                "source_page": q.source_page,
                **(
                    {"correct_answer": q.correct_answer, "explanation": q.explanation}
                    if include_answers
                    else {}
                ),
            }
            for q in quiz.questions
        ],
    }


@router.get("")
def list_quizzes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    quizzes = (
        db.query(Quiz)
        .filter(Quiz.user_id == current_user.id)
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return [_serialize_quiz(q, include_answers=False) for q in quizzes]


@router.post("/generate", status_code=201)
def generate_quiz(
    payload: QuizGenerateRequest,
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
        rag_context, _ = rag_service.retrieve(db, doc, payload.topic, top_k=5)

    try:
        gen = quiz_service.generate_quiz_questions(
            topic=payload.topic.strip(),
            difficulty=payload.difficulty,
            question_count=payload.question_count,
            question_types=payload.question_types,
            subject_name=subject.name if subject else None,
            rag_context=rag_context,
            provider=payload.provider or current_user.preferred_provider,
        )
    except ProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    quiz = Quiz(
        user_id=current_user.id,
        subject_id=subject.id if subject else None,
        document_id=doc_id,
        title=f"{payload.topic.strip()} ({payload.difficulty.title()} Quiz)",
        topic=payload.topic.strip(),
        difficulty=payload.difficulty,
        question_count=len(gen["questions"]),
        question_types=payload.question_types,
        provider=gen["provider"],
        is_demo=gen["is_demo"],
    )
    db.add(quiz)
    db.flush()

    for idx, q in enumerate(gen["questions"], start=1):
        qtype = q.get("question_type", "mcq")
        if qtype not in ("mcq", "true_false", "short_answer"):
            qtype = "mcq"
        options = q.get("options")
        if qtype == "true_false":
            options = ["True", "False"]
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_index=idx,
                question_type=qtype,
                question_text=str(q.get("question_text", "")),
                options_json=options,
                correct_answer=str(q.get("correct_answer", "")),
                explanation=str(q.get("explanation", "Review core concepts for this item.")),
                marks=float(q.get("marks", 2 if qtype == "short_answer" else 1)),
                source_page=q.get("source_page"),
            )
        )
    db.commit()
    db.refresh(quiz)
    return _serialize_quiz(quiz, include_answers=False)


@router.get("/{quiz_id}")
def get_quiz(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    return _serialize_quiz(quiz, include_answers=False)


@router.post("/{quiz_id}/submit")
def submit_quiz(
    quiz_id: int,
    payload: QuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")

    result = quiz_service.grade_attempt(quiz.questions, payload.answers)
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=current_user.id,
        answers_json=payload.answers,
        score_obtained=result["score_obtained"],
        total_marks=result["total_marks"],
        percentage=result["percentage"],
        correct_count=result["correct_count"],
        total_questions=result["total_questions"],
        time_taken_seconds=payload.time_taken_seconds,
        feedback_summary=result["feedback_summary"],
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    study_mins = max(5, payload.time_taken_seconds // 60)
    record_progress(
        db,
        current_user.id,
        study_minutes=study_mins,
        quizzes_completed=1,
        quiz_score=result["percentage"],
        topics_studied=1,
    )
    return {
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "quiz_title": quiz.title,
        **result,
    }


@router.delete("/{quiz_id}")
def delete_quiz(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == current_user.id).first()
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
    db.delete(quiz)
    db.commit()
    return {"message": "Quiz deleted."}
