"""
NLP Engine for AI Study Assistant (v2 — Improved Accuracy).
Uses direct model inference with better prompting, chunking, and
distractor generation for higher-quality outputs.
"""

import re
import json
import random
import traceback
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

# ─── Global Model Cache (lazy loaded) ─────────────────────────
_summarizer_model = None
_summarizer_tokenizer = None
_qg_model = None
_qg_tokenizer = None


def _get_summarizer():
    global _summarizer_model, _summarizer_tokenizer
    if _summarizer_model is None:
        print("📦 Loading summarization model (facebook/bart-large-cnn)...")
        _summarizer_tokenizer = AutoTokenizer.from_pretrained("facebook/bart-large-cnn")
        _summarizer_model = AutoModelForSeq2SeqLM.from_pretrained("facebook/bart-large-cnn")
        print("✅ Summarization model loaded.")
    return _summarizer_model, _summarizer_tokenizer


def _get_qg():
    global _qg_model, _qg_tokenizer
    if _qg_model is None:
        print("📦 Loading question generation model (valhalla/t5-base-qg-hl)...")
        try:
            _qg_tokenizer = AutoTokenizer.from_pretrained("valhalla/t5-base-qg-hl")
            _qg_model = AutoModelForSeq2SeqLM.from_pretrained("valhalla/t5-base-qg-hl")
        except Exception:
            print("⚠️ t5-base-qg-hl unavailable, falling back to t5-small-qg-hl")
            _qg_tokenizer = AutoTokenizer.from_pretrained("valhalla/t5-small-qg-hl")
            _qg_model = AutoModelForSeq2SeqLM.from_pretrained("valhalla/t5-small-qg-hl")
        print("✅ Question generation model loaded.")
    return _qg_model, _qg_tokenizer


# ─── Low-level Inference ──────────────────────────────────────

def _run_summarizer(text, max_length=150, min_length=30):
    model, tokenizer = _get_summarizer()
    inputs = tokenizer(text, return_tensors="pt", max_length=1024, truncation=True)
    ids = model.generate(
        inputs["input_ids"],
        max_length=max_length,
        min_length=min_length,
        do_sample=False,
        num_beams=4,
        length_penalty=2.0,
        early_stopping=True
    )
    return tokenizer.decode(ids[0], skip_special_tokens=True)


def _run_qg(text, max_length=80):
    model, tokenizer = _get_qg()
    inputs = tokenizer(text, return_tensors="pt", max_length=512, truncation=True)
    ids = model.generate(
        inputs["input_ids"],
        max_length=max_length,
        num_beams=4,
        do_sample=False
    )
    return tokenizer.decode(ids[0], skip_special_tokens=True)


# ─── Text Processing Helpers ──────────────────────────────────

def _split_sentences(text):
    """Split text into sentences, handling abbreviations."""
    text = re.sub(r'\n+', ' ', text)
    sents = re.split(r'(?<=[.!?])\s+(?=[A-Z])', text)
    return [s.strip() for s in sents if len(s.strip()) > 15]


def _chunk_text(text, max_tokens=800):
    sentences = _split_sentences(text)
    chunks, current, length = [], [], 0
    for s in sentences:
        wc = len(s.split())
        if length + wc > max_tokens and current:
            chunks.append(' '.join(current))
            current, length = [s], wc
        else:
            current.append(s)
            length += wc
    if current:
        chunks.append(' '.join(current))
    return chunks


def _extract_key_sentences(text, n=10):
    """Rank sentences by TF importance and return top n."""
    sentences = _split_sentences(text)
    if len(sentences) <= n:
        return sentences

    stopwords = {
        'the','and','for','are','but','not','you','all','can','had','her','was',
        'one','our','out','has','have','been','this','that','with','from','they',
        'will','would','there','their','what','about','which','when','make','like',
        'could','into','than','then','also','these','some','them','other','more',
        'very','just','where','most','each','such','does','should','because','being',
        'between','those','both','through','during','before','after','only','same'
    }

    word_freq = {}
    for s in sentences:
        for w in re.findall(r'\b[a-zA-Z]{3,}\b', s.lower()):
            if w not in stopwords:
                word_freq[w] = word_freq.get(w, 0) + 1

    scored = []
    for i, s in enumerate(sentences):
        words = re.findall(r'\b[a-zA-Z]{3,}\b', s.lower())
        content_words = [w for w in words if w not in stopwords]
        if not content_words:
            continue
        score = sum(word_freq.get(w, 0) for w in content_words) / len(content_words)
        # Boost sentences with definitions, key phrases
        if any(kw in s.lower() for kw in ['defined as', 'refers to', 'is called', 'known as', 'means that', 'is the']):
            score *= 1.5
        scored.append((score, i, s))

    scored.sort(reverse=True)
    top = sorted(scored[:n], key=lambda x: x[1])
    return [s[2] for s in top]


