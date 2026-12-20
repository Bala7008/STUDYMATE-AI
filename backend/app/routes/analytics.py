"""Dashboard summary & Performance Analytics routes."""

from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import (
    Conversation,
    Flashcard,
    GeneratedNote,
    QuizAttempt,
    StudyPlan,
    StudySession,
    Subject,
    UploadedDocument,
    User,
    UserProgress,
)
from app.security import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["Performance Analytics"])


@router.get("/dashboard")
def get_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    uid = current_user.id

    progress_rows = (
        db.query(UserProgress)
        .filter(UserProgress.user_id == uid)
        .order_by(UserProgress.activity_date.asc())
        .all()
    )
    total_minutes = sum(int(p.study_minutes or 0) for p in progress_rows)
    total_study_hours = round(total_minutes / 60.0, 1)

    docs_count = db.query(UploadedDocument).filter(UploadedDocument.user_id == uid).count()
    attempts = db.query(QuizAttempt).filter(QuizAttempt.user_id == uid).all()
    quizzes_completed = len(attempts)
    avg_score = round(sum(float(a.percentage) for a in attempts) / quizzes_completed, 1) if attempts else 0.0

    flashcards = db.query(Flashcard).filter(Flashcard.user_id == uid).all()
    flashcards_revised = sum(int(c.review_count or 0) for c in flashcards)
    topics_studied = sum(int(p.topics_studied or 0) for p in progress_rows)

    streak = progress_rows[-1].streak_count if progress_rows else 0

    # 7-day weekly activity chart data
    progress_map = {p.activity_date: p for p in progress_rows}
    today = date.today()
    weekly_activity = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        row = progress_map.get(d)
        weekly_activity.append(
            {
                "date": d.isoformat(),
                "day": d.strftime("%a"),
                "study_minutes": int(row.study_minutes) if row else 0,
                "study_hours": round((int(row.study_minutes) if row else 0) / 60.0, 2),
                "quizzes": int(row.quizzes_completed) if row else 0,
                "avg_score": float(row.avg_quiz_score) if row else 0.0,
                "flashcards": int(row.flashcards_revised) if row else 0,
            }
        )

    recent_conversations = [
        {
            "id": c.id,
            "title": c.title,
            "provider": c.provider,
            "updated_at": c.updated_at.isoformat(),
        }
        for c in (
            db.query(Conversation)
            .filter(Conversation.user_id == uid)
            .order_by(Conversation.updated_at.desc())
            .limit(5)
            .all()
        )
    ]

    upcoming_tasks = [
        {
            "id": p.id,
            "title": p.title,
            "priority": p.priority,
            "status": p.status,
            "deadline": p.deadline.isoformat() if p.deadline else None,
            "target_hours": float(p.target_hours),
            "completed_hours": float(p.completed_hours),
        }
        for p in (
            db.query(StudyPlan)
            .filter(StudyPlan.user_id == uid, StudyPlan.status != "completed")
            .order_by(StudyPlan.deadline.asc().nulls_last())
            .limit(5)
            .all()
        )
    ]

    upcoming_sessions = [
        {
            "id": s.id,
            "title": s.title,
            "session_type": s.session_type,
            "scheduled_start": s.scheduled_start.isoformat(),
            "duration_minutes": s.duration_minutes,
            "status": s.status,
        }
        for s in (
            db.query(StudySession)
            .filter(StudySession.user_id == uid, StudySession.status == "scheduled")
            .order_by(StudySession.scheduled_start.asc())
            .limit(4)
            .all()
        )
    ]

    subjects = db.query(Subject).filter(Subject.user_id == uid).all()
    notes_count = db.query(GeneratedNote).filter(GeneratedNote.user_id == uid).count()

    subject_breakdown = []
    for s in subjects:
        s_docs = db.query(UploadedDocument).filter(UploadedDocument.user_id == uid, UploadedDocument.subject_id == s.id).count()
        s_cards = db.query(Flashcard).filter(Flashcard.user_id == uid, Flashcard.subject_id == s.id).count()
        s_plans = db.query(StudyPlan).filter(StudyPlan.user_id == uid, StudyPlan.subject_id == s.id).all()
        hours = sum(float(p.completed_hours or 0) for p in s_plans)
        subject_breakdown.append(
            {
                "id": s.id,
                "name": s.name,
                "code": s.code,
                "color": s.color_hex,
                "documents": s_docs,
                "flashcards": s_cards,
                "hours": round(hours, 1),
            }
        )

    return {
        "cards": {
            "total_study_hours": total_study_hours,
            "documents_uploaded": docs_count,
            "quizzes_completed": quizzes_completed,
            "average_score": avg_score,
            "study_streak": streak,
            "flashcards_revised": flashcards_revised,
            "topics_studied": topics_studied,
            "notes_generated": notes_count,
        },
        "weekly_activity": weekly_activity,
        "recent_conversations": recent_conversations,
        "upcoming_tasks": upcoming_tasks,
        "upcoming_sessions": upcoming_sessions,
        "subject_breakdown": subject_breakdown,
    }
