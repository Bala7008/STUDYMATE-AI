"""Study Planner & Subjects routes: goals, sessions, deadlines, and auto revision schedules."""

from datetime import date, datetime, time, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import StudyPlan, StudySession, Subject, User
from app.models.schemas import (
    RevisionScheduleRequest,
    StudyPlanCreate,
    StudyPlanUpdate,
    StudySessionCreate,
    StudySessionUpdate,
    SubjectCreate,
    SubjectOut,
)
from app.security import get_current_user
from app.services.progress_service import record_progress

router = APIRouter(prefix="/api/planner", tags=["Study Planner"])


# -------- Subjects --------
@router.get("/subjects", response_model=List[SubjectOut])
def list_subjects(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [
        SubjectOut.model_validate(s)
        for s in db.query(Subject).filter(Subject.user_id == current_user.id).order_by(Subject.name).all()
    ]


@router.post("/subjects", response_model=SubjectOut, status_code=201)
def create_subject(
    payload: SubjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Subject)
        .filter(Subject.user_id == current_user.id, Subject.name == payload.name.strip())
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Subject already exists.")
    subj = Subject(
        user_id=current_user.id,
        name=payload.name.strip(),
        code=(payload.code or "").strip() or None,
        color_hex=payload.color_hex,
        description=payload.description,
        target_grade=payload.target_grade,
    )
    db.add(subj)
    db.commit()
    db.refresh(subj)
    return SubjectOut.model_validate(subj)


@router.delete("/subjects/{subject_id}")
def delete_subject(
    subject_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    subj = db.query(Subject).filter(Subject.id == subject_id, Subject.user_id == current_user.id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found.")
    db.delete(subj)
    db.commit()
    return {"message": "Subject deleted."}


# -------- Study Plans --------
@router.get("/plans")
def list_plans(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    plans = (
        db.query(StudyPlan)
        .filter(StudyPlan.user_id == current_user.id)
        .order_by(StudyPlan.deadline.asc().nulls_last(), StudyPlan.created_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "subject_id": p.subject_id,
            "title": p.title,
            "description": p.description,
            "goal_type": p.goal_type,
            "target_hours": float(p.target_hours),
            "completed_hours": float(p.completed_hours),
            "priority": p.priority,
            "status": p.status,
            "deadline": p.deadline.isoformat() if p.deadline else None,
            "created_at": p.created_at,
        }
        for p in plans
    ]


@router.post("/plans", status_code=201)
def create_plan(
    payload: StudyPlanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = StudyPlan(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        title=payload.title.strip(),
        description=payload.description,
        goal_type=payload.goal_type,
        target_hours=payload.target_hours,
        completed_hours=0.0,
        priority=payload.priority,
        status="pending",
        deadline=payload.deadline,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return {
        "id": plan.id,
        "subject_id": plan.subject_id,
        "title": plan.title,
        "description": plan.description,
        "goal_type": plan.goal_type,
        "target_hours": float(plan.target_hours),
        "completed_hours": float(plan.completed_hours),
        "priority": plan.priority,
        "status": plan.status,
        "deadline": plan.deadline.isoformat() if plan.deadline else None,
    }


@router.patch("/plans/{plan_id}")
def update_plan(
    plan_id: int,
    payload: StudyPlanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(StudyPlan).filter(StudyPlan.id == plan_id, StudyPlan.user_id == current_user.id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found.")
    if payload.title is not None:
        plan.title = payload.title.strip()
    if payload.description is not None:
        plan.description = payload.description
    if payload.completed_hours is not None:
        delta = payload.completed_hours - float(plan.completed_hours or 0)
        plan.completed_hours = payload.completed_hours
        if delta > 0:
            record_progress(db, current_user.id, study_minutes=int(delta * 60))
        if plan.completed_hours >= float(plan.target_hours):
            plan.status = "completed"
    if payload.status is not None:
        plan.status = payload.status
    if payload.priority is not None:
        plan.priority = payload.priority
    if payload.deadline is not None:
        plan.deadline = payload.deadline
    db.commit()
    db.refresh(plan)
    return {
        "id": plan.id,
        "title": plan.title,
        "status": plan.status,
        "completed_hours": float(plan.completed_hours),
        "target_hours": float(plan.target_hours),
        "priority": plan.priority,
        "deadline": plan.deadline.isoformat() if plan.deadline else None,
    }


@router.delete("/plans/{plan_id}")
def delete_plan(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(StudyPlan).filter(StudyPlan.id == plan_id, StudyPlan.user_id == current_user.id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found.")
    db.delete(plan)
    db.commit()
    return {"message": "Study plan deleted."}


# -------- Study Sessions --------
@router.get("/sessions")
def list_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(StudySession)
        .filter(StudySession.user_id == current_user.id)
        .order_by(StudySession.scheduled_start.asc())
        .all()
    )
    return [
        {
            "id": s.id,
            "subject_id": s.subject_id,
            "study_plan_id": s.study_plan_id,
            "title": s.title,
            "session_type": s.session_type,
            "scheduled_start": s.scheduled_start.isoformat(),
            "scheduled_end": s.scheduled_end.isoformat(),
            "duration_minutes": s.duration_minutes,
            "status": s.status,
            "notes": s.notes,
        }
        for s in rows
    ]


@router.post("/sessions", status_code=201)
def create_session(
    payload: StudySessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    end_dt = payload.scheduled_start + timedelta(minutes=payload.duration_minutes)
    sess = StudySession(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        study_plan_id=payload.study_plan_id,
        title=payload.title.strip(),
        session_type=payload.session_type,
        scheduled_start=payload.scheduled_start,
        scheduled_end=end_dt,
        duration_minutes=payload.duration_minutes,
        status="scheduled",
        notes=payload.notes,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return {
        "id": sess.id,
        "title": sess.title,
        "session_type": sess.session_type,
        "scheduled_start": sess.scheduled_start.isoformat(),
        "scheduled_end": sess.scheduled_end.isoformat(),
        "duration_minutes": sess.duration_minutes,
        "status": sess.status,
    }


@router.patch("/sessions/{session_id}")
def update_session(
    session_id: int,
    payload: StudySessionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = db.query(StudySession).filter(StudySession.id == session_id, StudySession.user_id == current_user.id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")
    old_status = sess.status
    if payload.status is not None:
        sess.status = payload.status
    if payload.notes is not None:
        sess.notes = payload.notes
    db.commit()
    if old_status != "completed" and sess.status == "completed":
        record_progress(db, current_user.id, study_minutes=sess.duration_minutes, topics_studied=1)
    return {"id": sess.id, "status": sess.status, "duration_minutes": sess.duration_minutes}


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sess = db.query(StudySession).filter(StudySession.id == session_id, StudySession.user_id == current_user.id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")
    db.delete(sess)
    db.commit()
    return {"message": "Session deleted."}


@router.post("/generate-revision-schedule", status_code=201)
def generate_revision_schedule(
    payload: RevisionScheduleRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    days_left = max(1, (payload.exam_date - today).days)
    topics = [t.strip() for t in payload.topics if t.strip()]
    if not topics:
        raise HTTPException(status_code=400, detail="Provide at least one topic.")

    created = []
    # Spread topics evenly before exam date + final mock revision day
    for i, topic in enumerate(topics):
        offset = min(days_left - 1, int((i / max(len(topics), 1)) * max(days_left - 1, 1)))
        day = today + timedelta(days=offset)
        start_dt = datetime.combine(day, time(17, 0))
        end_dt = start_dt + timedelta(minutes=payload.daily_minutes)
        s = StudySession(
            user_id=current_user.id,
            subject_id=payload.subject_id,
            title=f"Revise: {topic}",
            session_type="revision",
            scheduled_start=start_dt,
            scheduled_end=end_dt,
            duration_minutes=payload.daily_minutes,
            status="scheduled",
            notes=f"Auto-scheduled revision before exam on {payload.exam_date.isoformat()}",
        )
        db.add(s)
        db.flush()
        created.append(
            {
                "id": s.id,
                "title": s.title,
                "scheduled_start": s.scheduled_start.isoformat(),
                "duration_minutes": s.duration_minutes,
                "session_type": s.session_type,
            }
        )
    # Add final mock test / recap session
    recap_day = today + timedelta(days=max(0, days_left - 1))
    recap_start = datetime.combine(recap_day, time(19, 0))
    recap = StudySession(
        user_id=current_user.id,
        subject_id=payload.subject_id,
        title="Final Mock Quiz & Weak-Topic Recap",
        session_type="quiz",
        scheduled_start=recap_start,
        scheduled_end=recap_start + timedelta(minutes=60),
        duration_minutes=60,
        status="scheduled",
        notes=f"Final check before exam ({payload.exam_date.isoformat()})",
    )
    db.add(recap)
    db.flush()
    created.append(
        {
            "id": recap.id,
            "title": recap.title,
            "scheduled_start": recap.scheduled_start.isoformat(),
            "duration_minutes": recap.duration_minutes,
            "session_type": recap.session_type,
        }
    )
    db.commit()
    return {"exam_date": payload.exam_date.isoformat(), "sessions_created": created}