def _extract_keywords(text, n=20):
    """Extract top keywords from text by frequency."""
    stopwords = {
        'the','and','for','are','but','not','you','all','can','had','her','was',
        'one','our','out','has','have','been','this','that','with','from','they',
        'will','would','there','their','what','about','which','when','make','like',
        'could','into','than','then','also','these','some','them','other','more',
        'very','just','where','most','each','such','does','should','used','using'
    }
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    freq = {}
    for w in words:
        if w not in stopwords:
            freq[w] = freq.get(w, 0) + 1
    sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [w for w, _ in sorted_words[:n]]


def _find_answer_span(sentence):
    """Extract a meaningful short answer span from a sentence."""
    # Try to find noun phrases / key terms
    # Look for patterns like "X is Y", "X are Y", "X refers to Y"
    patterns = [
        r'(?:is|are|was|were|refers to|defined as|known as|called)\s+(.{5,60}?)(?:\.|,|;|$)',
        r'^(.{5,40}?)\s+(?:is|are|was|were)\s+',
    ]
    for pat in patterns:
        m = re.search(pat, sentence, re.IGNORECASE)
        if m:
            return m.group(1).strip().rstrip('.,;:')

    # Fallback: take meaningful middle portion
    words = sentence.split()
    if len(words) > 6:
        start = len(words) // 4
        end = min(len(words), start + 6)
        return ' '.join(words[start:end]).strip('.,;:')
    return sentence.strip('.,;:')


# ─── Summarization ────────────────────────────────────────────

