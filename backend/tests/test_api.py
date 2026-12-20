"""End-to-end automated tests for StudyMate AI backend (all 7 modules + auth + RAG)."""

import io
import os
import sys
from datetime import date, timedelta
from pathlib import Path

# Configure isolated test DB BEFORE importing app
TEST_DB = Path(__file__).resolve().parent / "test_studymate.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["RATE_LIMIT_PER_MINUTE"] = "500"
os.environ["AI_RATE_LIMIT_PER_MINUTE"] = "200"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from pypdf import PdfWriter  # noqa: E402
from app.main import app  # noqa: E402


def _make_sample_text_pdf_bytes() -> bytes:
    """Create a valid minimal 2-page PDF with real extractable text."""
    # Hand-crafted minimal valid PDF with selectable text on 2 pages
    objects = []
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    objects.append(b"2 0 obj << /Type /Pages /Kids [3 0 R 6 0 R] /Count 2 >> endobj\n")
    objects.append(
        b"3 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> "
        b"/MediaBox [0 0 612 792] /Contents 5 0 R >> endobj\n"
    )
    objects.append(b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n")
    stream1 = (
        b"BT /F1 12 Tf 50 720 Td "
        b"(Chapter 1: Database Normalization. Boyce-Codd Normal Form BCNF requires every determinant to be a superkey.) Tj "
        b"0 -20 Td (Third Normal Form 3NF removes transitive dependencies to prevent update anomalies.) Tj ET"
    )
    objects.append(f"5 0 obj << /Length {len(stream1)} >> stream\n".encode() + stream1 + b"\nendstream endobj\n")
    objects.append(
        b"6 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> "
        b"/MediaBox [0 0 612 792] /Contents 7 0 R >> endobj\n"
    )
    stream2 = (
        b"BT /F1 12 Tf 50 720 Td "
        b"(Chapter 2: ACID Transactions. Atomicity ensures all-or-nothing execution. Consistency preserves integrity constraints.) Tj "
        b"0 -20 Td (Isolation separates concurrent transactions. Durability guarantees committed data survives crashes.) Tj ET"
    )
    objects.append(f"7 0 obj << /Length {len(stream2)} >> stream\n".encode() + stream2 + b"\nendstream endobj\n")

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode())
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode())
    buf.write(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode())
    return buf.getvalue()


