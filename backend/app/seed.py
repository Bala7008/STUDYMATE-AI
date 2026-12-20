"""Idempotent demo account & sample dataset seeder."""

from datetime import date, datetime, time, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.entities import (
    Conversation,
    Flashcard,
    GeneratedNote,
    Message,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    StudyPlan,
    StudySession,
    Subject,
    User,
    UserProgress,
)
from app.security import hash_password


def seed_demo_data(db: Session) -> None:
    """Create demo student account + starter data if not already present."""
    demo_email = "student@studymate.ai"
    if db.query(User).filter(User.email == demo_email).first():
        return

    user = User(
        full_name="Aarav Sharma",
        email=demo_email,
        password_hash=hash_password("StudyMate@123"),
        role="student",
        major="Computer Science",
        year_of_study="3rd Year",
        preferred_provider="demo",
        avatar_initials="AS",
        daily_goal_minutes=150,
    )
    db.add(user)
    db.flush()

    subjects_spec = [
        ("Data Structures & Algorithms", "CS301", "#6366F1", "Trees, graphs, dynamic programming, and complexity analysis", "A+"),
        ("Database Management Systems", "CS302", "#06B6D4", "Relational algebra, normalization, indexing, and transactions", "A"),
        ("Operating Systems", "CS303", "#10B981", "Processes, scheduling, deadlocks, memory, and file systems", "A"),
        ("Machine Learning", "CS401", "#F59E0B", "Supervised learning, optimization, and evaluation metrics", "A+"),
    ]
    subj_map = {}
    for name, code, color, desc, grade in subjects_spec:
        s = Subject(user_id=user.id, name=name, code=code, color_hex=color, description=desc, target_grade=grade)
        db.add(s)
        db.flush()
        subj_map[code] = s

    # Sample conversation
    conv = Conversation(
        user_id=user.id,
        subject_id=subj_map["CS301"].id,
        title="Dijkstra vs Bellman-Ford Explained",
        provider="demo",
        model_name="demo-tutor-v1",
    )
    db.add(conv)
    db.flush()
    db.add(
        Message(
            conversation_id=conv.id,
            role="user",
            content="Explain the difference between Dijkstra and Bellman-Ford algorithms simply.",
            provider="demo",
            is_demo=True,
            tokens_used=12,
        )
    )
    db.add(
        Message(
            conversation_id=conv.id,
            role="assistant",
            content=(
                "**[DEMO MODE · General AI Study Guide]**\n\n"
                "Both compute shortest paths from a single source vertex:\n"
                "- **Dijkstra's Algorithm:** Uses a greedy priority queue (`O((V+E) log V)`). Fast, but **fails on negative edge weights**.\n"
                "- **Bellman-Ford Algorithm:** Relaxes every edge `V-1` times (`O(VE)`). Handles negative weights and **detects negative cycles**.\n\n"
                "*Rule of thumb:* Use Dijkstra when weights are non-negative; use Bellman-Ford if negative weights may exist."
            ),
            provider="demo",
            is_demo=True,
            is_grounded=False,
            tokens_used=74,
        )
    )

    # Sample generated note
    db.add(
        GeneratedNote(
            user_id=user.id,
            subject_id=subj_map["CS302"].id,
            title="BCNF Normalization (6M)",
            topic="BCNF Normalization",
            note_type="exam_6m",
            content=(
                "## BCNF (Boyce-Codd Normal Form) — 6-Mark Answer\n"
                "### Definition\nA relation R is in **BCNF** if for every non-trivial functional dependency `X → Y`, **X is a superkey** of R.\n\n"
                "### Why BCNF Matters\n- Eliminates redundancy caused by non-key determinants.\n"
                "- Strictly stronger than 3NF (every BCNF schema is in 3NF).\n\n"
                "### Trade-off\nBCNF guarantees lossless-join decomposition but may not always preserve every functional dependency."
            ),
            provider="demo",
            is_demo=True,
        )
    )

    # Sample quiz + attempt
    quiz = Quiz(
        user_id=user.id,
        subject_id=subj_map["CS301"].id,
        title="Graph Algorithms Quick Check (Medium Quiz)",
        topic="Graph Algorithms",
        difficulty="medium",
        question_count=3,
        question_types=["mcq", "true_false", "short_answer"],
        provider="demo",
        is_demo=True,
    )
    db.add(quiz)
    db.flush()
    db.add_all(
        [
            QuizQuestion(
                quiz_id=quiz.id,
                question_index=1,
                question_type="mcq",
                question_text="Which algorithm handles negative edge weights and detects negative cycles?",
                options_json=["Dijkstra", "Bellman-Ford", "Prim's MST", "BFS"],
                correct_answer="Bellman-Ford",
                explanation="Bellman-Ford relaxes all edges V-1 times and checks one extra pass to catch negative cycles.",
                marks=1,
            ),
            QuizQuestion(
                quiz_id=quiz.id,
                question_index=2,
                question_type="true_false",
                question_text="BFS finds shortest paths in unweighted graphs.",
                options_json=["True", "False"],
                correct_answer="True",
                explanation="BFS explores vertices level by level, guaranteeing minimum edge count.",
                marks=1,
            ),
            QuizQuestion(
                quiz_id=quiz.id,
                question_index=3,
                question_type="short_answer",
                question_text="State the time complexity of Dijkstra using a binary heap.",
                options_json=None,
                correct_answer="O((V + E) log V)",
                explanation="Each vertex/edge relaxation triggers binary heap operations taking log V time.",
                marks=2,
            ),
        ]
    )
    db.add(
        QuizAttempt(
            quiz_id=quiz.id,
            user_id=user.id,
            answers_json={"1": "Bellman-Ford", "2": "True", "3": "O((V + E) log V)"},
            score_obtained=3.5,
            total_marks=4.0,
            percentage=87.5,
            correct_count=3,
            total_questions=3,
            time_taken_seconds=185,
            feedback_summary="Great foundation in graph shortest paths!",
        )
    )

    # Sample flashcards
    cards = [
        (subj_map["CS301"].id, "Graph Theory", "When does Dijkstra's algorithm fail?", "When the graph has negative-weight edges, because settled nodes are never revisited.", "medium", 2, 70),
        (subj_map["CS302"].id, "Normalization", "What defines Boyce-Codd Normal Form (BCNF)?", "For every non-trivial FD X → Y, X must be a superkey of the relation.", "easy", 4, 92),
        (subj_map["CS303"].id, "Deadlocks", "List the four Coffman conditions for deadlock.", "Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait.", "easy", 3, 88),
        (subj_map["CS401"].id, "Optimization", "What happens when the learning rate is too large in gradient descent?", "Updates overshoot the minimum and the loss can oscillate or diverge.", "hard", 1, 45),
    ]
    for sid, deck, q, a, diff, rev, mastery in cards:
        db.add(
            Flashcard(
                user_id=user.id,
                subject_id=sid,
                deck_name=deck,
                front_question=q,
                back_answer=a,
                difficulty=diff,
                review_count=rev,
                mastery_score=mastery,
                last_reviewed_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )

    # Sample study plans
    today = date.today()
    plans = [
        (subj_map["CS301"].id, "Master Graph Algorithms", "Revise BFS, DFS, Dijkstra, MST, and solve 15 problems.", "exam_prep", 8.0, 4.5, "high", "in_progress", today + timedelta(days=4)),
        (subj_map["CS302"].id, "Normalization & ACID Revision", "Cover 1NF through BCNF plus isolation levels.", "revision", 5.0, 2.0, "high", "in_progress", today + timedelta(days=6)),
        (subj_map["CS303"].id, "CPU Scheduling Lab Sheet", "Compare FCFS, SJF, Round Robin, and MLFQ.", "assignment", 4.0, 4.0, "medium", "completed", today + timedelta(days=1)),
        (subj_map["CS401"].id, "Gradient Descent Derivation", "Prepare 12-mark and 16-mark derivations.", "exam_prep", 6.0, 1.5, "medium", "pending", today + timedelta(days=9)),
    ]
    for sid, title, desc, gtype, target, comp, prio, status, dl in plans:
        db.add(
            StudyPlan(
                user_id=user.id,
                subject_id=sid,
                title=title,
                description=desc,
                goal_type=gtype,
                target_hours=target,
                completed_hours=comp,
                priority=prio,
                status=status,
                deadline=dl,
            )
        )

    # Sample study sessions
    db.add_all(
        [
            StudySession(
                user_id=user.id,
                subject_id=subj_map["CS301"].id,
                title="Dijkstra & Heap Dry Runs",
                session_type="focus",
                scheduled_start=datetime.combine(today, time(9, 0)),
                scheduled_end=datetime.combine(today, time(10, 0)),
                duration_minutes=60,
                status="completed",
            ),
            StudySession(
                user_id=user.id,
                subject_id=subj_map["CS302"].id,
                title="BCNF Decomposition Practice",
                session_type="revision",
                scheduled_start=datetime.combine(today, time(16, 0)),
                scheduled_end=datetime.combine(today, time(17, 0)),
                duration_minutes=60,
                status="scheduled",
            ),
            StudySession(
                user_id=user.id,
                subject_id=subj_map["CS401"].id,
                title="Gradient Descent Flashcard Drill",
                session_type="quiz",
                scheduled_start=datetime.combine(today + timedelta(days=1), time(10, 30)),
                scheduled_end=datetime.combine(today + timedelta(days=1), time(11, 15)),
                duration_minutes=45,
                status="scheduled",
            ),
        ]
    )

    # 7-day activity history for analytics charts
    weekly = [
        (6, 75, 1, 78.0, 12, 2, 0, 1, 1),
        (5, 110, 1, 82.0, 18, 3, 1, 1, 2),
        (4, 95, 2, 85.0, 20, 3, 0, 2, 3),
        (3, 140, 1, 88.0, 25, 4, 1, 2, 4),
        (2, 120, 2, 91.0, 15, 3, 0, 1, 5),
        (1, 135, 1, 86.0, 22, 4, 1, 2, 6),
        (0, 90, 1, 87.5, 14, 2, 0, 1, 7),
    ]
    for offset, mins, qc, avg_s, fc, tops, docs, notes, streak in weekly:
        db.add(
            UserProgress(
                user_id=user.id,
                activity_date=today - timedelta(days=offset),
                study_minutes=mins,
                quizzes_completed=qc,
                avg_quiz_score=avg_s,
                flashcards_revised=fc,
                topics_studied=tops,
                documents_processed=docs,
                notes_generated=notes,
                streak_count=streak,
            )
        )

    db.commit()
