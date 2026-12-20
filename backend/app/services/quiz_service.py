"""Quiz & Flashcard generation service (AI-powered with structured Demo Mode fallback)."""

import json
import re
from typing import Dict, List, Optional
from app.services.ai_service import AIService


def _extract_json_array(raw: str) -> Optional[List[Dict]]:
    if not raw:
        return None
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None


class QuizService:
    def __init__(self, ai_service: Optional[AIService] = None):
        self.ai = ai_service or AIService()

    def generate_quiz_questions(
        self,
        topic: str,
        difficulty: str,
        question_count: int,
        question_types: List[str],
        subject_name: Optional[str] = None,
        rag_context: str = "",
        provider: Optional[str] = None,
    ) -> Dict:
        chosen = self.ai.resolve_provider(provider)
        q_types = question_types or ["mcq", "true_false", "short_answer"]

        if chosen != "demo":
            prompt = (
                f"Generate exactly {question_count} exam quiz questions as a JSON array.\n"
                f"Subject: {subject_name or 'General'}\n"
                f"Topic: {topic}\n"
                f"Difficulty: {difficulty}\n"
                f"Allowed question_type values: {q_types}\n"
                "Each JSON object MUST have keys:\n"
                "- question_type ('mcq', 'true_false', or 'short_answer')\n"
                "- question_text (string)\n"
                "- options (array of 4 strings for mcq, ['True','False'] for true_false, null for short_answer)\n"
                "- correct_answer (exact option text for mcq/true_false, or concise model answer for short_answer)\n"
                "- explanation (clear 1-2 sentence explanation)\n"
                "- marks (1 for mcq/true_false, 2 for short_answer)\n"
                "- source_page (integer or null)\n"
            )
            if rag_context:
                prompt += f"\nBase questions strictly on this study material:\n{rag_context[:6000]}\n"

            res = self.ai.generate_raw_json(prompt, provider=chosen)
            parsed = _extract_json_array(res.get("content", ""))
            if parsed and len(parsed) >= 1:
                return {
                    "questions": parsed[:question_count],
                    "provider": res["provider"],
                    "is_demo": False,
                }

        # Deterministic, high-quality Demo Mode quiz questions
        questions = self._build_demo_questions(topic, difficulty, question_count, q_types, subject_name, rag_context)
        return {"questions": questions, "provider": "demo", "is_demo": True}

    def generate_flashcards(
        self,
        topic: str,
        count: int,
        subject_name: Optional[str] = None,
        source_text: str = "",
        provider: Optional[str] = None,
    ) -> Dict:
        chosen = self.ai.resolve_provider(provider)
        if chosen != "demo":
            prompt = (
                f"Generate exactly {count} concise study flashcards as a JSON array.\n"
                f"Subject: {subject_name or 'General'}\n"
                f"Topic: {topic}\n"
                "Each item MUST have keys: 'front_question' (string) and 'back_answer' (string).\n"
            )
            if source_text:
                prompt += f"\nUse these notes:\n{source_text[:6000]}\n"
            res = self.ai.generate_raw_json(prompt, provider=chosen)
            parsed = _extract_json_array(res.get("content", ""))
            if parsed:
                cards = [
                    {
                        "front_question": str(c.get("front_question", "")).strip(),
                        "back_answer": str(c.get("back_answer", "")).strip(),
                    }
                    for c in parsed[:count]
                    if c.get("front_question") and c.get("back_answer")
                ]
                if cards:
                    return {"cards": cards, "provider": res["provider"], "is_demo": False}

        cards = self._build_demo_flashcards(topic, count, subject_name, source_text)
        return {"cards": cards, "provider": "demo", "is_demo": True}

    def grade_attempt(self, questions: list, submitted_answers: Dict[str, str]) -> Dict:
        total_marks = 0.0
        score = 0.0
        correct_count = 0
        details = []

        for q in questions:
            marks = float(q.marks)
            total_marks += marks
            user_ans = (submitted_answers.get(str(q.id)) or "").strip()
            expected = (q.correct_answer or "").strip()
            is_correct = False
            earned = 0.0

            if q.question_type in ("mcq", "true_false"):
                is_correct = user_ans.lower() == expected.lower()
                if is_correct:
                    earned = marks
            else:
                # Keyword overlap scoring for short-answer questions
                exp_words = {w for w in re.findall(r"[a-zA-Z0-9]{4,}", expected.lower())}
                usr_words = {w for w in re.findall(r"[a-zA-Z0-9]{4,}", user_ans.lower())}
                if user_ans and exp_words:
                    ratio = len(exp_words & usr_words) / len(exp_words)
                    if ratio >= 0.45:
                        is_correct = True
                        earned = marks
                    elif ratio >= 0.25:
                        earned = round(marks * 0.5, 2)
                elif user_ans.lower() == expected.lower() and user_ans:
                    is_correct = True
                    earned = marks

            if is_correct:
                correct_count += 1
            score += earned
            details.append(
                {
                    "question_id": q.id,
                    "question_text": q.question_text,
                    "question_type": q.question_type,
                    "user_answer": user_ans,
                    "correct_answer": expected,
                    "is_correct": is_correct,
                    "marks_earned": earned,
                    "marks_total": marks,
                    "explanation": q.explanation,
                    "source_page": q.source_page,
                }
            )

        pct = round((score / total_marks) * 100, 2) if total_marks > 0 else 0.0
        if pct >= 85:
            summary = "Excellent mastery! You are well prepared on this topic—schedule a quick spaced revision."
        elif pct >= 65:
            summary = "Solid understanding. Review the explanations for missed items and retry in 2 days."
        else:
            summary = "Needs focused revision. Re-read the core notes or ask the AI Tutor for step-by-step examples."

        return {
            "score_obtained": round(score, 2),
            "total_marks": round(total_marks, 2),
            "percentage": pct,
            "correct_count": correct_count,
            "total_questions": len(questions),
            "feedback_summary": summary,
            "details": details,
        }

    def _build_demo_questions(
        self,
        topic: str,
        difficulty: str,
        count: int,
        q_types: List[str],
        subject_name: Optional[str],
        rag_context: str,
    ) -> List[Dict]:
        subj = subject_name or "General Studies"
        has_doc = bool(rag_context.strip())
        templates = [
            {
                "question_type": "mcq",
                "question_text": f"What is the primary goal of studying '{topic}' in {subj}?",
                "options": [
                    f"Applying structured principles of {topic} to solve problems accurately",
                    "Avoiding documentation and testing",
                    "Replacing all theoretical foundations with guesswork",
                    "Ignoring boundary conditions and constraints",
                ],
                "correct_answer": f"Applying structured principles of {topic} to solve problems accurately",
                "explanation": f"In {subj}, '{topic}' equips you with systematic rules and problem-solving guarantees.",
                "marks": 1,
                "source_page": 1 if has_doc else None,
            },
            {
                "question_type": "true_false",
                "question_text": f"True or False: Understanding edge cases and assumptions is essential when applying '{topic}' ({difficulty} level).",
                "options": ["True", "False"],
                "correct_answer": "True",
                "explanation": "Every academic concept has preconditions and boundary cases where naive application can fail.",
                "marks": 1,
                "source_page": 1 if has_doc else None,
            },
            {
                "question_type": "short_answer",
                "question_text": f"Briefly define '{topic}' and mention one key advantage or exam application.",
                "options": None,
                "correct_answer": f"{topic} is a structured concept in {subj} that improves clarity, accuracy, and systematic problem solving in exams and real applications.",
                "explanation": "A strong short answer states a concise definition plus one concrete benefit or example.",
                "marks": 2,
                "source_page": 1 if has_doc else None,
            },
            {
                "question_type": "mcq",
                "question_text": f"Which revision strategy helps retain '{topic}' longest before university exams?",
                "options": [
                    "Active recall with spaced flashcards and practice quizzes",
                    "Passive re-reading once the night before",
                    "Highlighting every single line on the page",
                    "Skipping worked examples",
                ],
                "correct_answer": "Active recall with spaced flashcards and practice quizzes",
                "explanation": "Active recall strengthens memory retrieval pathways far better than passive re-reading.",
                "marks": 1,
                "source_page": None,
            },
            {
                "question_type": "true_false",
                "question_text": f"True or False: Breaking '{topic}' into a small worked example can make complex {difficulty}-level problems easier to verify.",
                "options": ["True", "False"],
                "correct_answer": "True",
                "explanation": "Dry-running small examples exposes logic mistakes and reinforces each step.",
                "marks": 1,
                "source_page": None,
            },
        ]

        out: List[Dict] = []
        for i in range(count):
            desired = q_types[i % len(q_types)]
            matching = [t for t in templates if t["question_type"] == desired]
            chosen = dict(matching[i % len(matching)] if matching else templates[i % len(templates)])
            if i >= len(templates):
                chosen["question_text"] = f"[Q{i+1}] " + chosen["question_text"]
            out.append(chosen)
        return out

    def _build_demo_flashcards(
        self,
        topic: str,
        count: int,
        subject_name: Optional[str],
        source_text: str,
    ) -> List[Dict]:
        subj = subject_name or "General Studies"
        cards: List[Dict] = []

        # Pull real sentences from source notes when available!
        if source_text.strip():
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", source_text.replace("\n", " ")) if len(s.strip()) > 35]
            for idx, s in enumerate(sents[:count], start=1):
                cards.append(
                    {
                        "front_question": f"Key Concept #{idx} from '{topic}': Explain the core idea summarized here.",
                        "back_answer": s[:320],
                    }
                )

        defaults = [
            (f"Define '{topic}' in one clear sentence.", f"'{topic}' is a foundational concept in {subj} used to model, analyze, or solve structured domain problems."),
            (f"What problem does '{topic}' solve?", "It provides a repeatable, verifiable method where ad-hoc approaches would be error-prone or inefficient."),
            (f"List two key properties/rules of '{topic}'.", "1) Well-defined preconditions/inputs. 2) Predictable outputs or invariants that hold after each step."),
            (f"Name one common exam mistake with '{topic}'.", "Forgetting boundary/edge cases or skipping intermediate steps required for partial credit."),
            (f"How do you explain '{topic}' with an example?", "Start with a tiny 3-step input, trace every transition clearly, and verify the final result."),
            (f"What is a practical limitation of '{topic}'?", "Assumptions or scaling constraints can require trade-offs or an alternative method in specialized cases."),
        ]
        i = 0
        while len(cards) < count:
            q, a = defaults[i % len(defaults)]
            cards.append({"front_question": q, "back_answer": a})
            i += 1
        return cards[:count]