def test_full_end_to_end_workflow():
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        h = r.json()
        assert h["status"] == "ok"
        assert h["providers_configured"]["openai"] is False
        assert h["providers_configured"]["demo"] is True

        # 2. Protected route rejects unauthenticated access
        assert client.get("/api/auth/me").status_code == 401

        # 3. Demo seeded login works
        r = client.post("/api/auth/login", json={"email": "student@studymate.ai", "password": "StudyMate@123"})
        assert r.status_code == 200, r.text

        # 4. New user registration + profile + logout
        reg = client.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Nair",
                "email": "priya@test.edu",
                "password": "StrongPassword123",
                "major": "Data Science",
                "year_of_study": "2nd Year",
            },
        )
        assert reg.status_code == 201, reg.text
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Duplicate email blocked
        dup = client.post(
            "/api/auth/register",
            json={"full_name": "Priya Dup", "email": "priya@test.edu", "password": "StrongPassword123"},
        )
        assert dup.status_code == 409

        # Profile update
        upd = client.put("/api/auth/profile", json={"daily_goal_minutes": 180, "preferred_provider": "demo"}, headers=headers)
        assert upd.status_code == 200
        assert upd.json()["daily_goal_minutes"] == 180

        # Provider status never exposes keys and accurately reports missing_key
        prov = client.get("/api/auth/providers", headers=headers)
        assert prov.status_code == 200
        statuses = {p["id"]: p for p in prov.json()["providers"]}
        assert statuses["openai"]["configured"] is False
        assert statuses["claude"]["configured"] is False
        assert statuses["gemini"]["configured"] is False
        assert statuses["demo"]["configured"] is True

        # 5. Missing API key provider MUST fail transparently (not pretend connected)
        fail_chat = client.post(
            "/api/chat/send",
            json={"message": "Explain BFS", "provider": "openai"},
            headers=headers,
        )
        assert fail_chat.status_code == 400
        assert "not connected" in fail_chat.json()["detail"].lower()

        # 6. AI Chat Tutor in Demo Mode + conversation history
        chat1 = client.post(
            "/api/chat/send",
            json={"message": "Explain Dijkstra step by step", "provider": "demo", "mode": "step_by_step"},
            headers=headers,
        )
        assert chat1.status_code == 200, chat1.text
        cid = chat1.json()["conversation"]["id"]
        assert chat1.json()["assistant_message"]["is_demo"] is True
        assert chat1.json()["assistant_message"]["is_grounded"] is False

        msgs = client.get(f"/api/chat/conversations/{cid}/messages", headers=headers)
        assert msgs.status_code == 200
        assert len(msgs.json()) == 2

        # 7. Upload PDF + Summarize + RAG Q&A with page references + Download notes
        pdf_bytes = _make_sample_text_pdf_bytes()
        up = client.post(
            "/api/documents/upload",
            files={"file": ("dbms_unit1.pdf", pdf_bytes, "application/pdf")},
            headers=headers,
        )
        assert up.status_code == 201, up.text
        doc = up.json()
        assert doc["page_count"] == 2
        assert doc["chunk_count"] >= 2
        assert doc["status"] == "indexed"
        doc_id = doc["id"]

        # Invalid file type rejected
        bad_up = client.post(
            "/api/documents/upload",
            files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
            headers=headers,
        )
        assert bad_up.status_code == 400

        # RAG Q&A returns grounded answer with Page 2 reference for ACID
        ask = client.post(
            f"/api/documents/{doc_id}/ask",
            json={"question": "What does Atomicity and Durability mean in ACID transactions?", "provider": "demo"},
            headers=headers,
        )
        assert ask.status_code == 200, ask.text
        ask_data = ask.json()
        assert ask_data["is_grounded"] is True
        assert ask_data["source_references"][0]["page_number"] == 2

        # Summarize & download notes
        summ = client.post(f"/api/documents/{doc_id}/summarize", headers=headers)
        assert summ.status_code == 200
        dl = client.get(f"/api/documents/{doc_id}/download-notes", headers=headers)
        assert dl.status_code == 200
        assert "StudyMate AI Notes" in dl.text

        # 8. AI Notes Generator (exam_16m grounded in doc)
        note = client.post(
            "/api/notes/generate",
            json={"topic": "ACID Properties", "note_type": "exam_16m", "document_id": doc_id, "provider": "demo"},
            headers=headers,
        )
        assert note.status_code == 201, note.text
        assert "16-Mark" in note.json()["content"]
        note_dl = client.get(f"/api/notes/{note.json()['id']}/download", headers=headers)
        assert note_dl.status_code == 200

        # 9. Quiz Generator & Submission grading
        qz = client.post(
            "/api/quizzes/generate",
            json={
                "topic": "Normalization",
                "difficulty": "medium",
                "question_count": 4,
                "question_types": ["mcq", "true_false", "short_answer"],
                "document_id": doc_id,
                "provider": "demo",
            },
            headers=headers,
        )
        assert qz.status_code == 201, qz.text
        quiz = qz.json()
        assert len(quiz["questions"]) == 4

        ans_map = {}
        for q in quiz["questions"]:
            if q["question_type"] == "true_false":
                ans_map[str(q["id"])] = "True"
            elif q["question_type"] == "mcq":
                ans_map[str(q["id"])] = q["options"][0]
            else:
                ans_map[str(q["id"])] = "Normalization is a structured concept improving clarity, accuracy, and exam problem solving."

        sub = client.post(
            f"/api/quizzes/{quiz['id']}/submit",
            json={"answers": ans_map, "time_taken_seconds": 120},
            headers=headers,
        )
        assert sub.status_code == 200, sub.text
        assert sub.json()["total_questions"] == 4
        assert sub.json()["percentage"] >= 0

        # 10. Flashcards generate + review
        fc_gen = client.post(
            "/api/flashcards/generate",
            json={"topic": "ACID Transactions", "count": 4, "document_id": doc_id, "provider": "demo"},
            headers=headers,
        )
        assert fc_gen.status_code == 201, fc_gen.text
        card_id = fc_gen.json()["cards"][0]["id"]
        rev = client.post(f"/api/flashcards/{card_id}/review", json={"difficulty": "easy"}, headers=headers)
        assert rev.status_code == 200
        assert rev.json()["review_count"] == 1
        assert rev.json()["mastery_score"] >= 85

        # 11. Study Planner (subjects, plans, sessions, auto schedule)
        subj = client.post("/api/planner/subjects", json={"name": "Computer Networks", "code": "CS304", "color_hex": "#EC4899"}, headers=headers)
        assert subj.status_code == 201
        sid = subj.json()["id"]

        plan = client.post(
            "/api/planner/plans",
            json={"title": "Finish TCP/IP Lab", "subject_id": sid, "target_hours": 3, "priority": "high", "deadline": (date.today() + timedelta(days=5)).isoformat()},
            headers=headers,
        )
        assert plan.status_code == 201
        upd_plan = client.patch(f"/api/planner/plans/{plan.json()['id']}", json={"completed_hours": 1.5}, headers=headers)
        assert upd_plan.status_code == 200

        sched = client.post(
            "/api/planner/generate-revision-schedule",
            json={
                "subject_id": sid,
                "exam_date": (date.today() + timedelta(days=7)).isoformat(),
                "topics": ["OSI Model", "TCP Congestion Control", "Routing"],
                "daily_minutes": 60,
            },
            headers=headers,
        )
        assert sched.status_code == 201
        assert len(sched.json()["sessions_created"]) == 4  # 3 topics + 1 mock recap

        # 12. Performance Analytics Dashboard
        dash = client.get("/api/analytics/dashboard", headers=headers)
        assert dash.status_code == 200, dash.text
        cards = dash.json()["cards"]
        assert cards["documents_uploaded"] == 1
        assert cards["quizzes_completed"] == 1
        assert cards["flashcards_revised"] == 1
        assert cards["notes_generated"] >= 2
        assert len(dash.json()["weekly_activity"]) == 7

        # 13. Logout
        assert client.post("/api/auth/logout", headers=headers).status_code == 200

        # Cleanup uploaded file
        client.delete(f"/api/documents/{doc_id}", headers=headers)

    # Cleanup test DB (dispose SQLAlchemy pool first on Windows)
    from app.database import engine
    engine.dispose()
    if TEST_DB.exists():
        TEST_DB.unlink()
