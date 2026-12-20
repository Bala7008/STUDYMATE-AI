"""Authentication, profile management, and AI provider status routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.entities import Subject, User
from app.models.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UserOut,
    UserProfileUpdate,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    make_initials,
    verify_password,
)
from app.services.ai_service import AIService

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
ai_service = AIService()


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        major=(payload.major or "").strip() or None,
        year_of_study=(payload.year_of_study or "").strip() or None,
        preferred_provider="demo",
        avatar_initials=make_initials(payload.full_name),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Starter subjects so new students have an inviting workspace immediately
    starter = [
        ("Computer Science Fundamentals", "CS101", "#6366F1"),
        ("Database Management Systems", "CS202", "#06B6D4"),
    ]
    for name, code, color in starter:
        db.add(Subject(user_id=user.id, name=name, code=code, color_hex=color))
    db.commit()

    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated.")
    token = create_access_token(user.id, user.email)
    return AuthResponse(access_token=token, user=UserOut.model_validate(user))


@router.post("/logout")
def logout():
    # Stateless JWT logout; client clears token securely from storage
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=UserOut)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
        current_user.avatar_initials = make_initials(current_user.full_name)
    if payload.major is not None:
        current_user.major = payload.major.strip() or None
    if payload.year_of_study is not None:
        current_user.year_of_study = payload.year_of_study.strip() or None
    if payload.preferred_provider is not None:
        current_user.preferred_provider = payload.preferred_provider
    if payload.daily_goal_minutes is not None:
        current_user.daily_goal_minutes = payload.daily_goal_minutes
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.get("/providers")
def list_providers(current_user: User = Depends(get_current_user)):
    return {
        "default_provider": current_user.preferred_provider,
        "providers": ai_service.get_provider_status(),
    }
