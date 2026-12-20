-- ============================================================================
-- StudyMate AI - Intelligent Study Assistant
-- Database Schema (MySQL 8.0+)
-- Tagline: Study Smarter. Learn Faster.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS studymate_ai
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE studymate_ai;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS document_chunks;
DROP TABLE IF EXISTS user_progress;
DROP TABLE IF EXISTS study_sessions;
DROP TABLE IF EXISTS study_plans;
DROP TABLE IF EXISTS flashcards;
DROP TABLE IF EXISTS quiz_attempts;
DROP TABLE IF EXISTS quiz_questions;
DROP TABLE IF EXISTS quizzes;
DROP TABLE IF EXISTS generated_notes;
DROP TABLE IF EXISTS messages;
DROP TABLE IF EXISTS conversations;
DROP TABLE IF EXISTS uploaded_documents;
DROP TABLE IF EXISTS subjects;
DROP TABLE IF EXISTS users;
SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- 1. users
-- ----------------------------------------------------------------------------
CREATE TABLE users (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name           VARCHAR(120) NOT NULL,
    email               VARCHAR(180) NOT NULL,
    password_hash       VARCHAR(255) NOT NULL,
    role                ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    major               VARCHAR(120) NULL,
    year_of_study       VARCHAR(40) NULL,
    preferred_provider  ENUM('openai', 'claude', 'gemini', 'demo') NOT NULL DEFAULT 'demo',
    avatar_initials     VARCHAR(4) NOT NULL DEFAULT 'SM',
    daily_goal_minutes  INT UNSIGNED NOT NULL DEFAULT 120,
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_email UNIQUE (email),
    INDEX idx_users_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. subjects
-- ----------------------------------------------------------------------------
CREATE TABLE subjects (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NOT NULL,
    name            VARCHAR(100) NOT NULL,
    code            VARCHAR(24) NULL,
    color_hex       CHAR(7) NOT NULL DEFAULT '#6366F1',
    description     TEXT NULL,
    target_grade    VARCHAR(10) NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_subjects_user_name UNIQUE (user_id, name),
    CONSTRAINT fk_subjects_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_subjects_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. uploaded_documents (created before conversations for FK reference)
-- ----------------------------------------------------------------------------
CREATE TABLE uploaded_documents (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id             INT UNSIGNED NOT NULL,
    subject_id          INT UNSIGNED NULL,
    original_filename   VARCHAR(255) NOT NULL,
    stored_filename     VARCHAR(255) NOT NULL,
    file_path           VARCHAR(500) NOT NULL,
    mime_type           VARCHAR(100) NOT NULL DEFAULT 'application/pdf',
    file_size_bytes     BIGINT UNSIGNED NOT NULL DEFAULT 0,
    page_count          INT UNSIGNED NOT NULL DEFAULT 0,
    extracted_text      LONGTEXT NULL,
    summary             LONGTEXT NULL,
    chunk_count         INT UNSIGNED NOT NULL DEFAULT 0,
    embedding_provider  VARCHAR(60) NOT NULL DEFAULT 'tfidf-local',
    status              ENUM('pending', 'processing', 'indexed', 'failed') NOT NULL DEFAULT 'pending',
    error_message       TEXT NULL,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_documents_stored_name UNIQUE (stored_filename),
    CONSTRAINT fk_documents_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_documents_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    INDEX idx_documents_user (user_id),
    INDEX idx_documents_subject (subject_id),
    INDEX idx_documents_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Supporting RAG vector chunk table linked to uploaded_documents
CREATE TABLE document_chunks (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    document_id     INT UNSIGNED NOT NULL,
    chunk_index     INT UNSIGNED NOT NULL,
    page_number     INT UNSIGNED NOT NULL DEFAULT 1,
    content         TEXT NOT NULL,
    embedding_json  LONGTEXT NULL,
    token_count     INT UNSIGNED NOT NULL DEFAULT 0,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_doc_chunk_idx UNIQUE (document_id, chunk_index),
    CONSTRAINT fk_chunks_document FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE CASCADE,
    INDEX idx_chunks_document_page (document_id, page_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. conversations
-- ----------------------------------------------------------------------------
CREATE TABLE conversations (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NOT NULL,
    subject_id      INT UNSIGNED NULL,
    document_id     INT UNSIGNED NULL,
    title           VARCHAR(200) NOT NULL,
    provider        ENUM('openai', 'claude', 'gemini', 'demo') NOT NULL DEFAULT 'demo',
    model_name      VARCHAR(100) NULL,
    is_archived     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_conversations_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_conversations_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    CONSTRAINT fk_conversations_document FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE SET NULL,
    INDEX idx_conversations_user_updated (user_id, updated_at),
    INDEX idx_conversations_subject (subject_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. messages
-- ----------------------------------------------------------------------------
CREATE TABLE messages (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    conversation_id     INT UNSIGNED NOT NULL,
    role                ENUM('user', 'assistant', 'system') NOT NULL,
    content             LONGTEXT NOT NULL,
    provider            VARCHAR(40) NULL,
    is_grounded         BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo             BOOLEAN NOT NULL DEFAULT FALSE,
    source_references   JSON NULL,
    tokens_used         INT UNSIGNED NOT NULL DEFAULT 0,
    created_at          TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_messages_conversation FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,
    INDEX idx_messages_conversation_created (conversation_id, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 6. generated_notes
-- ----------------------------------------------------------------------------
CREATE TABLE generated_notes (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NOT NULL,
    subject_id      INT UNSIGNED NULL,
    document_id     INT UNSIGNED NULL,
    title           VARCHAR(200) NOT NULL,
    topic           VARCHAR(200) NOT NULL,
    note_type       ENUM(
                        'short',
                        'detailed',
                        'definitions',
                        'key_points',
                        'exam_2m',
                        'exam_6m',
                        'exam_12m',
                        'exam_16m',
                        'summary'
                    ) NOT NULL DEFAULT 'short',
    content         LONGTEXT NOT NULL,
    provider        VARCHAR(40) NOT NULL DEFAULT 'demo',
    is_demo         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_notes_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    CONSTRAINT fk_notes_document FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE SET NULL,
    INDEX idx_notes_user_type (user_id, note_type),
    INDEX idx_notes_subject (subject_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 7. quizzes
-- ----------------------------------------------------------------------------
CREATE TABLE quizzes (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id         INT UNSIGNED NOT NULL,
    subject_id      INT UNSIGNED NULL,
    document_id     INT UNSIGNED NULL,
    title           VARCHAR(200) NOT NULL,
    topic           VARCHAR(200) NOT NULL,
    difficulty      ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium',
    question_count  INT UNSIGNED NOT NULL DEFAULT 5,
    question_types  JSON NOT NULL,
    provider        VARCHAR(40) NOT NULL DEFAULT 'demo',
    is_demo         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_quizzes_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_quizzes_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    CONSTRAINT fk_quizzes_document FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE SET NULL,
    INDEX idx_quizzes_user_created (user_id, created_at),
    INDEX idx_quizzes_difficulty (difficulty)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 8. quiz_questions
-- ----------------------------------------------------------------------------
CREATE TABLE quiz_questions (
    id              INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    quiz_id         INT UNSIGNED NOT NULL,
    question_index  INT UNSIGNED NOT NULL,
    question_type   ENUM('mcq', 'true_false', 'short_answer') NOT NULL,
    question_text   TEXT NOT NULL,
    options_json    JSON NULL,
    correct_answer  TEXT NOT NULL,
    explanation     TEXT NOT NULL,
    marks           DECIMAL(5,2) NOT NULL DEFAULT 1.00,
    source_page     INT UNSIGNED NULL,
    created_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_quiz_question_idx UNIQUE (quiz_id, question_index),
    CONSTRAINT fk_quiz_questions_quiz FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    INDEX idx_quiz_questions_quiz (quiz_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 9. quiz_attempts
-- ----------------------------------------------------------------------------
CREATE TABLE quiz_attempts (
    id                  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    quiz_id             INT UNSIGNED NOT NULL,
    user_id             INT UNSIGNED NOT NULL,
    answers_json        JSON NOT NULL,
    score_obtained      DECIMAL(6,2) NOT NULL DEFAULT 0.00,
    total_marks         DECIMAL(6,2) NOT NULL DEFAULT 0.00,
    percentage          DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    correct_count       INT UNSIGNED NOT NULL DEFAULT 0,
    total_questions     INT UNSIGNED NOT NULL DEFAULT 0,
    time_taken_seconds  INT UNSIGNED NOT NULL DEFAULT 0,
    feedback_summary    TEXT NULL,
    completed_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_quiz_attempts_quiz FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    CONSTRAINT fk_quiz_attempts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_quiz_attempts_user_date (user_id, completed_at),
    INDEX idx_quiz_attempts_quiz (quiz_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 10. flashcards
-- ----------------------------------------------------------------------------
CREATE TABLE flashcards (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id           INT UNSIGNED NOT NULL,
    subject_id        INT UNSIGNED NULL,
    document_id       INT UNSIGNED NULL,
    deck_name         VARCHAR(150) NOT NULL DEFAULT 'General Revision',
    front_question    TEXT NOT NULL,
    back_answer       TEXT NOT NULL,
    difficulty        ENUM('unrated', 'easy', 'medium', 'hard') NOT NULL DEFAULT 'unrated',
    review_count      INT UNSIGNED NOT NULL DEFAULT 0,
    mastery_score     TINYINT UNSIGNED NOT NULL DEFAULT 0,
    next_review_at    DATETIME NULL,
    last_reviewed_at  DATETIME NULL,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_flashcards_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_flashcards_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    CONSTRAINT fk_flashcards_document FOREIGN KEY (document_id) REFERENCES uploaded_documents(id) ON DELETE SET NULL,
    INDEX idx_flashcards_user_deck (user_id, deck_name),
    INDEX idx_flashcards_difficulty (user_id, difficulty),
    INDEX idx_flashcards_next_review (user_id, next_review_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 11. study_plans
-- ----------------------------------------------------------------------------
CREATE TABLE study_plans (
    id               INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id          INT UNSIGNED NOT NULL,
    subject_id       INT UNSIGNED NULL,
    title            VARCHAR(200) NOT NULL,
    description      TEXT NULL,
    goal_type        ENUM('daily', 'weekly', 'exam_prep', 'assignment', 'revision') NOT NULL DEFAULT 'weekly',
    target_hours     DECIMAL(5,2) NOT NULL DEFAULT 2.00,
    completed_hours  DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    priority         ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium',
    status           ENUM('pending', 'in_progress', 'completed', 'overdue') NOT NULL DEFAULT 'pending',
    deadline         DATE NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_study_plans_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_study_plans_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    INDEX idx_study_plans_user_status (user_id, status),
    INDEX idx_study_plans_deadline (user_id, deadline)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 12. study_sessions
-- ----------------------------------------------------------------------------
CREATE TABLE study_sessions (
    id                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id           INT UNSIGNED NOT NULL,
    subject_id        INT UNSIGNED NULL,
    study_plan_id     INT UNSIGNED NULL,
    title             VARCHAR(200) NOT NULL,
    session_type      ENUM('focus', 'revision', 'quiz', 'reading', 'notes') NOT NULL DEFAULT 'focus',
    scheduled_start   DATETIME NOT NULL,
    scheduled_end     DATETIME NOT NULL,
    duration_minutes  INT UNSIGNED NOT NULL DEFAULT 45,
    status            ENUM('scheduled', 'completed', 'missed', 'cancelled') NOT NULL DEFAULT 'scheduled',
    notes             TEXT NULL,
    created_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_study_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_study_sessions_subject FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    CONSTRAINT fk_study_sessions_plan FOREIGN KEY (study_plan_id) REFERENCES study_plans(id) ON DELETE SET NULL,
    INDEX idx_study_sessions_user_start (user_id, scheduled_start),
    INDEX idx_study_sessions_status (user_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 13. user_progress
-- ----------------------------------------------------------------------------
CREATE TABLE user_progress (
    id                   INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id              INT UNSIGNED NOT NULL,
    activity_date        DATE NOT NULL,
    study_minutes        INT UNSIGNED NOT NULL DEFAULT 0,
    quizzes_completed    INT UNSIGNED NOT NULL DEFAULT 0,
    avg_quiz_score       DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    flashcards_revised   INT UNSIGNED NOT NULL DEFAULT 0,
    topics_studied       INT UNSIGNED NOT NULL DEFAULT 0,
    documents_processed  INT UNSIGNED NOT NULL DEFAULT 0,
    notes_generated      INT UNSIGNED NOT NULL DEFAULT 0,
    streak_count         INT UNSIGNED NOT NULL DEFAULT 0,
    updated_at           TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_user_progress_date UNIQUE (user_id, activity_date),
    CONSTRAINT fk_user_progress_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user_progress_date (activity_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
