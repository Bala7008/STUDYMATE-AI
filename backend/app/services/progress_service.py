"""Helper to update daily user_progress analytics metrics safely."""

from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models.entities import UserProgress


def record_progress(
    db: Session,
    user_id: int,
    study_minutes: int = 0,
    quizzes_completed: int = 0,
    quiz_score: float | None = None,
    flashcards_revised: int = 0,
    topics_studied: int = 0,
    documents_processed: int = 0,
    notes_generated: int = 0,
) -> UserProgress:
    today = date.today()
    entry = (
        db.query(UserProgress)
        .filter(UserProgress.user_id == user_id, UserProgress.activity_date == today)
        .first()
    )
    if not entry:
        yesterday = today - timedelta(days=1)
        prev = (
            db.query(UserProgress)
            .filter(UserProgress.user_id == user_id, UserProgress.activity_date == yesterday)
            .first()
        )
        streak = (prev.streak_count + 1) if prev else 1
        entry = UserProgress(
            user_id=user_id,
            activity_date=today,
            study_minutes=0,
            quizzes_completed=0,
            avg_quiz_score=0.0,
            flashcards_revised=0,
            topics_studied=0,
            documents_processed=0,
            notes_generated=0,
            streak_count=streak,
        )
        db.add(entry)
        db.flush()

    entry.study_minutes = int(entry.study_minutes or 0) + study_minutes
    if quizzes_completed > 0:
        old_q = int(entry.quizzes_completed or 0)
        old_avg = float(entry.avg_quiz_score or 0.0)
        new_q = old_q + quizzes_completed
        if quiz_score is not None:
            entry.avg_quiz_score = round(((old_avg * old_q) + quiz_score) / new_q, 2)
        entry.quizzes_completed = new_q
    entry.flashcards_revised = int(entry.flashcards_revised or 0) + flashcards_revised
    entry.topics_studied = int(entry.topics_studied or 0) + topics_studied
    entry.documents_processed = int(entry.documents_processed or 0) + documents_processed
    entry.notes_generated = int(entry.notes_generated or 0) + notes_generated
    db.commit()
    db.refresh(entry)
    return entry
