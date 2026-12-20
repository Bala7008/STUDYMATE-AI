-- ============================================================================
-- StudyMate AI - Sample Seed Data (MySQL 8.0+)
-- Demo Login: student@studymate.ai / StudyMate@123
-- ============================================================================

USE studymate_ai;

-- Password hash below is a bcrypt hash placeholder; the backend seed utility
-- creates/updates the demo account with a live passlib/bcrypt hash as well.
INSERT INTO users (full_name, email, password_hash, role, major, year_of_study, preferred_provider, avatar_initials, daily_goal_minutes)
VALUES
('Aarav Sharma', 'student@studymate.ai', '$2b$12$e8xQ2e2vH9t4dA9Y5oR7u.7P2p9h7p1m5u8j2k4l6m8n0o2p4q6r8', 'student', 'Computer Science', '3rd Year', 'demo', 'AS', 150)
ON DUPLICATE KEY UPDATE full_name = VALUES(full_name);

SET @uid = (SELECT id FROM users WHERE email = 'student@studymate.ai' LIMIT 1);

INSERT INTO subjects (user_id, name, code, color_hex, description, target_grade) VALUES
(@uid, 'Data Structures & Algorithms', 'CS301', '#6366F1', 'Trees, graphs, dynamic programming, and complexity analysis', 'A+'),
(@uid, 'Database Management Systems', 'CS302', '#06B6D4', 'Relational algebra, normalization, indexing, and transactions', 'A'),
(@uid, 'Operating Systems', 'CS303', '#10B981', 'Processes, scheduling, deadlocks, memory, and file systems', 'A'),
(@uid, 'Machine Learning', 'CS401', '#F59E0B', 'Supervised/unsupervised learning, neural networks, and evaluation', 'A+')
ON DUPLICATE KEY UPDATE color_hex = VALUES(color_hex);

SET @s_dsa = (SELECT id FROM subjects WHERE user_id = @uid AND code = 'CS301' LIMIT 1);
SET @s_dbms = (SELECT id FROM subjects WHERE user_id = @uid AND code = 'CS302' LIMIT 1);
SET @s_os = (SELECT id FROM subjects WHERE user_id = @uid AND code = 'CS303' LIMIT 1);
SET @s_ml = (SELECT id FROM subjects WHERE user_id = @uid AND code = 'CS401' LIMIT 1);

INSERT INTO conversations (user_id, subject_id, title, provider, model_name) VALUES
(@uid, @s_dsa, 'Understanding Dijkstra vs Bellman-Ford', 'demo', 'demo-tutor-v1'),
(@uid, @s_dbms, 'BCNF vs 3NF Normalization Guide', 'demo', 'demo-tutor-v1');

SET @c1 = (SELECT id FROM conversations WHERE user_id = @uid ORDER BY id ASC LIMIT 1);

INSERT INTO messages (conversation_id, role, content, provider, is_grounded, is_demo, tokens_used) VALUES
(@c1, 'user', 'Explain the difference between Dijkstra and Bellman-Ford algorithms simply.', 'demo', FALSE, TRUE, 14),
(@c1, 'assistant', 'Both find shortest paths from a single source vertex, but Dijkstra uses a greedy priority queue and requires non-negative edge weights (O((V+E) log V)), whereas Bellman-Ford relaxes all edges V-1 times so it handles negative weights and detects negative cycles (O(VE)).', 'demo', FALSE, TRUE, 62);

