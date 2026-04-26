class StudyApp {
    constructor() {
        this.API = '';
        this.currentDocId = null;
        this.currentDocName = null;
        this.scoreChart = null;
        
        this.init();
    }

    init() {
        this.initNavigation();
        this.initUpload();
        this.loadProgress();
        this.loadDocuments();
        
        // Expose to window for inline click handlers
        window.app = this;
    }

    /* ─── Navigation & State ─── */
    
    initNavigation() {
        const titles = {
            upload: 'Upload & Process', dashboard: 'Intelligence Dashboard',
            documents: 'Knowledge Base', summary: 'Executive Summary',
            questions: 'Practice Set', quiz: 'Focus Quiz'
        };

        document.querySelectorAll('.nav-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const tab = btn.dataset.tab;
                
                // Update active state
                document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                
                // Switch content
                document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
                const targetTab = document.getElementById(`tab-${tab}`);
                if(targetTab) targetTab.classList.add('active');
                
                // Update header
                const titleEl = document.getElementById('header-title');
                if(titleEl) titleEl.textContent = titles[tab] || 'StudyAI';
                
                // Refresh data if needed
                if (tab === 'dashboard') this.loadProgress();
                if (tab === 'documents') this.loadDocuments();
            });
        });
    }

    switchTab(tab) {
        const btn = document.querySelector(`.nav-btn[data-tab="${tab}"]`);
        if(btn) btn.click();
    }

    setActiveDoc(id, name) {
        this.currentDocId = id;
        this.currentDocName = name;
        
        const bar = document.getElementById('active-doc-bar');
        const nameEl = document.getElementById('active-doc-name');
        
        if (name && bar && nameEl) {
            nameEl.textContent = name;
            bar.classList.remove('hidden');
        }
    }

    /* ─── File Upload ─── */
    
    initUpload() {
        const zone = document.getElementById('upload-zone');
        const input = document.getElementById('file-input');
        
        if(!zone || !input) return;

        zone.addEventListener('click', () => input.click());
        zone.addEventListener('dragover', e => { e.preventDefault(); zone.classList.add('drag-over'); });
        zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
        zone.addEventListener('drop', e => {
            e.preventDefault(); zone.classList.remove('drag-over');
            if (e.dataTransfer.files.length) this.handleFile(e.dataTransfer.files[0]);
        });
        input.addEventListener('change', () => {
            if (input.files.length) this.handleFile(input.files[0]);
        });
        
        document.getElementById('btn-upload-another')?.addEventListener('click', () => {
            document.getElementById('upload-success').classList.add('hidden');
            document.getElementById('upload-zone').classList.remove('hidden');
            input.value = '';
        });
        
        document.getElementById('btn-go-summarize')?.addEventListener('click', () => {
            if(this.currentDocId) this.generateSummary(this.currentDocId);
        });
    }

    async handleFile(file) {
        const ext = file.name.split('.').pop().toLowerCase();
        if (!['pdf','txt'].includes(ext)) return this.showToast('Only PDF and TXT files allowed', 'error');
        if (file.size > 16*1024*1024) return this.showToast('File too large (max 16MB)', 'error');

        // Show AI Thinking state
        document.getElementById('upload-zone').classList.add('hidden');
        const progress = document.getElementById('upload-progress');
        progress.classList.remove('hidden');
        
        const bar = document.getElementById('upload-bar');
        const status = document.getElementById('upload-status');
        
        bar.style.width = '20%';
        status.textContent = 'Extracting document structure...';

        const formData = new FormData();
        formData.append('file', file);

        try {
            // Simulate AI thinking stages
            setTimeout(() => { if(status.textContent.includes('structure')) { bar.style.width = '45%'; status.textContent = 'Running NLP models...'; }}, 1500);
            setTimeout(() => { if(status.textContent.includes('NLP')) { bar.style.width = '75%'; status.textContent = 'Generating insights...'; }}, 3000);

            const res = await fetch(`${this.API}/api/upload`, { method: 'POST', body: formData });
            const data = await res.json();
            
            if (!res.ok) throw new Error(data.error || 'Upload failed');

            bar.style.width = '100%';
            status.textContent = 'Analysis complete!';
            
            this.setActiveDoc(data.document_id, data.filename);
            
            setTimeout(() => {
                progress.classList.add('hidden');
                document.getElementById('upload-success').classList.remove('hidden');
                document.getElementById('success-filename').textContent = data.filename;
                this.loadDocuments();
                this.loadProgress();
            }, 600);
            
        } catch(err) {
            progress.classList.add('hidden');
            document.getElementById('upload-zone').classList.remove('hidden');
            this.showToast(err.message, 'error');
        }
    }

    /* ─── Documents ─── */
    
    async loadDocuments() {
        try {
            const res = await fetch(`${this.API}/api/documents`);
            const data = await res.json();
            const docs = data.documents || [];
            
            const hdrDocs = document.getElementById('hdr-docs');
            if(hdrDocs) hdrDocs.textContent = `${docs.length} Docs`;

            const grid = document.getElementById('documents-grid');
            if(!grid) return;

            if (!docs.length) {
                grid.innerHTML = `<div class="empty-state" style="grid-column: 1/-1"><div class="icon">📚</div><h3>Library Empty</h3><p>Upload materials to build your knowledge base.</p></div>`;
                return;
            }

            grid.innerHTML = docs.map(doc => `
                <div class="doc-card" onclick="app.selectDocument(${doc.id}, '${this.escAttr(doc.filename)}')">
                    <div class="doc-card-header">
                        <div class="doc-icon">${doc.filename.endsWith('.pdf') ? '📄' : '📝'}</div>
                        <div class="doc-info">
                            <div class="doc-name">${this.esc(doc.filename)}</div>
                            <div class="doc-date">${new Date(doc.created_at).toLocaleDateString()}</div>
                        </div>
                    </div>
                    <div class="doc-badges">
                        <span class="doc-badge ${doc.has_summary?'has':''}">${doc.has_summary?'✓':'○'} Summary</span>
                        <span class="doc-badge ${doc.has_questions?'has':''}">${doc.has_questions?'✓':'○'} Q&A</span>
                        <span class="doc-badge ${doc.has_mcqs?'has':''}">${doc.has_mcqs?'✓':'○'} Quiz</span>
                    </div>
                    <div class="doc-actions">
                        <button class="btn btn-primary btn-sm" onclick="event.stopPropagation(); app.generateSummary(${doc.id}, '${this.escAttr(doc.filename)}')">Insights</button>
                        <button class="btn btn-secondary btn-sm" onclick="event.stopPropagation(); app.generateQuestions(${doc.id}, '${this.escAttr(doc.filename)}')">Questions</button>
                    </div>
                </div>
            `).join('');
            
        } catch(err) { console.error('Failed to load documents'); }
    }

    async selectDocument(docId, name) {
        this.setActiveDoc(docId, name);
        try {
            const res = await fetch(`${this.API}/api/documents/${docId}`);
            const doc = await res.json();
            
            if (doc.summary) {
                this.renderSummary(JSON.parse(doc.summary), doc.filename);
                this.switchTab('summary');
            } else {
                this.generateSummary(docId, name);
            }
        } catch(err) { this.showToast('Failed to load document details', 'error'); }
    }

    /* ─── Summarization ─── */
    
    async generateSummary(docId = this.currentDocId, name = this.currentDocName) {
        if(!docId) return;
        this.setActiveDoc(docId, name);
        
        const content = document.getElementById('summary-content');
        content.innerHTML = `
            <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; padding: 64px 0;">
                <div class="ai-thinking-anim"><div class="ai-core"></div></div>
                <h3 style="margin-top:24px">AI is generating summary...</h3>
            </div>
        `;
        this.switchTab('summary');

        try {
            const res = await fetch(`${this.API}/api/documents/${docId}/summarize`, {method: 'POST'});
            const data = await res.json();
            if (!res.ok) throw new Error(data.error);
            
            this.renderSummary(data, name);
            this.showToast('Analysis complete', 'success');
        } catch(err) { 
            content.innerHTML = `<div class="empty-state"><div class="icon">⚠️</div><h3>Generation Failed</h3><p>${err.message}</p></div>`;
            this.showToast(err.message, 'error'); 
        }
    }

    renderSummary(data, filename) {
        document.getElementById('summary-doc-name').textContent = filename || 'Summary';
        document.getElementById('summary-actions').classList.remove('hidden');
        
        const content = document.getElementById('summary-content');
        
        const kps = (data.key_points || []).map((kp, i) => `
            <div class="key-point" style="animation: slideInRight 0.4s ease forwards; animation-delay: ${i*0.1}s; opacity:0">
                <div class="kp-bullet">✦</div>
                <div style="font-size: 15px;">${this.esc(kp)}</div>
            </div>
        `).join('');

        content.innerHTML = `
            <div class="summary-container">
                <div class="summary-box" style="animation: fadeIn 0.4s ease">
                    <h3>Executive Overview</h3>
                    <div class="summary-text">${this.esc(data.summary)}</div>
                </div>
                ${kps ? `<div class="key-points-grid">${kps}</div>` : ''}
            </div>
        `;
    }

    /* ─── Questions ─── */
    
    async generateQuestions(docId = this.currentDocId, name = this.currentDocName) {
        if(!docId) return;
        this.setActiveDoc(docId, name);
        
        const content = document.getElementById('questions-content');
        content.innerHTML = `<div style="display:flex; flex-direction:column; align-items:center; padding: 64px 0;"><div class="ai-thinking-anim"><div class="ai-core"></div></div><h3 style="margin-top:24px">Generating active recall set...</h3></div>`;
        this.switchTab('questions');

        try {
            const res = await fetch(`${this.API}/api/documents/${docId}/questions`, {method: 'POST'});
            const data = await res.json();
            if (!res.ok) throw new Error(data.error);
            
            this.renderQuestions(data, name);
        } catch(err) { 
            content.innerHTML = `<div class="empty-state"><p>${err.message}</p></div>`;
            this.showToast(err.message, 'error'); 
        }
    }

    renderQuestions(data, filename) {
        document.getElementById('questions-doc-name').textContent = filename || 'Practice Set';
        document.getElementById('questions-actions').classList.remove('hidden');
        
        const content = document.getElementById('questions-content');
        
        const renderQ = (list) => list.map((q, i) => `
            <div class="question-card" style="animation: slideUpFade 0.4s ease forwards; animation-delay: ${i*0.05}s; opacity:0">
                <div class="question-header">
                    <span class="q-badge">${q.type === 'short' ? 'Brief' : 'Detailed'}</span>
                </div>
                <div class="question-text">${this.esc(q.question)}</div>
                ${q.answer_hint ? `
                    <div class="question-hint-wrap">
                        <div class="hint-toggle" onclick="this.parentElement.parentElement.classList.toggle('show-hint')">
                            <span>👁️</span> Reveal AI Hint
                        </div>
                        <div class="hint-content">${this.esc(q.answer_hint)}</div>
                    </div>
                ` : ''}
            </div>
        `).join('');

        content.innerHTML = `
            <div class="questions-container">
                <div class="q-group-title">Core Concepts</div>
                ${renderQ(data.short_questions || [])}
                ${data.long_questions?.length ? `<div class="q-group-title" style="margin-top:40px">Deep Dive</div>${renderQ(data.long_questions)}` : ''}
            </div>
        `;
    }

    /* ─── Quiz Mode ─── */
    
    async generateMCQs(docId = this.currentDocId) {
        if(!docId) return;
        this.switchTab('quiz');
        
        const content = document.getElementById('quiz-content');
        content.innerHTML = `<div style="display:flex; flex-direction:column; align-items:center; padding: 100px 0;"><div class="ai-thinking-anim"><div class="ai-core"></div></div><h3 style="margin-top:24px">Building immersive quiz...</h3></div>`;

        try {
            const res = await fetch(`${this.API}/api/documents/${docId}/mcqs`, {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({num_mcqs: 5})
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error);
            
            this.renderQuiz(data.mcqs, docId);
        } catch(err) { 
            content.innerHTML = `<div class="empty-state"><p>${err.message}</p></div>`;
            this.showToast(err.message, 'error'); 
        }
    }

    renderQuiz(mcqs, docId) {
        const content = document.getElementById('quiz-content');
        
        const cards = mcqs.map((mcq, i) => {
            const opts = Object.entries(mcq.options).map(([l, t]) => `
                <div class="mcq-option" data-q="${i}" data-a="${l}" onclick="app.selectOption(this)">
                    <div class="opt-letter">${l}</div>
                    <div class="opt-text">${this.esc(t)}</div>
                </div>
            `).join('');
            
            return `
                <div class="mcq-card" id="mcq-${i}" style="${i>0?'display:none;':''} animation: fadeIn 0.4s ease;">
                    <div class="mcq-question">${this.esc(mcq.question)}</div>
                    <div class="mcq-options">${opts}</div>
                    <div class="mcq-explanation" id="explain-${i}">${this.esc(mcq.explanation || '')}</div>
                </div>
            `;
        }).join('');

        content.innerHTML = `
            <div class="quiz-container">
                <div class="quiz-header">
                    <div>Focus Mode</div>
                    <div class="quiz-progress"><div class="quiz-progress-bar" id="quiz-bar"></div></div>
                    <div class="quiz-score"><span id="quiz-curr">1</span> / ${mcqs.length}</div>
                </div>
                <div id="quiz-cards-wrap">${cards}</div>
                
                <div style="display:flex; justify-content:space-between; margin-top:24px;">
                    <button class="btn btn-secondary" id="btn-quiz-prev" style="visibility:hidden" onclick="app.navQuiz(-1)">Previous</button>
                    <button class="btn btn-glow" id="btn-quiz-next" onclick="app.navQuiz(1)">Next Question</button>
                    <button class="btn btn-primary hidden" id="btn-quiz-submit" onclick="app.submitQuiz(${docId}, ${mcqs.length})">Submit Quiz</button>
                </div>
            </div>
        `;
        
        this.currentQuizData = { total: mcqs.length, current: 0 };
        this.updateQuizUI();
    }

    selectOption(el) {
        const q = el.dataset.q;
        document.querySelectorAll(`.mcq-option[data-q="${q}"]`).forEach(o => o.classList.remove('selected'));
        el.classList.add('selected');
        
        // Auto-advance
        setTimeout(() => { if(this.currentQuizData.current < this.currentQuizData.total - 1) this.navQuiz(1); }, 400);
    }

    navQuiz(dir) {
        const c = this.currentQuizData;
        const target = c.current + dir;
        if(target < 0 || target >= c.total) return;
        
        document.getElementById(`mcq-${c.current}`).style.display = 'none';
        document.getElementById(`mcq-${target}`).style.display = 'block';
        c.current = target;
        this.updateQuizUI();
    }

    updateQuizUI() {
        const c = this.currentQuizData;
        document.getElementById('quiz-curr').textContent = c.current + 1;
        document.getElementById('quiz-bar').style.width = `${((c.current)/c.total)*100}%`;
        
        document.getElementById('btn-quiz-prev').style.visibility = c.current > 0 ? 'visible' : 'hidden';
        
        if (c.current === c.total - 1) {
            document.getElementById('btn-quiz-next').classList.add('hidden');
            document.getElementById('btn-quiz-submit').classList.remove('hidden');
        } else {
            document.getElementById('btn-quiz-next').classList.remove('hidden');
            document.getElementById('btn-quiz-submit').classList.add('hidden');
        }
    }

    async submitQuiz(docId, total) {
        const answers = {};
        document.querySelectorAll('.mcq-option.selected').forEach(el => { answers[el.dataset.q] = el.dataset.a; });
        if(Object.keys(answers).length < total) return this.showToast('Please answer all questions', 'error');

        document.getElementById('btn-quiz-submit').innerHTML = 'Grading...';

        try {
            const res = await fetch(`${this.API}/api/quiz/submit`, {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({document_id: docId, answers})
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.error);
            
            this.showQuizResults(data);
        } catch(err) { this.showToast(err.message, 'error'); document.getElementById('btn-quiz-submit').innerHTML = 'Submit Quiz'; }
    }

    showQuizResults(data) {
        // Show all cards
        for(let i=0; i<this.currentQuizData.total; i++) {
            document.getElementById(`mcq-${i}`).style.display = 'block';
        }
        
        // Hide nav
        document.getElementById('btn-quiz-prev').classList.add('hidden');
        document.getElementById('btn-quiz-submit').classList.add('hidden');
        
        // Mark answers
        data.results.forEach((r, i) => {
            const card = document.getElementById(`mcq-${i}`);
            card.querySelectorAll('.mcq-option').forEach(opt => {
                if(opt.dataset.a === r.correct_answer) opt.classList.add('correct');
                else if(opt.dataset.a === r.user_answer && !r.is_correct) opt.classList.add('wrong');
            });
            document.getElementById(`explain-${i}`).classList.add('show');
        });
        
        const wrap = document.getElementById('quiz-cards-wrap');
        wrap.insertAdjacentHTML('afterbegin', `
            <div class="quiz-results" style="animation: slideUpFade 0.5s ease">
                <div style="font-size: 14px; color: var(--accent-primary); text-transform: uppercase; letter-spacing: 1px; font-weight: 700; margin-bottom: 16px;">Assessment Complete</div>
                <div class="res-score">${data.percentage}%</div>
                <p style="color: var(--text-muted); font-size: 16px;">You answered ${data.score} out of ${data.total} correctly.</p>
                <div style="margin-top: 32px; display: flex; gap: 16px; justify-content: center;">
                    <button class="btn btn-secondary" onclick="app.generateMCQs()">Try Again</button>
                    <button class="btn btn-glow" onclick="app.switchTab('dashboard')">View Intelligence</button>
                </div>
            </div>
        `);
        
        document.getElementById('quiz-bar').style.width = '100%';
        this.loadProgress();
    }

    /* ─── Dashboard ─── */
    
    async loadProgress() {
        try {
            const res = await fetch(`${this.API}/api/progress`);
            const s = await res.json();
            
            document.getElementById('stat-avg-score').textContent = `${Math.round(s.avg_score||0)}%`;
            document.getElementById('stat-quizzes').textContent = s.total_quizzes || 0;
            document.getElementById('stat-docs').textContent = s.total_documents || 0;
            
            const hdrQuiz = document.getElementById('hdr-quizzes');
            if(hdrQuiz) hdrQuiz.textContent = `${s.total_quizzes||0} Quizzes`;

            this.renderScoreChart(s.recent_scores || []);
            this.renderHistory(s.recent_scores || []);
        } catch(err) {}
    }

    renderScoreChart(scores) {
        const canvas = document.getElementById('chart-scores');
        if(!canvas) return;
        if (this.scoreChart) this.scoreChart.destroy();
        
        if (!scores.length) return;

        const labels = scores.map((_,i) => `Attempt ${scores.length-i}`).reverse();
        const data = scores.map(s => s.percentage).reverse();

        this.scoreChart = new Chart(canvas, {
            type: 'line',
            data: {
                labels,
                datasets: [{
                    label: 'Score %', data, fill: true,
                    borderColor: '#8B5CF6', backgroundColor: 'rgba(139, 92, 246, 0.1)',
                    tension: 0.4, pointBackgroundColor: '#8B5CF6', pointBorderColor: '#05050A',
                    pointBorderWidth: 2, pointRadius: 4, borderWidth: 2
                }]
            },
            options: {
                responsive: true, plugins: {legend: {display: false}},
                scales: {
                    y: {beginAtZero: true, max: 100, grid: {color: 'rgba(255,255,255,0.05)'}, ticks: {color: '#71717A'}},
                    x: {grid: {display: false}, ticks: {color: '#71717A'}}
                }
            }
        });
    }

    renderHistory(scores) {
        const el = document.getElementById('attempts-list');
        if(!el) return;
        
        if (!scores.length) { el.innerHTML = '<div class="empty-state" style="padding: 24px;"><p>No activity yet.</p></div>'; return; }

        el.innerHTML = scores.map(s => {
            const p = Math.round(s.percentage);
            const cls = p >= 80 ? 'good' : p >= 50 ? 'avg' : 'bad';
            return `
                <div class="history-item">
                    <div class="hi-score ${cls}">${p}%</div>
                    <div class="hi-details">
                        <div class="hi-title">${this.esc(s.filename)}</div>
                        <div class="hi-date">${new Date(s.attempted_at).toLocaleDateString()}</div>
                    </div>
                </div>
            `;
        }).join('');
    }

    /* ─── Utils ─── */
    
    showToast(message, type='info') {
        const container = document.getElementById('toast-container');
        if(!container) return;
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `<div style="font-size:20px">${type==='error'?'⚠️':type==='success'?'✅':'ℹ️'}</div> <div>${message}</div>`;
        container.appendChild(toast);
        setTimeout(() => { toast.style.opacity='0'; toast.style.transform='translateX(100%)'; setTimeout(()=>toast.remove(),300); }, 4000);
    }

    esc(str) {
        if(!str) return '';
        const d = document.createElement('div'); d.textContent = str; return d.innerHTML;
    }
    escAttr(str) { return (str||'').replace(/'/g, "\\'").replace(/"/g, '&quot;'); }
}

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    new StudyApp();
});
