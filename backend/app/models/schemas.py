"""Pydantic v2 request and response validation schemas."""

from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


ProviderType = Literal["openai", "claude", "gemini", "demo"]
NoteType = Literal[
    "short", "detailed", "definitions", "key_points",
    "exam_2m", "exam_6m", "exam_12m", "exam_16m", "summary",
]
DifficultyType = Literal["easy", "medium", "hard"]


# ---------------- Auth & Users ----------------
class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=100)
    major: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[str] = Field(default=None, max_length=40)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=100)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    major: Optional[str] = Field(default=None, max_length=120)
    year_of_study: Optional[str] = Field(default=None, max_length=40)
    preferred_provider: Optional[ProviderType] = None
    daily_goal_minutes: Optional[int] = Field(default=None, ge=15, le=720)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    role: str
    major: Optional[str] = None
    year_of_study: Optional[str] = None
    preferred_provider: str
    avatar_initials: str
    daily_goal_minutes: int
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------- Subjects ----------------
class SubjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    code: Optional[str] = Field(default=None, max_length=24)
    color_hex: str = Field(default="#6366F1", pattern=r"^#[0-9A-Fa-f]{6}$")
    description: Optional[str] = Field(default=None, max_length=500)
    target_grade: Optional[str] = Field(default=None, max_length=10)


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: Optional[str] = None
    color_hex: str
    description: Optional[str] = None
    target_grade: Optional[str] = None
    created_at: datetime


# ---------------- Chat / AI Tutor ----------------
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=6000)
    conversation_id: Optional[int] = None
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    provider: Optional[ProviderType] = None
    mode: Literal["simple", "step_by_step", "examples", "exam_ready"] = "simple"


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    conversation_id: int
    role: str
    content: str
    provider: Optional[str] = None
    is_grounded: bool
    is_demo: bool
    source_references: Optional[List[Dict[str, Any]]] = None
    tokens_used: int
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    provider: str
    model_name: Optional[str] = None
    updated_at: datetime
    created_at: datetime


# ---------------- Documents & RAG ----------------
class DocumentAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    provider: Optional[ProviderType] = None


class DocumentExplainRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    provider: Optional[ProviderType] = None


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: Optional[int] = None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    page_count: int
    summary: Optional[str] = None
    chunk_count: int
    embedding_provider: str
    status: str
    error_message: Optional[str] = None
    created_at: datetime


# ---------------- Notes ----------------
class NoteGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    note_type: NoteType = "short"
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    provider: Optional[ProviderType] = None
    extra_instructions: Optional[str] = Field(default=None, max_length=600)


class NoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    title: str
    topic: str
    note_type: str
    content: str
    provider: str
    is_demo: bool
    created_at: datetime


# ---------------- Quizzes ----------------
class QuizGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    difficulty: DifficultyType = "medium"
    question_count: int = Field(default=5, ge=3, le=15)
    question_types: List[Literal["mcq", "true_false", "short_answer"]] = Field(
        default_factory=lambda: ["mcq", "true_false", "short_answer"]
    )
    provider: Optional[ProviderType] = None


class QuizSubmitRequest(BaseModel):
    answers: Dict[str, str]
    time_taken_seconds: int = Field(default=60, ge=0, le=14400)


# ---------------- Flashcards ----------------
class FlashcardGenerateRequest(BaseModel):
    topic: str = Field(..., min_length=2, max_length=200)
    deck_name: Optional[str] = Field(default=None, max_length=150)
    count: int = Field(default=6, ge=2, le=20)
    subject_id: Optional[int] = None
    document_id: Optional[int] = None
    source_notes: Optional[str] = Field(default=None, max_length=8000)
    provider: Optional[ProviderType] = None


class FlashcardCreateRequest(BaseModel):
    deck_name: str = Field(default="General Revision", max_length=150)
    front_question: str = Field(..., min_length=2, max_length=1500)
    back_answer: str = Field(..., min_length=2, max_length=3000)
    subject_id: Optional[int] = None


class FlashcardReviewRequest(BaseModel):
    difficulty: Literal["easy", "medium", "hard"]


# ---------------- Study Planner ----------------
class StudyPlanCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    subject_id: Optional[int] = None
    goal_type: Literal["daily", "weekly", "exam_prep", "assignment", "revision"] = "weekly"
    target_hours: float = Field(default=2.0, gt=0, le=200)
    priority: Literal["low", "medium", "high"] = "medium"
    deadline: Optional[date] = None


class StudyPlanUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=1000)
    completed_hours: Optional[float] = Field(default=None, ge=0, le=500)
    status: Optional[Literal["pending", "in_progress", "completed", "overdue"]] = None
    priority: Optional[Literal["low", "medium", "high"]] = None
    deadline: Optional[date] = None


class StudySessionCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    subject_id: Optional[int] = None
    study_plan_id: Optional[int] = None
    session_type: Literal["focus", "revision", "quiz", "reading", "notes"] = "focus"
    scheduled_start: datetime
    duration_minutes: int = Field(default=45, ge=15, le=480)
    notes: Optional[str] = Field(default=None, max_length=1000)


class StudySessionUpdate(BaseModel):
    status: Optional[Literal["scheduled", "completed", "missed", "cancelled"]] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class RevisionScheduleRequest(BaseModel):
    subject_id: Optional[int] = None
    exam_date: date
    topics: List[str] = Field(..., min_length=1, max_length=20)
    daily_minutes: int = Field(default=90, ge=30, le=360)
