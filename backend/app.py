"""
Flask API Application for AI Study Assistant.
Serves the frontend and provides REST API endpoints for document processing,
NLP operations, quiz management, and progress tracking.
"""

import os
import json
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from backend.database import (
    init_db, save_document, get_document, get_all_documents,
    update_document_summary, update_document_questions, update_document_mcqs,
    save_quiz_attempt, get_quiz_attempts, get_progress_stats
)
from backend.document_processor import (
    extract_text_from_pdf, extract_text_from_txt, get_text_stats
)
from backend.nlp_engine import summarize_text, generate_questions, generate_mcqs

# Initialize Flask app
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'frontend')
app = Flask(
    __name__,
    static_folder=FRONTEND_DIR,
    static_url_path=''
)
CORS(app)

# Upload config
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'data', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload

ALLOWED_EXTENSIONS = {'pdf', 'txt'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# ─── Frontend Routes ──────────────────────────────────────────

@app.route('/')
def serve_frontend():
    return send_from_directory(app.static_folder, 'index.html')


@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory(app.static_folder, path)


# ─── Document Upload API ──────────────────────────────────────

@app.route('/api/upload', methods=['POST'])
def upload_document():
    """Upload a PDF or TXT file, extract text, and save to database."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'Only PDF and TXT files are allowed'}), 400

    try:
        filename = file.filename
        ext = filename.rsplit('.', 1)[1].lower()

        # Extract text based on file type
        if ext == 'pdf':
            raw_text = extract_text_from_pdf(file.stream)
        else:
            raw_text = extract_text_from_txt(file.stream)

        # Get text statistics
        stats = get_text_stats(raw_text)

        # Save to database
        doc_id = save_document(filename, raw_text)

        return jsonify({
            'success': True,
            'document_id': doc_id,
            'filename': filename,
            'stats': stats,
            'message': f'Successfully uploaded and extracted text from {filename}'
        }), 201

    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500


# ─── Document API ─────────────────────────────────────────────

@app.route('/api/documents', methods=['GET'])
def list_documents():
    """List all uploaded documents."""
    docs = get_all_documents()
    return jsonify({'documents': docs})


@app.route('/api/documents/<int:doc_id>', methods=['GET'])
def get_document_detail(doc_id):
    """Get full details of a document."""
    doc = get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    # Parse JSON fields
    result = dict(doc)
    if result.get('questions_json'):
        result['questions'] = json.loads(result['questions_json'])
    if result.get('mcqs_json'):
        result['mcqs'] = json.loads(result['mcqs_json'])

    return jsonify(result)


# ─── NLP Processing API ───────────────────────────────────────

@app.route('/api/documents/<int:doc_id>/summarize', methods=['POST'])
def summarize_document(doc_id):
    """Generate a summary for a document."""
    doc = get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    try:
        result = summarize_text(doc['raw_text'])
        summary_json = json.dumps(result)
        update_document_summary(doc_id, summary_json)

        return jsonify({
            'success': True,
            'summary': result['summary'],
            'key_points': result['key_points']
        })

    except Exception as e:
        return jsonify({'error': f'Summarization failed: {str(e)}'}), 500


@app.route('/api/documents/<int:doc_id>/questions', methods=['POST'])
def generate_doc_questions(doc_id):
    """Generate short and long questions for a document."""
    doc = get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    try:
        result = generate_questions(doc['raw_text'])
        questions_json = json.dumps(result)
        update_document_questions(doc_id, questions_json)

        return jsonify({
            'success': True,
            'short_questions': result['short_questions'],
            'long_questions': result['long_questions']
        })

    except Exception as e:
        return jsonify({'error': f'Question generation failed: {str(e)}'}), 500


@app.route('/api/documents/<int:doc_id>/mcqs', methods=['POST'])
def generate_doc_mcqs(doc_id):
    """Generate MCQ quiz for a document."""
    doc = get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    try:
        num = request.json.get('num_mcqs', 5) if request.json else 5
        mcqs = generate_mcqs(doc['raw_text'], num_mcqs=num)
        mcqs_json = json.dumps(mcqs)
        update_document_mcqs(doc_id, mcqs_json)

        return jsonify({
            'success': True,
            'mcqs': mcqs
        })

    except Exception as e:
        return jsonify({'error': f'MCQ generation failed: {str(e)}'}), 500


@app.route('/api/documents/<int:doc_id>/quiz', methods=['GET'])
def get_quiz(doc_id):
    """Get MCQs for quiz-taking (without correct answers shown)."""
    doc = get_document(doc_id)
    if not doc:
        return jsonify({'error': 'Document not found'}), 404

    if not doc.get('mcqs_json'):
        return jsonify({'error': 'No MCQs generated yet. Generate MCQs first.'}), 400

    mcqs = json.loads(doc['mcqs_json'])

    # Remove correct answers for quiz mode
    quiz_mcqs = []
    for mcq in mcqs:
        quiz_mcqs.append({
            'question': mcq['question'],
            'options': mcq['options']
        })

    return jsonify({
        'document_id': doc_id,
        'filename': doc['filename'],
        'mcqs': quiz_mcqs,
        'total': len(quiz_mcqs)
    })


# ─── Quiz Submission API ──────────────────────────────────────

@app.route('/api/quiz/submit', methods=['POST'])
def submit_quiz():
    """Submit quiz answers and calculate score."""
    data = request.json
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    doc_id = data.get('document_id')
    answers = data.get('answers', {})  # {index: "A/B/C/D"}

    doc = get_document(doc_id)
    if not doc or not doc.get('mcqs_json'):
        return jsonify({'error': 'Quiz not found'}), 404

    mcqs = json.loads(doc['mcqs_json'])
    score = 0
    total = len(mcqs)
    results = []

    for i, mcq in enumerate(mcqs):
        user_answer = answers.get(str(i), '')
        correct = mcq['correct_answer']
        is_correct = user_answer == correct

        if is_correct:
            score += 1

        results.append({
            'question': mcq['question'],
            'user_answer': user_answer,
            'correct_answer': correct,
            'is_correct': is_correct,
            'explanation': mcq.get('explanation', ''),
            'options': mcq['options']
        })

    # Save the attempt
    attempt_id, percentage = save_quiz_attempt(
        document_id=doc_id,
        score=score,
        total=total,
        answers_json=json.dumps(answers)
    )

    return jsonify({
        'success': True,
        'score': score,
        'total': total,
        'percentage': percentage,
        'results': results,
        'attempt_id': attempt_id
    })


# ─── Progress API ─────────────────────────────────────────────

@app.route('/api/progress', methods=['GET'])
def get_progress():
    """Get user performance statistics and history."""
    stats = get_progress_stats()
    return jsonify(stats)


@app.route('/api/progress/history', methods=['GET'])
def get_quiz_history():
    """Get detailed quiz attempt history."""
    attempts = get_quiz_attempts()
    return jsonify({'attempts': attempts})


# ─── Error Handlers ───────────────────────────────────────────

@app.errorhandler(413)
def too_large(e):
    return jsonify({'error': 'File too large. Maximum size is 16MB.'}), 413


@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Resource not found'}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500
