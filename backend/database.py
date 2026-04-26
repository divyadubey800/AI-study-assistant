"""
Database module for AI Study Assistant.
Handles SQLite database initialization and CRUD operations.
"""

import sqlite3
import os
import json
from datetime import datetime

DATABASE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'study_assistant.db')


def get_db():
    """Get a database connection with row factory."""
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Initialize the database schema."""
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL DEFAULT 'Student',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            filename TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            summary TEXT,
            questions_json TEXT,
            mcqs_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            document_id INTEGER NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            percentage REAL NOT NULL,
            answers_json TEXT,
            attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (document_id) REFERENCES documents(id)
        );
    ''')

    # Ensure default user exists
    cursor.execute("SELECT id FROM users WHERE id = 1")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (name) VALUES (?)", ('Student',))

    conn.commit()
    conn.close()
    print("✅ Database initialized successfully.")


# --- Document CRUD ---

def save_document(filename, raw_text, user_id=1):
    """Save a new document and return its ID."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO documents (user_id, filename, raw_text) VALUES (?, ?, ?)",
        (user_id, filename, raw_text)
    )
    doc_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return doc_id


def get_document(doc_id):
    """Get a document by ID."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def get_all_documents(user_id=1):
    """Get all documents for a user."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, filename, summary IS NOT NULL as has_summary, "
        "questions_json IS NOT NULL as has_questions, "
        "mcqs_json IS NOT NULL as has_mcqs, created_at "
        "FROM documents WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_document_summary(doc_id, summary):
    """Update the summary for a document."""
    conn = get_db()
    conn.execute("UPDATE documents SET summary = ? WHERE id = ?", (summary, doc_id))
    conn.commit()
    conn.close()


def update_document_questions(doc_id, questions_json):
    """Update the questions for a document."""
    conn = get_db()
    conn.execute("UPDATE documents SET questions_json = ? WHERE id = ?", (questions_json, doc_id))
    conn.commit()
    conn.close()


def update_document_mcqs(doc_id, mcqs_json):
    """Update the MCQs for a document."""
    conn = get_db()
    conn.execute("UPDATE documents SET mcqs_json = ? WHERE id = ?", (mcqs_json, doc_id))
    conn.commit()
    conn.close()


# --- Quiz CRUD ---

def save_quiz_attempt(document_id, score, total, answers_json, user_id=1):
    """Save a quiz attempt and return its ID."""
    percentage = round((score / total) * 100, 1) if total > 0 else 0
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO quiz_attempts (user_id, document_id, score, total, percentage, answers_json) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, document_id, score, total, percentage, answers_json)
    )
    attempt_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return attempt_id, percentage


def get_quiz_attempts(user_id=1):
    """Get all quiz attempts for a user."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT qa.*, d.filename FROM quiz_attempts qa "
        "JOIN documents d ON qa.document_id = d.id "
        "WHERE qa.user_id = ? ORDER BY qa.attempted_at DESC",
        (user_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_progress_stats(user_id=1):
    """Get aggregated performance statistics."""
    conn = get_db()
    cursor = conn.cursor()

    # Overall stats
    cursor.execute(
        "SELECT COUNT(*) as total_quizzes, "
        "COALESCE(AVG(percentage), 0) as avg_score, "
        "COALESCE(MAX(percentage), 0) as best_score, "
        "COALESCE(SUM(score), 0) as total_correct, "
        "COALESCE(SUM(total), 0) as total_questions "
        "FROM quiz_attempts WHERE user_id = ?",
        (user_id,)
    )
    stats = dict(cursor.fetchone())

    # Documents count
    cursor.execute(
        "SELECT COUNT(*) as total_documents FROM documents WHERE user_id = ?",
        (user_id,)
    )
    stats['total_documents'] = cursor.fetchone()['total_documents']

    # Recent scores (last 10)
    cursor.execute(
        "SELECT percentage, attempted_at, d.filename FROM quiz_attempts qa "
        "JOIN documents d ON qa.document_id = d.id "
        "WHERE qa.user_id = ? ORDER BY qa.attempted_at DESC LIMIT 10",
        (user_id,)
    )
    stats['recent_scores'] = [dict(r) for r in cursor.fetchall()]

    # Per-document performance
    cursor.execute(
        "SELECT d.filename, COUNT(*) as attempts, "
        "AVG(qa.percentage) as avg_score, MAX(qa.percentage) as best_score "
        "FROM quiz_attempts qa JOIN documents d ON qa.document_id = d.id "
        "WHERE qa.user_id = ? GROUP BY qa.document_id ORDER BY avg_score DESC",
        (user_id,)
    )
    stats['per_document'] = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return stats
