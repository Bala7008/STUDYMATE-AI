"""Unified AI provider abstraction layer with transparent Demo Mode."""

import re
from typing import Dict, List, Optional
from app.config import get_settings
from app.services.openai_service import OpenAIService, ProviderError
from app.services.claude_service import ClaudeService
from app.services.gemini_service import GeminiService


class AIService:
    def __init__(self):
        self.settings = get_settings()
        self.openai = OpenAIService()
        self.claude = ClaudeService()
        self.gemini = GeminiService()

    def get_provider_status(self) -> List[Dict]:
        """Return safe connection status (NEVER returns API keys)."""
        return [
            {
                "id": "demo",
                "name": "Demo Mode (Local)",
                "configured": True,
                "status": "ready",
                "model": "demo-tutor-v1",
                "description": "Structured offline responses using uploaded documents or built-in study templates. Clearly labeled as Demo Mode.",
            },
            {
                "id": "openai",
                "name": "OpenAI",
                "configured": self.openai.is_configured(),
                "status": "connected" if self.openai.is_configured() else "missing_key",
                "model": self.settings.OPENAI_MODEL,
                "description": "GPT models via OPENAI_API_KEY in server .env",
            },
            {
                "id": "claude",
                "name": "Anthropic Claude",
                "configured": self.claude.is_configured(),
                "status": "connected" if self.claude.is_configured() else "missing_key",
                "model": self.settings.ANTHROPIC_MODEL,
                "description": "Claude models via ANTHROPIC_API_KEY in server .env",
            },
            {
                "id": "gemini",
                "name": "Google Gemini",
                "configured": self.gemini.is_configured(),
                "status": "connected" if self.gemini.is_configured() else "missing_key",
                "model": self.settings.GEMINI_MODEL,
                "description": "Gemini models via GEMINI_API_KEY in server .env",
            },
        ]

    def resolve_provider(self, requested: Optional[str]) -> str:
        choice = (requested or self.settings.DEFAULT_AI_PROVIDER or "demo").lower()
        if choice not in ("openai", "claude", "gemini", "demo"):
            return "demo"
        return choice

    def generate_chat(
        self,
        messages: List[Dict[str, str]],
        provider: Optional[str] = None,
        subject_name: Optional[str] = None,
        mode: str = "simple",
        rag_context: str = "",
        source_refs: Optional[List[Dict]] = None,
    ) -> Dict:
        chosen = self.resolve_provider(provider)
        system_prompt = self._build_tutor_system_prompt(subject_name, mode, rag_context)

        if chosen == "demo":
            last_user = messages[-1]["content"] if messages else ""
            content = self._demo_tutor_response(last_user, subject_name, mode, rag_context, source_refs or [])
            return {
                "content": content,
                "provider": "demo",
                "model": "demo-tutor-v1",
                "tokens_used": max(20, len(content.split())),
                "is_demo": True,
                "is_grounded": bool(rag_context.strip()),
                "source_references": source_refs or [],
            }

        client = {"openai": self.openai, "claude": self.claude, "gemini": self.gemini}[chosen]
        if not client.is_configured():
            # Do NOT pretend the provider is connected! Raise explicit error.
            raise ProviderError(
                chosen,
                f"{chosen.title()} is not connected (missing server API key in .env). "
                "Add the API key on the backend or explicitly select Demo Mode.",
                status_code=400,
            )

        result = client.chat(messages=messages, system_prompt=system_prompt)
        result["is_grounded"] = bool(rag_context.strip())
        result["source_references"] = source_refs or []
        return result

    def generate_notes(
        self,
        topic: str,
        note_type: str,
        provider: Optional[str] = None,
        subject_name: Optional[str] = None,
        rag_context: str = "",
        extra_instructions: str = "",
    ) -> Dict:
        chosen = self.resolve_provider(provider)
        label_map = {
            "short": "Short Revision Notes (concise bullet points)",
            "detailed": "Detailed Study Notes (comprehensive with subheadings and examples)",
            "definitions": "Important Definitions (glossary style, bold terms, concise meanings)",
            "key_points": "Key Exam Takeaways (high-yield bullet list + memory tips)",
            "exam_2m": "2-Mark University Exam Answer (2-4 crisp sentences with exact keywords)",
            "exam_6m": "6-Mark University Exam Answer (definition, 4-5 structured points, brief example)",
            "exam_12m": "12-Mark University Exam Answer (intro, detailed sections, diagram/flow outline, example, summary)",
            "exam_16m": "16-Mark University Exam Answer (comprehensive essay: intro, core principles, step-by-step analysis, ASCII diagram, comparison/application, advantages/limitations, conclusion)",
            "summary": "Chapter / Document Summary (core thesis, section highlights, exam takeaways)",
        }
        format_desc = label_map.get(note_type, "Structured Study Notes")

        if chosen == "demo":
            content = self._demo_notes_response(topic, note_type, format_desc, subject_name, rag_context)
            return {
                "content": content,
                "provider": "demo",
                "model": "demo-notes-v1",
                "is_demo": True,
                "tokens_used": max(40, len(content.split())),
            }

        client = {"openai": self.openai, "claude": self.claude, "gemini": self.gemini}[chosen]
        if not client.is_configured():
            raise ProviderError(
                chosen,
                f"{chosen.title()} API key is missing in server .env. Select Demo Mode or configure the key.",
                status_code=400,
            )

        prompt = (
            f"Create {format_desc} for a college student.\n"
            f"Subject: {subject_name or 'General Studies'}\n"
            f"Topic: {topic}\n"
        )
        if extra_instructions:
            prompt += f"Extra instructions: {extra_instructions}\n"
        if rag_context:
            prompt += (
                "\nUse the following uploaded document excerpts as primary source context "
                "and cite page numbers where relevant:\n"
                f"{rag_context}\n"
            )
        prompt += "\nWrite clearly in clean Markdown. Keep explanations student-friendly and exam-ready."

        result = client.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="You are StudyMate AI, an expert college tutor crafting clear, accurate, exam-ready notes.",
            max_tokens=1800,
        )
        return result

    def summarize_document(self, filename: str, extracted_text: str, provider: Optional[str] = None) -> Dict:
        snippet = extracted_text[:10000]
        chosen = self.resolve_provider(provider)
        if chosen != "demo":
            client = {"openai": self.openai, "claude": self.claude, "gemini": self.gemini}[chosen]
            if client.is_configured():
                try:
                    return client.chat(
                        messages=[
                            {
                                "role": "user",
                                "content": (
                                    f"Summarize the following study document '{filename}' for college exam revision. "
                                    "Include: 1) Overview, 2) Main Topics / Chapters, 3) Key Definitions & Concepts, "
                                    "4) Likely Exam Questions.\n\n"
                                    f"{snippet}"
                                ),
                            }
                        ],
                        system_prompt="You are StudyMate AI, summarizing uploaded academic PDFs accurately.",
                        max_tokens=1000,
                    )
                except ProviderError:
                    pass

        # Deterministic extractive summary in Demo Mode / offline fallback
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", extracted_text.replace("\n", " ")) if len(s.strip()) > 35]
        highlights = sentences[:5] if sentences else ["Document text extracted successfully. Ask questions below to inspect specific pages."]
        word_count = len(extracted_text.split())
        bullets = "\n".join(f"- {s[:260]}" for s in highlights)
        content = (
            f"### Document Summary (Demo Mode — Extractive)\n"
            f"**File:** `{filename}` · **Approx. Words:** {word_count}\n\n"
            f"#### Key Extracted Highlights\n{bullets}\n\n"
            f"#### Suggested Next Steps\n"
            f"- Use **Ask Document** for page-referenced RAG Q&A.\n"
            f"- Generate **2/6/12/16-mark notes**, **quizzes**, or **flashcards** directly from this PDF.\n"
            f"- *Configure OpenAI, Claude, or Gemini API keys in `.env` for deeper abstractive synthesis.*"
        )
        return {
            "content": content,
            "provider": "demo",
            "model": "demo-extractive-v1",
            "is_demo": True,
            "tokens_used": len(content.split()),
        }

    def generate_raw_json(self, prompt: str, provider: Optional[str] = None) -> Dict:
        chosen = self.resolve_provider(provider)
        if chosen == "demo":
            return {"content": "", "provider": "demo", "is_demo": True}
        client = {"openai": self.openai, "claude": self.claude, "gemini": self.gemini}[chosen]
        if not client.is_configured():
            raise ProviderError(
                chosen,
                f"{chosen.title()} API key is missing in server .env. Select Demo Mode or configure the key.",
                status_code=400,
            )
        return client.chat(
            messages=[{"role": "user", "content": prompt}],
            system_prompt="Respond strictly with valid JSON only. No markdown fences or commentary.",
            temperature=0.35,
            max_tokens=2000,
        )

    def _build_tutor_system_prompt(self, subject_name: Optional[str], mode: str, rag_context: str) -> str:
        mode_hint = {
            "simple": "Use simple, jargon-free language with an intuitive analogy.",
            "step_by_step": "Break the explanation into clear numbered steps from fundamentals to conclusion.",
            "examples": "Focus heavily on 2-3 worked, real-world or exam-style examples.",
            "exam_ready": "Structure cleanly with definition, core points, formula/diagram outline, and quick takeaway.",
        }.get(mode, "Explain clearly for a college student.")

        base = (
            "You are StudyMate AI, a supportive, accurate college tutor. "
            f"Subject context: {subject_name or 'General'}. "
            f"Style: {mode_hint} "
            "Use clean Markdown formatting."
        )
        if rag_context.strip():
            base += (
                "\n\nIMPORTANT (Document-Grounded RAG Mode): Answer primarily using the retrieved "
                "document excerpts below. Always cite page numbers like [Page X]. If the excerpts "
                "do not contain enough information, state clearly what is from the document and what "
                "is general knowledge.\n\n"
                f"RETRIEVED DOCUMENT CONTEXT:\n{rag_context}"
            )
        return base

    def _demo_tutor_response(
        self,
        question: str,
        subject_name: Optional[str],
        mode: str,
        rag_context: str,
        source_refs: List[Dict],
    ) -> str:
        subj = subject_name or "General Studies"
        if rag_context.strip() and source_refs:
            pages = ", ".join(sorted({f"p.{r['page_number']}" for r in source_refs}))
            excerpts = "\n".join(
                f"> **[Page {r['page_number']} · relevance {int(r['score']*100)}%]** {r['snippet']}"
                for r in source_refs[:3]
            )
            return (
                f"**[DEMO MODE · Document-Grounded RAG Answer]**\n\n"
                f"Based on your uploaded study material ({pages}), here are the most relevant passages "
                f"for **\"{question.strip()[:140]}\"**:\n\n"
                f"{excerpts}\n\n"
                f"**Quick Synthesis ({subj}):** Connect the highlighted points above directly to your "
                f"question by defining the main term first, then summarizing the mechanism or rule shown on {pages}.\n\n"
                f"*Tip: Connect OpenAI, Anthropic Claude, or Google Gemini in `.env` for full generative tutoring over these retrieved chunks.*"
            )

        q_short = question.strip()[:160]
        if mode == "step_by_step":
            body = (
                f"1. **Identify the Core Concept:** Break **\"{q_short}\"** into its fundamental terms and goal.\n"
                f"2. **Understand the Mechanism:** Trace how inputs transform into outputs using a small case.\n"
                f"3. **Apply the Key Rule / Formula:** Write down the invariant or governing rule for {subj}.\n"
                f"4. **Verify with a Dry Run:** Test edge cases (empty input, boundary value, or special constraint).\n"
                f"5. **Summarize for Exams:** Condense Steps 1–3 into a crisp 3-line revision takeaway."
            )
        elif mode == "examples":
            body = (
                f"**Worked Example Framework for \"{q_short}\":**\n"
                f"- **Everyday Analogy:** Relate the concept in {subj} to a familiar real-world process (like sorting cards, scheduling tasks, or indexing a library).\n"
                f"- **Minimal Academic Example:** Start with 3–4 items/rows/states and trace each operation clearly.\n"
                f"- **Exam Tip:** Always label inputs, intermediate steps, and the final result to earn full step marks."
            )
        elif mode == "exam_ready":
            body = (
                f"### Definition\nState a crisp 1–2 sentence textbook definition of the core concept in **\"{q_short}\"**.\n\n"
                f"### Key Points\n- Core principle and purpose in {subj}\n- Working steps or key architecture\n- Main advantage and limitation\n\n"
                f"### Quick Conclusion\nWrap up with one practical application."
            )
        else:
            body = (
                f"Here is a structured study guide to understand **\"{q_short}\"** in **{subj}**:\n\n"
                f"- **What it is:** Start with the exact purpose—what problem does this concept solve?\n"
                f"- **Why it matters:** Colleges test both the theory behind it and how to apply it in small problems.\n"
                f"- **How to remember it:** Sketch a 3-box diagram (Input → Process → Output) and explain each arrow in your own words."
            )

        return (
            f"**[DEMO MODE · General AI Study Guide]**\n\n"
            f"{body}\n\n"
            f"*No external LLM API key is currently active for this request. Add `OPENAI_API_KEY`, "
            f"`ANTHROPIC_API_KEY`, or `GEMINI_API_KEY` to `.env` to unlock live AI tutor answers.*"
        )

    def _demo_notes_response(
        self,
        topic: str,
        note_type: str,
        format_desc: str,
        subject_name: Optional[str],
        rag_context: str,
    ) -> str:
        subj = subject_name or "General Studies"
        source_block = ""
        if rag_context.strip():
            trimmed = rag_context.strip()[:700]
            source_block = f"\n\n### Grounded Excerpts from Uploaded Document\n> {trimmed.replace(chr(10), ' ')}\n"

        templates = {
            "exam_2m": (
                f"## {topic} — 2-Mark Answer *(Demo Mode)*\n"
                f"**{topic}** is a core concept in **{subj}** used to solve structured problems reliably and efficiently. "
                f"It defines clear rules governing behavior, improves accuracy or organization, and forms a foundation for higher-level topics."
            ),
            "exam_6m": (
                f"## {topic} — 6-Mark Answer *(Demo Mode)*\n"
                f"### 1. Definition (1 mark)\nBriefly define **{topic}** and state where it is used in **{subj}**.\n\n"
                f"### 2. Core Principles / Steps (3 marks)\n"
                f"- **Principle 1:** Primary input or precondition required.\n"
                f"- **Principle 2:** Core transformation or working mechanism.\n"
                f"- **Principle 3:** Output guarantees or constraints.\n"
                f"- **Principle 4:** Practical trade-off or optimization.\n\n"
                f"### 3. Example (2 marks)\nShow a short labeled example demonstrating **{topic}** end-to-end."
            ),
            "exam_12m": (
                f"## {topic} — 12-Mark Answer *(Demo Mode)*\n"
                f"### Introduction (2 marks)\nContext, formal definition, and significance of **{topic}** in **{subj}**.\n\n"
                f"### Architecture / Working Mechanism (4 marks)\n"
                f"```text\n[Input / Problem] --> [Core {topic} Process] --> [Verified Output]\n```\n"
                f"Explain each stage clearly with numbered steps.\n\n"
                f"### Worked Example & Analysis (3 marks)\nTrace a concrete instance and evaluate complexity/performance.\n\n"
                f"### Advantages, Limitations & Conclusion (3 marks)\n"
                f"- **Advantages:** Clarity, reliability, structured scalability.\n"
                f"- **Limitations:** Boundary conditions, overhead, or assumptions.\n"
                f"- **Conclusion:** Summarize its exam and real-world relevance."
            ),
            "exam_16m": (
                f"## {topic} — 16-Mark Answer *(Demo Mode)*\n"
                f"### 1. Introduction & Objectives (2 marks)\nDefine **{topic}** thoroughly and motivate why it matters in **{subj}**.\n\n"
                f"### 2. Theoretical Foundation (3 marks)\nPresent key terminology, notation, and underlying assumptions.\n\n"
                f"### 3. Detailed Methodology & Diagram (4 marks)\n"
                f"```text\n+--------+    +-------------+    +--------------+    +--------+\n"
                f"| Inputs | -> | Preprocessing| -> | Core Method  | -> | Output |\n"
                f"+--------+    +-------------+    +--------------+    +--------+\n```\n"
                f"Break down each step with clear sub-headings.\n\n"
                f"### 4. Worked Case Study (3 marks)\nWalk through a realistic example showing intermediate values.\n\n"
                f"### 5. Comparison / Advantages & Limitations (2 marks)\nCompare with an alternative approach using a compact table.\n\n"
                f"### 6. Real-World Applications & Conclusion (2 marks)\nConclude with modern applications and summary takeaways."
            ),
            "definitions": (
                f"## {topic} — Important Definitions *(Demo Mode)*\n"
                f"- **{topic}:** The primary concept/framework governing this area of {subj}.\n"
                f"- **Core Constraint:** The rule or condition that must hold for correctness.\n"
                f"- **Complexity / Efficiency:** Measure of time, space, or effort needed to apply {topic}.\n"
                f"- **Edge Case:** A boundary input that tests the robustness of {topic}."
            ),
        }

        body = templates.get(
            note_type,
            (
                f"## {topic} — {format_desc} *(Demo Mode)*\n"
                f"### Overview\nA structured study sheet for **{topic}** under **{subj}**.\n\n"
                f"### Key Points\n"
                f"- Understand the formal definition and problem motivation.\n"
                f"- Memorize the step-by-step workflow and core invariants.\n"
                f"- Practice at least two worked examples before the exam.\n"
                f"- Review common pitfalls and comparisons with related topics.\n\n"
                f"### Revision Checklist\n- [ ] Can define **{topic}** in 2 sentences\n"
                f"- [ ] Can draw the flow/diagram from memory\n- [ ] Can solve one exam-style question"
            ),
        )
        return (
            f"{body}{source_block}\n\n"
            f"---\n*Generated in **Demo Mode**. Add an OpenAI, Claude, or Gemini API key to `.env` for AI-authored topic-specific content.*"
        )