INSERT INTO study_plans (user_id, subject_id, title, description, goal_type, target_hours, completed_hours, priority, status, deadline) VALUES
(@uid, @s_dsa, 'Master Graph Algorithms', 'Revise BFS, DFS, Dijkstra, MST, and solve 15 practice problems.', 'exam_prep', 8.00, 4.50, 'high', 'in_progress', DATE_ADD(CURDATE(), INTERVAL 4 DAY)),
(@uid, @s_dbms, 'Normalization & ACID Revision', 'Review 1NF to BCNF and transaction isolation levels.', 'revision', 5.00, 2.00, 'high', 'in_progress', DATE_ADD(CURDATE(), INTERVAL 6 DAY)),
(@uid, @s_os, 'CPU Scheduling Lab Sheet', 'Complete SJF, Round Robin, and MLFQ comparison table.', 'assignment', 4.00, 4.00, 'medium', 'completed', DATE_ADD(CURDATE(), INTERVAL 1 DAY)),
(@uid, @s_ml, 'Gradient Descent Derivation', 'Practice 12-mark and 16-mark derivations with diagrams.', 'exam_prep', 6.00, 1.50, 'medium', 'pending', DATE_ADD(CURDATE(), INTERVAL 9 DAY));

INSERT INTO study_sessions (user_id, subject_id, title, session_type, scheduled_start, scheduled_end, duration_minutes, status, notes) VALUES
(@uid, @s_dsa, 'Dijkstra & Priority Queue Walkthrough', 'focus', CONCAT(CURDATE(), ' 09:00:00'), CONCAT(CURDATE(), ' 10:00:00'), 60, 'completed', 'Completed with 2 dry runs'),
(@uid, @s_dbms, 'BCNF Decomposition Practice', 'revision', CONCAT(CURDATE(), ' 14:00:00'), CONCAT(CURDATE(), ' 15:00:00'), 60, 'scheduled', 'Use textbook Chapter 7 exercises'),
(@uid, @s_ml, 'Backpropagation Flashcards', 'quiz', CONCAT(DATE_ADD(CURDATE(), INTERVAL 1 DAY), ' 10:30:00'), CONCAT(DATE_ADD(CURDATE(), INTERVAL 1 DAY), ' 11:15:00'), 45, 'scheduled', 'Target 85%+ recall');

INSERT INTO flashcards (user_id, subject_id, deck_name, front_question, back_answer, difficulty, review_count, mastery_score, last_reviewed_at) VALUES
(@uid, @s_dsa, 'Graph Theory', 'When does Dijkstra fail to give the shortest path?', 'When the graph contains negative-weight edges, because greedy settlement assumes future edges cannot reduce an already settled distance.', 'medium', 2, 70, NOW()),
(@uid, @s_dbms, 'Normalization', 'What is the defining condition of BCNF?', 'For every non-trivial functional dependency X -> Y, X must be a superkey of the relation.', 'easy', 4, 92, NOW()),
(@uid, @s_os, 'Deadlocks', 'List the four Coffman conditions for deadlock.', 'Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait.', 'easy', 3, 88, NOW()),
(@uid, @s_ml, 'Optimization', 'What happens if the learning rate in gradient descent is too large?', 'Updates overshoot the minimum and the loss can oscillate wildly or diverge.', 'hard', 1, 45, NOW());

INSERT INTO user_progress (user_id, activity_date, study_minutes, quizzes_completed, avg_quiz_score, flashcards_revised, topics_studied, documents_processed, notes_generated, streak_count) VALUES
(@uid, DATE_SUB(CURDATE(), INTERVAL 6 DAY), 75, 1, 78.00, 12, 2, 0, 1, 1),
(@uid, DATE_SUB(CURDATE(), INTERVAL 5 DAY), 110, 1, 82.00, 18, 3, 1, 1, 2),
(@uid, DATE_SUB(CURDATE(), INTERVAL 4 DAY), 95, 2, 85.00, 20, 3, 0, 2, 3),
(@uid, DATE_SUB(CURDATE(), INTERVAL 3 DAY), 140, 1, 88.00, 25, 4, 1, 2, 4),
(@uid, DATE_SUB(CURDATE(), INTERVAL 2 DAY), 120, 2, 91.00, 15, 3, 0, 1, 5),
(@uid, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 135, 1, 86.00, 22, 4, 1, 2, 6),
(@uid, CURDATE(), 90, 1, 90.00, 14, 2, 0, 1, 7)
ON DUPLICATE KEY UPDATE study_minutes = VALUES(study_minutes);