def summarize_text(text):
    """Generate a structured summary with key concepts."""
    if len(text.split()) < 30:
        return {'summary': text, 'key_points': [text]}

    chunks = _chunk_text(text)
    summaries = []

    for chunk in chunks:
        wc = len(chunk.split())
        max_len = min(200, max(40, wc // 2))
        min_len = min(40, max(15, wc // 5))
        try:
            s = _run_summarizer(chunk, max_length=max_len, min_length=min_len)
            summaries.append(s)
        except Exception as e:
            print(f"⚠️ Summarization error: {e}")
            sents = _split_sentences(chunk)
            summaries.append(' '.join(sents[:3]))

    full_summary = ' '.join(summaries)

    # Extract key points — use key sentences from original text
    key_sentences = _extract_key_sentences(text, n=8)
    key_points = []
    for s in key_sentences:
        # Clean and shorten each key point
        s = s.strip()
        if len(s) > 200:
            s = s[:200].rsplit(' ', 1)[0] + '...'
        key_points.append(s)

    return {
        'summary': full_summary,
        'key_points': key_points
    }


# ─── Question Generation ─────────────────────────────────────

def generate_questions(text, num_short=5, num_long=3):
    """Generate high-quality short and long answer questions."""
    key_sentences = _extract_key_sentences(text, n=15)
    short_questions = []
    long_questions = []

    for sentence in key_sentences:
        if len(short_questions) >= num_short and len(long_questions) >= num_long:
            break

        # Find answer span and create highlighted input
        answer = _find_answer_span(sentence)
        highlighted = sentence.replace(answer, f"<hl> {answer} <hl>", 1)
        input_text = f"generate question: {highlighted}"

        try:
            question = _run_qg(input_text).strip()
            if not question or not question.endswith('?'):
                continue

            # Classify by question complexity
            is_short = len(question.split()) <= 12
            if is_short and len(short_questions) < num_short:
                short_questions.append({
                    'question': question,
                    'answer_hint': answer,
                    'context': sentence,
                    'type': 'short'
                })
            elif len(long_questions) < num_long:
                long_questions.append({
                    'question': question,
                    'answer_hint': answer,
                    'context': sentence,
                    'type': 'long'
                })
        except Exception as e:
            print(f"⚠️ QG error: {e}")
            continue

    # Fill remaining with template questions
    if len(short_questions) < num_short:
        short_questions.extend(_template_questions(key_sentences, 'short', num_short - len(short_questions)))
    if len(long_questions) < num_long:
        long_questions.extend(_template_questions(key_sentences, 'long', num_long - len(long_questions)))

    return {
        'short_questions': short_questions[:num_short],
        'long_questions': long_questions[:num_long]
    }


def _template_questions(sentences, q_type, count):
    short_t = [
        "What is {topic}?",
        "Define {topic}.",
        "What is the role of {topic}?",
        "How does {topic} work?",
        "What are the key features of {topic}?",
        "Why is {topic} important?",
        "What is the purpose of {topic}?",
        "Explain {topic} briefly.",
    ]
    long_t = [
        "Explain the concept of {topic} in detail with examples.",
        "Discuss the significance of {topic} and its applications.",
        "Analyze the key aspects of {topic} and their interrelationships.",
        "Compare and contrast different perspectives on {topic}.",
        "Critically evaluate {topic} and discuss its implications.",
        "Describe the process of {topic} step by step.",
    ]
    templates = short_t if q_type == 'short' else long_t
    questions = []
    for i, s in enumerate(sentences):
        if len(questions) >= count:
            break
        topic = _find_answer_span(s)
        questions.append({
            'question': templates[i % len(templates)].format(topic=topic),
            'context': s,
            'type': q_type
        })
    return questions


# ─── MCQ Generation (Improved Accuracy) ──────────────────────

def generate_mcqs(text, num_mcqs=5):
    """Generate MCQs with intelligent distractor generation."""
    key_sentences = _extract_key_sentences(text, n=num_mcqs * 3)
    keywords = _extract_keywords(text, n=30)
    all_sentences = _split_sentences(text)
    mcqs = []

    for i, sentence in enumerate(key_sentences):
        if len(mcqs) >= num_mcqs:
            break

        try:
            # Find the answer span
            answer = _find_answer_span(sentence)
            highlighted = sentence.replace(answer, f"<hl> {answer} <hl>", 1)
            input_text = f"generate question: {highlighted}"

            question = _run_qg(input_text).strip()
            if not question or not question.endswith('?'):
                question = _make_fill_question(sentence, answer)

            # Generate smart distractors
            distractors = _smart_distractors(answer, sentence, all_sentences, keywords, i)

            options = distractors[:3] + [answer]
            random.shuffle(options)
            correct_idx = options.index(answer)
            correct_letter = chr(65 + correct_idx)

            mcqs.append({
                'question': question,
                'options': {chr(65 + j): opt for j, opt in enumerate(options)},
                'correct_answer': correct_letter,
                'explanation': f"The answer is \"{answer}\" — {sentence}"
            })
        except Exception as e:
            print(f"⚠️ MCQ error: {e}")
            traceback.print_exc()
            continue

    # Fallback MCQs
    if len(mcqs) < num_mcqs:
        mcqs.extend(_template_mcqs(key_sentences, all_sentences, keywords, num_mcqs - len(mcqs)))

    return mcqs[:num_mcqs]


def _make_fill_question(sentence, answer):
    """Create a fill-in-the-blank style question."""
    blanked = sentence.replace(answer, "________", 1)
    if blanked != sentence:
        return f"Fill in the blank: {blanked}"
    return f"Which of the following best describes: {sentence[:60]}...?"


def _smart_distractors(correct, source_sentence, all_sentences, keywords, current_idx):
    """Generate plausible but incorrect distractors."""
    distractors = []
    correct_lower = correct.lower().strip()
    correct_words = set(correct_lower.split())

    # Strategy 1: Find similar-length answer spans from other sentences
    for j, s in enumerate(all_sentences):
        if len(distractors) >= 3:
            break
        if j == current_idx or s == source_sentence:
            continue

        candidate = _find_answer_span(s)
        cand_lower = candidate.lower().strip()

        # Must be different from correct answer
        if cand_lower == correct_lower:
            continue
        # Must not be a substring of correct or vice-versa
        if cand_lower in correct_lower or correct_lower in cand_lower:
            continue
        # Should have similar length (within 2x)
        if len(candidate.split()) > len(correct.split()) * 3:
            continue
        # Avoid duplicates
        if candidate in distractors:
            continue
        # Should have some word overlap to be plausible but not too much
        cand_words = set(cand_lower.split())
        overlap = len(correct_words & cand_words)
        if overlap < len(correct_words):  # Not identical
            distractors.append(candidate)

    # Strategy 2: Use keyword combinations if we need more
    while len(distractors) < 3 and keywords:
        remaining = [k for k in keywords if k not in correct_lower and k not in ' '.join(distractors).lower()]
        if len(remaining) >= 2:
            combo = f"{remaining[0]} {remaining[1]}"
            if combo not in distractors and combo.lower() != correct_lower:
                distractors.append(combo)
            remaining = remaining[2:]
        else:
            break

    # Strategy 3: Fallback generics
    generics = ["None of the above", "All of the above", "Cannot be determined"]
    while len(distractors) < 3:
        g = generics[len(distractors) % len(generics)]
        if g not in distractors:
            distractors.append(g)

    return distractors[:3]


def _template_mcqs(sentences, all_sentences, keywords, count):
    mcqs = []
    for i, s in enumerate(sentences):
        if len(mcqs) >= count:
            break
        answer = _find_answer_span(s)
        question = _make_fill_question(s, answer)
        distractors = _smart_distractors(answer, s, all_sentences, keywords, i)

        options = distractors[:3] + [answer]
        random.shuffle(options)
        correct_idx = options.index(answer)

        mcqs.append({
            'question': question,
            'options': {chr(65 + j): opt for j, opt in enumerate(options)},
            'correct_answer': chr(65 + correct_idx),
            'explanation': f"Based on: {s}"
        })
    return mcqs
