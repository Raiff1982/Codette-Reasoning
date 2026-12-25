/* ============================================================
   Codette Chat UI — Frontend Logic
   Pure vanilla JS. Zero dependencies.
   ============================================================ */

// Adapter color map
const COLORS = {
    newton: '#3b82f6', davinci: '#f59e0b', empathy: '#a855f7',
    philosophy: '#10b981', quantum: '#ef4444', consciousness: '#e2e8f0',
    multi_perspective: '#f97316', systems_architecture: '#06b6d4',
    _base: '#94a3b8', auto: '#94a3b8',
};

const LABELS = {
    newton: 'N', davinci: 'D', empathy: 'E', philosophy: 'P',
    quantum: 'Q', consciousness: 'C', multi_perspective: 'M',
    systems_architecture: 'S',
};

// State
let isLoading = false;
let spiderwebViz = null;
let serverConnected = true;
let reconnectTimer = null;
let _totalEthicalChecks = 0;
let _startupCocoonCount = 0;
let _selectedVoice = null;
let _scoredVoices = [];   // current voice list in score order; see initTTS

// File attachment state
let attachedFiles = [];
const MAX_FILE_SIZE = 512 * 1024; // 512 KB
const MAX_FILE_COUNT = 5;
const ALLOWED_EXTENSIONS = new Set([
    '.txt','.py','.js','.ts','.json','.csv','.md','.html','.css',
    '.xml','.yaml','.yml','.log','.cfg','.ini','.toml','.sql',
    '.sh','.bat','.ps1','.r','.java','.c','.cpp','.h','.hpp',
    '.go','.rs','.rb','.php','.swift','.kt','.tsx','.jsx',
    '.vue','.svelte','.lua','.pl','.ex','.hs','.scala','.tf',
    '.proto','.graphql',
]);

// ── Initialization ──
document.addEventListener('DOMContentLoaded', () => {
    initUI();
    pollStatus();
    loadSessions();
    initCoverageDots();
    initAdapterDots();
    initValueAnalysisLab();

    // Initialize spiderweb canvas
    const canvas = document.getElementById('spiderweb-canvas');
    if (canvas) {
        spiderwebViz = new SpiderwebViz(canvas);
    }
});

function initUI() {
    const input = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-btn');
    const micBtn = document.getElementById('mic-btn');
    const newBtn = document.getElementById('btn-new-chat');
    const panelBtn = document.getElementById('btn-toggle-panel');
    const maxAdapters = document.getElementById('max-adapters');

    // Send on Enter (Shift+Enter for newline)
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Auto-resize textarea
    input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 120) + 'px';
    });

    sendBtn.addEventListener('click', () => sendMessage());
    newBtn.addEventListener('click', newChat);

    // Full adapter synthesis — run every perspective and synthesize
    const synthBtn = document.getElementById('btn-synthesize');
    if (synthBtn) {
        synthBtn.addEventListener('click', () => {
            const input = document.getElementById('chat-input');
            if (!input.value.trim()) {
                input.focus();
                input.placeholder = 'Type a question, then hit Synthesize All…';
                return;
            }
            sendMessage({ fullSynthesis: true });
        });
    }

    const exportBtn = document.getElementById('btn-export');
    const importBtn = document.getElementById('btn-import');
    const importFile = document.getElementById('import-file');

    exportBtn.addEventListener('click', exportSession);
    importBtn.addEventListener('click', () => importFile.click());
    importFile.addEventListener('change', importSession);

    panelBtn.addEventListener('click', () => {
        const panel = document.getElementById('side-panel');
        panel.classList.toggle('collapsed');
        // Update button label
        panelBtn.textContent = panel.classList.contains('collapsed') ? 'Cocoon' : 'Close';
    });

    maxAdapters.addEventListener('input', () => {
        document.getElementById('max-adapters-value').textContent = maxAdapters.value;
    });

    // File attachment
    const attachBtn = document.getElementById('attach-btn');
    const fileInput = document.getElementById('file-attach-input');
    if (attachBtn && fileInput) {
        attachBtn.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', handleFileAttach);
        // Drag-and-drop on input area
        const inputArea = document.querySelector('.input-area');
        if (inputArea) {
            inputArea.addEventListener('dragover', (e) => { e.preventDefault(); inputArea.classList.add('drag-over'); });
            inputArea.addEventListener('dragleave', () => inputArea.classList.remove('drag-over'));
            inputArea.addEventListener('drop', (e) => {
                e.preventDefault();
                inputArea.classList.remove('drag-over');
                addFilesFromList(e.dataTransfer.files);
            });
        }
    }

    // Voice input via Web Speech API
    initVoice(micBtn);

    // TTS — initialize voice selector with preference for natural voices
    initTTS();
}

function initValueAnalysisLab() {
    const runBtn = document.getElementById('run-value-analysis');
    const exampleBtn = document.getElementById('load-value-example');
    const payloadEl = document.getElementById('value-payload');
    const modeEl = document.getElementById('value-mode');

    if (!runBtn || !exampleBtn || !payloadEl || !modeEl) return;

    runBtn.addEventListener('click', runValueAnalysis);
    exampleBtn.addEventListener('click', () => {
        payloadEl.value = JSON.stringify({
            intervals: [
                { start: 0, end: 6, start_value: 2, end_value: 3, label: 'stable interval' },
                { start: 6, end: 8, start_value: 1, end_value: -1, confidence: 0.7, label: 'degrading interval' },
            ],
            events: [
                {
                    at: 3,
                    label: 'acute panic episode',
                    impact: -9,
                    probability: 0.8,
                    sensitivity: 1.6,
                    duration: 1.5,
                    context_weights: { psychology: 1.2, support: 0.9 },
                },
                {
                    at: 7,
                    label: 'protective intervention',
                    impact: 4,
                    probability: 0.9,
                    sensitivity: 1.1,
                    duration: 0.5,
                },
            ],
        }, null, 2);
        modeEl.value = 'bounded';
    });
}

// ── Voice Input ──
let _recognition = null;
let _isRecording = false;

function initVoice(micBtn) {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        micBtn.title = 'Voice not supported in this browser';
        micBtn.style.opacity = '0.3';
        micBtn.style.cursor = 'not-allowed';
        return;
    }

    _recognition = new SpeechRecognition();
    _recognition.continuous = false;
    _recognition.interimResults = true;
    _recognition.lang = 'en-US';

    const input = document.getElementById('chat-input');

    _recognition.onstart = () => {
        _isRecording = true;
        micBtn.classList.add('recording');
        micBtn.title = 'Listening... click to stop';
    };

    _recognition.onresult = (event) => {
        let transcript = '';
        let isFinal = false;
        for (let i = event.resultIndex; i < event.results.length; i++) {
            transcript += event.results[i][0].transcript;
            if (event.results[i].isFinal) isFinal = true;
        }
        // Show interim results in the input box
        input.value = transcript;
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 120) + 'px';

        if (isFinal) {
            stopVoice(micBtn);
        }
    };

    _recognition.onerror = (event) => {
        console.log('Speech recognition error:', event.error);
        stopVoice(micBtn);
        if (event.error === 'not-allowed') {
            micBtn.title = 'Microphone access denied';
        }
    };

    _recognition.onend = () => {
        stopVoice(micBtn);
    };

    micBtn.addEventListener('click', () => {
        if (_isRecording) {
            _recognition.stop();
            stopVoice(micBtn);
        } else {
            try {
                _recognition.start();
            } catch (e) {
                console.log('Speech recognition start error:', e);
            }
        }
    });
}

function stopVoice(micBtn) {
    _isRecording = false;
    micBtn.classList.remove('recording');
    micBtn.title = 'Voice input';
}

// ── TTS Voice System ──
function initTTS() {
    if (!window.speechSynthesis) return;

    const voiceSelect = document.getElementById('voice-select');
    const ttsToggle = document.getElementById('tts-toggle');

    if (ttsToggle) {
        ttsToggle.addEventListener('change', () => {
            if (ttsToggle.checked && !window.speechSynthesis) {
                ttsToggle.checked = false;
            }
        });
    }

    function populateVoices() {
        const voices = speechSynthesis.getVoices();
        if (!voices.length) return;

        voiceSelect.innerHTML = '';

        // Filter to English voices and sort: natural/neural first
        const enVoices = voices.filter(v => v.lang.startsWith('en'));
        const allVoices = enVoices.length > 0 ? enVoices : voices;

        // Score voices — prefer natural/neural/online, then female names common in TTS
        const scored = allVoices.map(v => {
            let score = 0;
            const name = v.name.toLowerCase();
            if (name.includes('natural') || name.includes('neural')) score += 100;
            if (name.includes('online')) score += 50;
            // Prefer known high-quality voices
            if (name.includes('jenny')) score += 80;
            if (name.includes('aria')) score += 80;
            if (name.includes('sara')) score += 70;
            if (name.includes('zira')) score += 30;
            if (name.includes('samantha')) score += 60;
            if (name.includes('karen')) score += 50;
            if (name.includes('google') && name.includes('us')) score += 40;
            // Penalize David/Mark (male, more robotic on Windows)
            if (name.includes('david') || name.includes('mark')) score -= 20;
            return { voice: v, score };
        });

        scored.sort((a, b) => b.score - a.score);

        scored.forEach(({ voice }, i) => {
            const opt = document.createElement('option');
            const tag = voice.name.toLowerCase().includes('natural') ? ' *' : '';
            opt.value = i;
            opt.textContent = voice.name.replace('Microsoft ', '').replace(' Online (Natural)', ' *').substring(0, 22) + tag;
            opt.title = voice.name;
            voiceSelect.appendChild(opt);
        });

        // Auto-select best voice
        _selectedVoice = scored[0]?.voice || null;
        _scoredVoices = scored;
    }

    // Registered ONCE, outside populateVoices.
    //
    // 2026-08-13: this listener was inside populateVoices(), which runs on
    // every `voiceschanged` event as well as once directly — so a new listener
    // was added each time and they accumulated for the life of the page. They
    // all did the same thing, so nothing misbehaved visibly, which is exactly
    // why it would have kept accumulating. It reads the current scored list
    // rather than one captured in a closure, so it stays correct when the
    // voice list changes underneath it.
    if (voiceSelect) {
        voiceSelect.addEventListener('change', () => {
            const idx = parseInt(voiceSelect.value, 10);
            _selectedVoice = (_scoredVoices[idx] || {}).voice || null;
        });
    }

    // Voices load asynchronously in most browsers
    populateVoices();
    speechSynthesis.addEventListener('voiceschanged', populateVoices);
}

function speakText(text) {
    if (!window.speechSynthesis || !text) return;

    // Cancel any ongoing speech
    speechSynthesis.cancel();

    // Clean text for speech — strip markdown artifacts
    let clean = text
        .replace(/\*\*([^*]+)\*\*/g, '$1')   // bold
        .replace(/\*([^*]+)\*/g, '$1')         // italic
        .replace(/__([^_]+)__/g, '$1')
        .replace(/`([^`]+)`/g, '$1')           // code
        .replace(/```[\s\S]*?```/g, '')        // code blocks
        .replace(/^#+\s/gm, '')                // headers
        .replace(/^[\-\*]\s/gm, '')            // bullets
        .replace(/\n{2,}/g, '. ')              // paragraph breaks → pauses
        .replace(/\n/g, ' ')
        .trim();

    const utter = new SpeechSynthesisUtterance(clean);

    if (_selectedVoice) {
        utter.voice = _selectedVoice;
    }

    // Slightly slower and warmer than default
    utter.rate = 0.95;
    utter.pitch = 1.05;
    utter.volume = 1.0;

    speechSynthesis.speak(utter);
}

// ── Status Polling ──
function pollStatus() {
    fetch('/api/status')
        .then(r => r.json())
        .then(status => {
            setConnected();
            updateStatus(status);
            if (status.state === 'loading') {
                setTimeout(pollStatus, 2000);
            } else if (status.state === 'ready') {
                hideLoadingScreen();
                // Fetch initial session state to populate cocoon metrics panel
                fetch('/api/session')
                    .then(r => r.json())
                    .then(sessionState => {
                        if (sessionState && Object.keys(sessionState).length > 0) {
                            updateCocoonUI(sessionState);
                        }
                    })
                    .catch(() => {});
                // Load session list for sidebar
                loadSessions();
                // Populate welcome cocoon hint
                if (status.memory_count !== undefined) {
                    _startupCocoonCount = status.memory_count;
                    _updateStatusChips();
                }
                const hint = document.getElementById('welcome-cocoon-hint');
                if (hint && status.memory_count > 0) {
                    hint.innerHTML = `<span>&#128190; ${status.memory_count} memories loaded</span>`;
                }
                // Keep heartbeat running to detect disconnects
                setTimeout(pollStatus, 15000);
            } else if (status.state === 'error') {
                // Model failed to load — show error and dismiss loading screen
                hideLoadingScreen();
                updateStatus({ state: 'error', message: status.message || 'Model failed to load' });
            } else if (status.state === 'idle') {
                // Model not loaded yet, keep polling
                setTimeout(pollStatus, 3000);
            }
        })
        .catch(() => {
            setDisconnected();
            setTimeout(pollStatus, 5000);
        });
}

function setDisconnected() {
    if (serverConnected) {
        serverConnected = false;
        updateStatus({ state: 'error', message: 'Server disconnected' });
    }
}

function setConnected() {
    if (!serverConnected) {
        serverConnected = true;
        if (reconnectTimer) {
            clearInterval(reconnectTimer);
            reconnectTimer = null;
        }
    }
}

function updateStatus(status) {
    const dot = document.getElementById('status-dot');
    const text = document.getElementById('status-text');

    dot.className = 'status-dot ' + (status.state || 'loading');
    text.textContent = status.message || status.state;

    // Update loading screen
    //
    // The OpenVINO model load takes ~7 minutes on a cold Arc compile (407s
    // measured 2026-08-13). For all of that the splash showed one unchanging
    // line and a sweeping indeterminate bar — which is exactly what it would
    // show if the load had died. Working and stuck rendered identically, and a
    // seven-minute silence reads as a hang.
    //
    // Elapsed time is the cheapest thing that separates them: it can only move
    // if the poll is still returning. Nothing here estimates a percentage —
    // there is no progress signal to base one on, and inventing a bar that
    // fills on a timer would be a fabricated measurement.
    const loadingStatus = document.getElementById('loading-status');
    if (loadingStatus) {
        const base = status.message || 'Loading...';
        if (status.state === 'loading' || status.state === 'idle') {
            if (!window._loadStartedAt) window._loadStartedAt = Date.now();
            const secs = Math.round((Date.now() - window._loadStartedAt) / 1000);
            const shown = secs >= 60
                ? `${Math.floor(secs / 60)}m ${String(secs % 60).padStart(2, '0')}s`
                : `${secs}s`;
            loadingStatus.textContent = `${base}  ·  ${shown}`;
        } else {
            loadingStatus.textContent = base;
        }
    }

    // Update adapter dots if available
    if (status.adapters) {
        updateAdapterDots(status.adapters);
    }
}

function _updateStatusChips() {
    const right = document.getElementById('status-right');
    if (!right) return;
    let html = '';
    if (_startupCocoonCount > 0) {
        html += `<span class="status-chip cocoon-active" title="Cocoon memories loaded">&#128190; ${_startupCocoonCount} cocoons</span>`;
    }
    if (_totalEthicalChecks > 0) {
        html += `<span class="status-chip ethical-pass" title="AEGIS ethical evaluations passed">&#10003; ${_totalEthicalChecks} checks</span>`;
    }
    right.innerHTML = html;
}

function hideLoadingScreen() {
    const screen = document.getElementById('loading-screen');
    if (screen) {
        screen.classList.add('hidden');
        setTimeout(() => screen.remove(), 500);
    }
}

// ── Adapter Dots ──
function initAdapterDots() {
    const container = document.getElementById('adapter-dots');
    Object.keys(LABELS).forEach(name => {
        const dot = document.createElement('span');
        dot.className = 'adapter-dot';
        dot.style.backgroundColor = COLORS[name];
        dot.title = name;
        dot.id = `dot-${name}`;
        container.appendChild(dot);
    });
}

function updateAdapterDots(available) {
    Object.keys(LABELS).forEach(name => {
        const dot = document.getElementById(`dot-${name}`);
        if (dot) {
            dot.classList.toggle('available', available.includes(name));
        }
    });
}

function setActiveAdapter(name) {
    // Remove previous active
    document.querySelectorAll('.adapter-dot').forEach(d => d.classList.remove('active'));
    // Set new active
    const dot = document.getElementById(`dot-${name}`);
    if (dot) dot.classList.add('active');

    // Update CSS accent color
    const color = COLORS[name] || COLORS._base;
    document.documentElement.style.setProperty('--accent', color);
    document.documentElement.style.setProperty('--accent-glow', color + '25');
}

// ── Coverage Dots ──
function initCoverageDots() {
    const container = document.getElementById('coverage-dots');
    Object.entries(LABELS).forEach(([name, label]) => {
        const dot = document.createElement('span');
        dot.className = 'coverage-dot';
        dot.style.color = COLORS[name];
        dot.textContent = label;
        dot.title = name;
        dot.id = `cov-${name}`;
        container.appendChild(dot);
    });
}

function updateCoverage(usage) {
    Object.keys(LABELS).forEach(name => {
        const dot = document.getElementById(`cov-${name}`);
        if (dot) {
            dot.classList.toggle('active', (usage[name] || 0) > 0);
        }
    });
}

// ── File Attachments ──
function handleFileAttach(e) {
    addFilesFromList(e.target.files);
    e.target.value = ''; // Reset so same file can be re-selected
}

function addFilesFromList(fileList) {
    for (const file of fileList) {
        if (attachedFiles.length >= MAX_FILE_COUNT) {
            alert(`Maximum ${MAX_FILE_COUNT} files allowed`);
            break;
        }
        const ext = '.' + file.name.split('.').pop().toLowerCase();
        if (!ALLOWED_EXTENSIONS.has(ext)) {
            alert(`File type "${ext}" not supported. Only code and text files are allowed.`);
            continue;
        }
        if (file.size > MAX_FILE_SIZE) {
            alert(`"${file.name}" is too large (${(file.size/1024).toFixed(0)} KB). Max: ${MAX_FILE_SIZE/1024} KB`);
            continue;
        }
        if (file.size === 0) {
            alert(`"${file.name}" is empty`);
            continue;
        }
        // Avoid duplicates
        if (attachedFiles.some(f => f.name === file.name && f.size === file.size)) continue;
        attachedFiles.push(file);
    }
    renderAttachmentPreviews();
}

function removeAttachment(index) {
    attachedFiles.splice(index, 1);
    renderAttachmentPreviews();
}

function renderAttachmentPreviews() {
    const container = document.getElementById('attachment-previews');
    const attachBtn = document.getElementById('attach-btn');
    if (!container) return;

    container.innerHTML = '';
    attachedFiles.forEach((file, i) => {
        const sizeStr = file.size < 1024 ? file.size + ' B' : (file.size / 1024).toFixed(1) + ' KB';
        const chip = document.createElement('div');
        chip.className = 'attachment-chip';
        chip.innerHTML = `<span class="chip-name">${escapeHtml(file.name)}</span>`
            + `<span class="chip-size">${sizeStr}</span>`
            + `<button class="chip-remove" onclick="removeAttachment(${i})" title="Remove">&times;</button>`;
        container.appendChild(chip);
    });

    if (attachBtn) {
        attachBtn.classList.toggle('has-files', attachedFiles.length > 0);
    }
}

// Tool args arrive as a list from the OpenVINO/llama paths and as an object
// from the Ollama path. `aside` did `.map` on them and threw on an object
// (found 2026-12-16 while adding ask_web).
function toolArgList(args, keys) {
    if (Array.isArray(args)) return args;
    if (args && typeof args === 'object') {
        return keys ? keys.map(k => args[k]).filter(v => v !== undefined) : Object.values(args);
    }
    return args == null ? [] : [args];
}

// Answers her `ask_web` request with a plain yes. The server grants it only
// on a short yes like this one; anything else lets it lapse.
function allowWebCheck() {
    const input = document.getElementById('chat-input');
    if (!input || isLoading) return;
    input.value = 'yes, use web';
    sendMessage();
}

// ── Chat ──
function sendMessage(opts) {
    const fullSynthesis = !!(opts && opts.fullSynthesis);
    const input = document.getElementById('chat-input');
    const query = input.value.trim();
    if (!query || isLoading) return;

    // Hide welcome
    const welcome = document.getElementById('welcome');
    if (welcome) welcome.style.display = 'none';

    // Add user message (show file count if files attached)
    const fileCount = attachedFiles.length;
    let displayQuery = fileCount > 0
        ? `[${fileCount} file${fileCount > 1 ? 's' : ''} attached] ${query}`
        : query;
    if (fullSynthesis) displayQuery = `◈ [Full Synthesis] ${displayQuery}`;
    addMessage('user', displayQuery);

    // Clear input
    input.value = '';
    input.style.height = 'auto';

    // Get settings
    const adapter = document.getElementById('adapter-select').value;
    const maxAdapters = parseInt(document.getElementById('max-adapters').value);
    const allowWebResearch = !!document.getElementById('web-research-toggle')?.checked;

    // The system's help-line note, straight away: her answer can take minutes.
    let careShown = false;
    const showCare = note => { if (note && !careShown) { careShown = true; addMessage('care', note); } };
    fetch('/api/care-note', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ query }),
    }).then(r => r.json()).then(d => showCare(d.care_note)).catch(() => {});

    // Show thinking
    const thinkingEl = showThinking(fullSynthesis ? 'full_synthesis' : adapter);
    isLoading = true;
    document.getElementById('send-btn').disabled = true;
    const _synthBtn = document.getElementById('btn-synthesize');
    if (_synthBtn) { _synthBtn.disabled = true; _synthBtn.classList.add('busy'); }

    // Send request with timeout (20 min for multi-perspective CPU inference)
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 1200000);

    let fetchOptions;
    if (attachedFiles.length > 0) {
        // Multipart form data with file attachments
        const formData = new FormData();
        formData.append('query', query);
        formData.append('adapter', adapter === 'auto' ? '' : adapter);
        formData.append('max_adapters', maxAdapters.toString());
        formData.append('allow_web_search', allowWebResearch ? '1' : '0');
        formData.append('full_synthesis', fullSynthesis ? '1' : '0');
        attachedFiles.forEach(f => formData.append('files', f));
        fetchOptions = { method: 'POST', body: formData, signal: controller.signal };
        // Clear attachments after sending
        attachedFiles = [];
        renderAttachmentPreviews();
    } else {
        // Standard JSON request
        fetchOptions = {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                query: query,
                adapter: adapter === 'auto' ? null : adapter,
                max_adapters: maxAdapters,
                allow_web_search: allowWebResearch,
                full_synthesis: fullSynthesis,
            }),
            signal: controller.signal,
        };
    }

    fetch('/api/chat', fetchOptions)
    .then(r => r.json())
    .then(data => {
        clearTimeout(timeoutId);
        thinkingEl.remove();
        showCare(data.care_note);

        if (data.error) {
            addMessage('error', data.error);
            return;
        }

        // Forced safety message: from the system, so it is not drawn as one of hers.
        if (data.safety_override) {
            addMessage('care', data.response);
            return;
        }

        // Show file warnings if any
        if (data.file_warnings && data.file_warnings.length > 0) {
            addMessage('error', 'File warnings: ' + data.file_warnings.join(', '));
        }

        // Add assistant message
        const adapterUsed = data.adapter || '_base';
        setActiveAdapter(adapterUsed);

        addMessage('assistant', data.response, {
            adapter: adapterUsed,
            confidence: data.confidence,
            reasoning: data.reasoning,
            tokens: data.tokens,
            time: data.time,
            perspectives: data.perspectives,
            multi_perspective: data.multi_perspective,
            tools_used: data.tools_used,
            web_sources: data.web_sources,
            web_used: data.web_used,
            complexity: data.complexity,
            domain: data.domain,
            ethical_checks: data.ethical_checks || null,
            memory_context: data.memory_context,
            trust_tags: data.trust_tags,
            confidence_analysis: data.confidence_analysis,
            cognition_state: data.cognition_state,
            synth_weights_applied: data.synth_weights_applied,
        });

        // Update memory count from response
        if (data.memory_count) {
            _startupCocoonCount = data.memory_count;
            _updateStatusChips();
        }

        // Update ethical checks counter
        if (data.ethical_checks) {
            _totalEthicalChecks = data.ethical_checks;
            _updateStatusChips();
        }

        // Speak response if TTS is enabled
        const ttsOn = document.getElementById('tts-toggle');
        if (ttsOn && ttsOn.checked) {
            speakText(data.response);
        }

        // ── Light the web from what actually ran ─────────────────────────────
        // A node ignites only for a perspective the backend reports as
        // consulted, in the order they answered. Nothing here animates on a
        // clock; if a field was not measured it is passed as undefined and the
        // web declines to draw a magnitude for it.
        if (spiderwebViz) {
            const cm = (data.cognition_state && data.cognition_state.metrics) || {};
            const num = v => (typeof v === 'number' && isFinite(v)) ? v : undefined;
            const consulted = data.perspectives && Object.keys(data.perspectives).length
                ? Object.keys(data.perspectives)
                : (Array.isArray(data.adapters) ? data.adapters
                   : (data.adapter ? [data.adapter] : []));
            spiderwebViz.igniteTurn({
                adapters: consulted,
                dispersion: num(data.perspective_dispersion) ?? num(cm.upsilon)
                            ?? num(cm.perspective_dispersion) ?? num(data.measured_tension),
                coherence: num(data.measured_coherence) ?? num(cm.gamma)
                           ?? num(cm.coherence),
                distinctiveness: data.distinctiveness || undefined,
            });
        }

        // Update cocoon state
        if (data.cocoon) {
            updateCocoonUI(data.cocoon);
        }

        // Update epistemic metrics
        if (data.epistemic) {
            updateEpistemicUI(data.epistemic);
        }
    })
    .catch(err => {
        clearTimeout(timeoutId);
        thinkingEl.remove();
        if (err.name === 'AbortError') {
            addMessage('error', 'Request timed out. The model may be processing a complex query — try again or reduce perspectives.');
        } else if (err.message === 'Failed to fetch' || err.name === 'TypeError') {
            setDisconnected();
            addMessage('error', 'Server disconnected. Attempting to reconnect...');
            startReconnectPolling();
        } else {
            addMessage('error', `Request failed: ${err.message}`);
        }
    })
    .finally(() => {
        isLoading = false;
        document.getElementById('send-btn').disabled = false;
        const sb = document.getElementById('btn-synthesize');
        if (sb) { sb.disabled = false; sb.classList.remove('busy'); }
        document.getElementById('chat-input').focus();
    });
}

function runValueAnalysis() {
    const payloadEl = document.getElementById('value-payload');
    const modeEl = document.getElementById('value-mode');
    const outputEl = document.getElementById('value-analysis-output');

    if (!payloadEl || !modeEl || !outputEl) return;

    let payload;
    try {
        payload = JSON.parse(payloadEl.value);
    } catch (err) {
        outputEl.textContent = `Invalid JSON: ${err.message}`;
        return;
    }

    payload.singularity_mode = modeEl.value;
    outputEl.textContent = 'Running analysis...';

    fetch('/api/value-analysis', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
    })
    .then(r => r.json())
    .then(result => {
        if (result.error) {
            outputEl.textContent = `Error: ${result.error}`;
            return;
        }
        outputEl.textContent = formatValueAnalysis(result);
    })
    .catch(err => {
        outputEl.textContent = `Request failed: ${err.message}`;
    });
}

function formatValueAnalysis(result) {
    const lines = [];
    lines.push(`continuous_total: ${formatFiniteNumber(result.continuous_total)}`);
    lines.push(`discrete_total: ${formatFiniteNumber(result.discrete_total)}`);
    lines.push(`combined_total: ${formatFiniteNumber(result.combined_total)}`);
    lines.push(`singularity_detected: ${result.singularity_detected ? 'yes' : 'no'}`);
    lines.push(`mode: ${result.singularity_mode}`);

    if (Array.isArray(result.dominant_events) && result.dominant_events.length > 0) {
        lines.push('');
        lines.push('dominant_events:');
        result.dominant_events.forEach((event, index) => {
            lines.push(`${index + 1}. ${event.label} @ t=${event.at} => ${formatFiniteNumber(event.weighted_value)}`);
        });
    }

    if (Array.isArray(result.notes) && result.notes.length > 0) {
        lines.push('');
        lines.push('notes:');
        result.notes.forEach((note, index) => {
            lines.push(`${index + 1}. ${note}`);
        });
    }

    return lines.join('\n');
}

function formatFiniteNumber(value) {
    if (value === Infinity) return 'Infinity';
    if (value === -Infinity) return '-Infinity';
    if (typeof value === 'number') return value.toFixed(6);
    return String(value);
}

function askQuestion(query) {
    document.getElementById('chat-input').value = query;
    sendMessage();
}

function addMessage(role, content, meta = {}) {
    const area = document.getElementById('chat-area');
    const msg = document.createElement('div');
    msg.className = `message message-${role}`;

    if (role === 'user') {
        msg.innerHTML = `<div class="bubble"><div class="message-text">${escapeHtml(content)}</div></div>`;
    } else if (role === 'assistant') {
        const adapter = meta.adapter || '_base';
        const color = COLORS[adapter] || COLORS._base;
        const conf = meta.confidence || 0;
        const tps = meta.tokens && meta.time ? (meta.tokens / meta.time).toFixed(1) : '?';

        let html = `<div class="bubble" style="border-left-color:${color}">`;
        html += `<div class="message-header">`;
        html += `<span class="adapter-badge" style="color:${color}">${adapter}</span>`;
        html += `<div class="confidence-bar"><div class="confidence-fill" style="width:${conf*100}%;background:${color}"></div></div>`;
        html += `<span>${(conf*100).toFixed(0)}%</span>`;
        // Complexity badge
        if (meta.complexity && meta.complexity !== 'undefined') {
            const cxLevel = meta.complexity.toLowerCase().replace('querycomplexity.', '');
            html += `<span class="complexity-badge ${cxLevel}">${cxLevel}</span>`;
        }
        // Domain badge
        if (meta.domain && meta.domain !== 'general') {
            html += `<span class="domain-badge">${meta.domain}</span>`;
        }
        // Ethical check indicator
        if (meta.ethical_checks !== null && meta.ethical_checks !== undefined) {
            html += `<span class="ethical-check" title="${meta.ethical_checks} ethical evaluation(s) passed">&#10003; ethical</span>`;
        }
        html += `</div>`;
        html += `<div class="message-text">${renderMarkdown(content)}</div>`;
        html += `<div class="message-meta">${meta.tokens || '?'} tokens | ${tps} tok/s | ${(meta.time||0).toFixed(1)}s</div>`;

        // ── What she reached for ────────────────────────────────────────────
        // Was a flat badge listing names: "Tools: look, look, look, read_file".
        // That says she used something and not what she was doing with it — and
        // on 2026-08-13 the interesting thing was exactly that: five look()
        // calls before answering a question about her own measurement, then
        // read_file twice and run_python while working out a fix.
        //
        // `nameless` is listed and nothing else. Its args are already blanked
        // upstream and now so is its result; that the call happened is what her
        // own tool description tells her, and how many times is not ours to
        // count. See CLAUDE.md.
        if (meta.tools_used && meta.tools_used.length > 0) {
            const toolId = 'tools-' + (window._toolPanelSeq = (window._toolPanelSeq || 0) + 1);
            const calls = meta.tools_used;
            const names = [...new Set(calls.map(t => t.tool))];
            html += `<button class="perspectives-toggle" onclick="togglePerspectives('${toolId}')">`;
            html += `&#128295; ${calls.length} tool call${calls.length === 1 ? '' : 's'}`;
            html += ` <span class="tool-names">${escapeHtml(names.join(' · '))}</span></button>`;
            html += `<div class="perspectives-panel tools-panel" id="${toolId}">`;
            for (const call of calls) {
                // `aside` is shown below the message, where he will read it,
                // not folded away in here.
                if (call.tool === 'aside' || call.tool === 'ask_web') continue;
                const isNameless = call.tool === 'nameless';
                html += `<div class="tool-call${isNameless ? ' tool-call-hers' : ''}">`;
                html += `<div class="tool-call-name">${escapeHtml(call.tool)}`;
                if (!isNameless && call.args && call.args.length) {
                    html += `<span class="tool-call-args">(${escapeHtml(call.args.map(a => String(a)).join(', '))})</span>`;
                }
                html += `</div>`;
                if (isNameless) {
                    html += `<div class="tool-call-result tool-call-hers-note">hers &mdash; not shown</div>`;
                } else if (call.result_preview) {
                    html += `<div class="tool-call-result">${escapeHtml(call.result_preview)}</div>`;
                }
                html += `</div>`;
            }
            html += `</div>`;

            // A line she chose to leave for Jonathan (the `aside` tool). It is
            // not part of her answer, and it is visible by design -- her tool
            // description tells her so. Shown only when she left one; nothing is
            // rendered, counted or hinted at when she did not.
            for (const call of calls) {
                if (call.tool !== 'aside') continue;
                const said = toolArgList(call.args).map(a => String(a)).join(' ').trim();
                if (!said) continue;
                html += `<div class="aside-for-you"><span class="aside-label">from her, for you</span>${escapeHtml(said)}</div>`;
            }
        }

        // Her request to check the web (`ask_web`, added 2026-12-16). Visible by
        // design, and her tool description says so. Only the last request in a
        // reply counts on the server, so only the last is shown. "Allow" sends
        // "yes, use web"; any other reply lets the request lapse.
        if (meta.tools_used && meta.tools_used.length > 0) {
            const asks = meta.tools_used.filter(c => c.tool === 'ask_web');
            const ask = asks.length ? asks[asks.length - 1] : null;
            const askArgs = ask ? toolArgList(ask.args, ['what', 'why']) : [];
            const what = String(askArgs[0] || '').trim();
            if (what) {
                const why = String(askArgs[1] || '').trim();
                html += `<div class="aside-for-you ask-web"><span class="aside-label">she asks to check the web</span>`;
                html += `${escapeHtml(what)}`;
                if (why) html += `<div class="ask-web-why">${escapeHtml(why)}</div>`;
                html += `<button class="ask-web-allow" onclick="allowWebCheck()">Allow</button></div>`;
            }
        }

        if (meta.memory_context) {
            const mc = meta.memory_context;
            html += `<div class="tools-badge">🧠 Recall: continuity ${mc.continuity_summary_used ? 'on' : 'off'}, session ${mc.session_markers_used || 0}, decisions ${mc.decision_landmarks_used || 0}, memories ${mc.recalled_cocoons_used || 0}, value analyses ${mc.value_analyses_used || 0}</div>`;
        }

        if (meta.trust_tags && meta.trust_tags.length > 0) {
            html += `<div class="trust-tags">` +
                meta.trust_tags.map(tag => `<span class="trust-tag trust-tag-${escapeHtml(tag)}">${escapeHtml(tag)}</span>`).join('') +
                `</div>`;
        }

        if (meta.confidence_analysis && meta.confidence_analysis.response_confidence !== undefined) {
            const reliability = meta.confidence_analysis;
            const halRisk = Math.round((1 - (reliability.hallucination_confidence || 1.0)) * 100);
            html += `<div class="tools-badge">Reliability ${(reliability.response_confidence * 100).toFixed(0)}% | hallucination risk ${halRisk}%</div>`;
        }

        // Live cognition badge — measured-only signals (omitted when not measured)
        if (meta.cognition_state && meta.cognition_state.metrics) {
            const cm = meta.cognition_state.metrics;
            const parts = [];
            // Perspective Dispersion (Υ). `epistemic_tension` is the deprecated
            // alias — read it only as a fallback for pre-rename payloads.
            const dispersion = cm.perspective_dispersion !== undefined
                ? cm.perspective_dispersion
                : cm.epistemic_tension;
            if (dispersion !== undefined) parts.push(`Υ ${dispersion.toFixed(2)}`);
            if (cm.coherence_index !== undefined) parts.push(`Γ ${cm.coherence_index.toFixed(2)}`);
            if (cm.web_coherence !== undefined) parts.push(`webΓ ${cm.web_coherence.toFixed(2)}`);
            if (cm.aegis_alignment !== undefined) parts.push(`η ${cm.aegis_alignment.toFixed(2)}`);
            if (cm.gen_uncertainty !== undefined) parts.push(`u ${cm.gen_uncertainty.toFixed(2)}`);
            if (cm.converging !== undefined) parts.push(cm.converging ? 'converging ↓' : 'exploring ↑');
            if (cm.veto_shadow !== undefined && cm.veto_shadow > 0) parts.push('⚠ ethics-flag (shadow)');
            if (parts.length > 0) {
                html += `<div class="tools-badge cognition-badge" title="LiveCognitionState — every value measured, never fabricated">🧬 ${parts.join(' · ')}</div>`;
            }
        }

        // Manifold synthesis weights — which voices led this steered synthesis
        if (meta.synth_weights_applied && Object.keys(meta.synth_weights_applied).length > 1) {
            const entries = Object.entries(meta.synth_weights_applied).sort((a, b) => b[1] - a[1]);
            const bars = entries.map(([name, w]) => {
                const pct = Math.round(w * 100);
                return `<div class="weight-row"><span class="weight-name">${escapeHtml(name)}</span>` +
                       `<span class="weight-track"><span class="weight-fill" style="width:${Math.min(100, pct * 2.5)}%"></span></span>` +
                       `<span class="weight-pct">${pct}%</span></div>`;
            }).join('');
            html += `<div class="manifold-weights" title="ForgeManifoldEngine — alignment-steered synthesis weights (dissent floor: no voice below ¼ of the lead)">` +
                    `<div class="weights-title">🧭 voice weighting (manifold-steered)</div>${bars}</div>`;
        }

        if (meta.web_sources && meta.web_sources.length > 0) {
            const sourceItems = meta.web_sources.slice(0, 3).map(source => {
                const title = escapeHtml(source.title || source.url || 'Source');
                const url = escapeHtml(source.url || '#');
                return `<li><a href="${url}" target="_blank" rel="noopener noreferrer">${title}</a></li>`;
            }).join('');
            html += `<div class="web-sources"><div class="web-sources-title">Sources</div><ul>${sourceItems}</ul></div>`;
        }

        // Multi-perspective expandable
        if (meta.perspectives && Object.keys(meta.perspectives).length > 1) {
            const perspId = 'persp-' + Date.now();
            html += `<button class="perspectives-toggle" onclick="togglePerspectives('${perspId}')">`;
            html += `Show ${Object.keys(meta.perspectives).length} perspectives</button>`;
            html += `<div class="perspectives-panel" id="${perspId}">`;
            for (const [name, text] of Object.entries(meta.perspectives)) {
                const pc = COLORS[name] || COLORS._base;
                html += `<div class="perspective-card" style="border-left-color:${pc}">`;
                html += `<div class="perspective-card-header" style="color:${pc}">${name}</div>`;
                html += `<div>${renderMarkdown(text)}</div></div>`;
            }
            html += `</div>`;
        }

        html += `</div>`;
        msg.innerHTML = html;
    } else if (role === 'care') {
        msg.setAttribute('role', 'note');
        const text = escapeHtml(content).replace(/\n\n/g, '<br><br>').replace('findahelpline.com',
            '<a href="https://findahelpline.com" target="_blank" rel="noopener noreferrer">findahelpline.com</a>');
        msg.innerHTML = `<div class="bubble care-note"><div class="message-text">${text}</div></div>`;
    } else if (role === 'error') {
        msg.innerHTML = `<div class="bubble" style="border-left-color:var(--quantum)">
            <div class="message-text" style="color:var(--quantum)">${escapeHtml(content)}</div></div>`;
    }

    area.appendChild(msg);
    area.scrollTop = area.scrollHeight;
}

function showThinking(adapter) {
    const area = document.getElementById('chat-area');
    const el = document.createElement('div');
    el.className = 'thinking';

    const stages = [
        'Classifying query complexity\u2026',
        'Routing to best perspective\u2026',
        'Running ethical validation\u2026',
        'Synthesizing perspectives\u2026',
        'Encoding thought cocoon\u2026',
    ];

    const adapterHint = adapter && adapter !== 'auto' ? ` \u2014 ${adapter}` : '';

    el.innerHTML = `
        <div class="thinking-dots"><span></span><span></span><span></span></div>
        <span>Thinking${adapterHint}</span>
        <span class="thinking-stage">${stages[0]}</span>
    `;
    area.appendChild(el);
    area.scrollTop = area.scrollHeight;

    let stageIdx = 0;
    el._stageTimer = setInterval(() => {
        stageIdx = (stageIdx + 1) % stages.length;
        const stageEl = el.querySelector('.thinking-stage');
        if (stageEl) {
            stageEl.style.opacity = '0';
            setTimeout(() => {
                stageEl.textContent = stages[stageIdx];
                stageEl.style.opacity = '1';
            }, 150);
        }
    }, 2800);

    const originalRemove = el.remove.bind(el);
    el.remove = () => {
        clearInterval(el._stageTimer);
        originalRemove();
    };

    return el;
}

function togglePerspectives(id) {
    document.getElementById(id).classList.toggle('open');
}

// ── Instrument rail tabs ────────────────────────────────────────────────────
// Switching sets one attribute on the panel; CSS does the rest. No section is
// shown or hidden imperatively here, so every section keeps whatever logic
// already governs it.
function initRailTabs() {
    const panel = document.getElementById('side-panel');
    const tabs = [...document.querySelectorAll('.rail-tab')];
    if (!panel || !tabs.length) return;

    const select = (name) => {
        panel.setAttribute('data-tab', name);
        for (const t of tabs) {
            const on = t.dataset.go === name;
            t.classList.toggle('is-active', on);
            t.setAttribute('aria-selected', on ? 'true' : 'false');
        }
        try { localStorage.setItem('codette.railTab', name); } catch (e) { /* private mode */ }
    };

    tabs.forEach(t => t.addEventListener('click', () => select(t.dataset.go)));

    // Left/right arrows move between tabs — the rail is a tablist and should
    // behave like one for anyone not using a mouse.
    tabs.forEach((t, i) => t.addEventListener('keydown', ev => {
        if (ev.key !== 'ArrowRight' && ev.key !== 'ArrowLeft') return;
        ev.preventDefault();
        const next = tabs[(i + (ev.key === 'ArrowRight' ? 1 : tabs.length - 1)) % tabs.length];
        next.focus();
        select(next.dataset.go);
    }));

    let saved = null;
    try { saved = localStorage.getItem('codette.railTab'); } catch (e) { /* ignore */ }
    select(tabs.some(t => t.dataset.go === saved) ? saved : 'watch');
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initRailTabs);
} else {
    initRailTabs();
}

// ── Cocoon UI Updates ──

// An absent measurement is not zero.
//
// 2026-08-13. These read `metrics.current_coherence || 0` and then rendered
// `.toFixed(4)`, so before a single turn had run the front page displayed
// Γ 0.0000 and Υ 0.0000 — nothing measured, shown to four decimal places with
// the precision of a reading. Verified live on a fresh boot: the session
// carried no metrics at all and the panel showed those numbers anyway.
//
// It is the same defect as `success` defaulting to True and `gamma = 1 - 0.35`
// wearing the shape of arithmetic, and it sits where it does the most damage —
// the first thing anyone sees. A zero says "measured, and it came back zero".
// The honest render is that no measurement exists yet.
//
// Bars go to zero width and get a not-measured class rather than reading as an
// empty gauge, which is itself a claim.
function _renderMetric(valueId, barId, value, opts) {
    const el = document.getElementById(valueId);
    const bar = barId ? document.getElementById(barId) : null;
    const measured = typeof value === 'number' && isFinite(value);
    if (el) {
        el.textContent = measured ? value.toFixed(4) : '—';
        el.classList.toggle('metric-unmeasured', !measured);
        el.title = measured ? '' : 'No measurement yet — not zero';
    }
    if (bar) {
        const pct = measured ? Math.min(Math.max(value, 0) * 100, 100) : 0;
        bar.style.width = pct + '%';
        bar.classList.toggle('bar-unmeasured', !measured);
    }
    return measured;
}

function _renderCount(id, value) {
    const el = document.getElementById(id);
    if (!el) return;
    const measured = typeof value === 'number' && isFinite(value);
    el.textContent = measured ? String(value) : '—';
    el.classList.toggle('metric-unmeasured', !measured);
    el.title = measured ? '' : 'Not reported yet — not zero';
}

function updateCocoonUI(state) {
    // Metrics
    const metrics = state.metrics || {};

    _renderMetric('metric-coherence', 'bar-coherence', metrics.current_coherence);
    _renderMetric('metric-tension', 'bar-tension', metrics.current_tension);
    _renderCount('cocoon-attractors', metrics.attractor_count);
    _renderCount('cocoon-glyphs', metrics.glyph_count);

    // Cocoon status
    const cocoon = state.cocoon || {};
    // Report what is measured. This row used to say "Active" whenever the
    // Supabase sync object existed, under a tooltip claiming ML-KEM-768 sealing.
    const encEl = document.getElementById('cocoon-encryption');
    const seals = Number(cocoon.pqc_seals || 0);
    encEl.textContent = seals > 0
        ? 'PQC-sealed (' + seals + ' this session)'
        : (cocoon.has_sync ? 'Synced · not PQC-sealed' : 'Not PQC-sealed');

    // AEGIS eta feeds the main eta metric when available
    if (state.aegis && state.aegis.eta !== undefined) {
        document.getElementById('metric-eta').textContent = state.aegis.eta.toFixed(4);
    }

    // Coverage
    updateCoverage(state.perspective_usage || {});

    // Spiderweb
    if (spiderwebViz && state.spiderweb) {
        spiderwebViz.update(state.spiderweb);
    }

    // New subsystem panels (AEGIS, Nexus, Memory, Resonance, Guardian)
    updateSubsystemUI(state);
    updateMemoryMarkersUI(state.recent_memory_markers || []);
    updateContinuitySummaryUI(state.active_continuity_summary || "");
    updateDecisionLandmarksUI(state.decision_landmarks || []);

    // Update status bar chips
    if (state.memory && state.memory.total_memories) {
        _startupCocoonCount = state.memory.total_memories;
    }
    if (state.aegis && state.aegis.total_evaluations) {
        _totalEthicalChecks = state.aegis.total_evaluations;
    }
    _updateStatusChips();
}

function updateEpistemicUI(epistemic) {
    if (epistemic.ensemble_coherence !== undefined) {
        const val = epistemic.ensemble_coherence;
        document.getElementById('metric-coherence').textContent = val.toFixed(4);
        document.getElementById('bar-coherence').style.width = (val * 100) + '%';
    }
    if (epistemic.tension_magnitude !== undefined) {
        const val = epistemic.tension_magnitude;
        document.getElementById('metric-tension').textContent = val.toFixed(4);
        document.getElementById('bar-tension').style.width = Math.min(val * 100, 100) + '%';
    }
    // Update ethical alignment if available
    if (epistemic.ethical_alignment !== undefined) {
        document.getElementById('metric-eta').textContent =
            epistemic.ethical_alignment.toFixed(3);
    } else if (epistemic.mean_coherence !== undefined) {
        // Fall back: derive eta from mean coherence as a proxy
        document.getElementById('metric-eta').textContent =
            epistemic.mean_coherence.toFixed(3);
    }
}

// ── Session Management ──
function newChat() {
    fetch('/api/session/new', { method: 'POST' })
        .then(r => r.json())
        .then(() => {
            // Clear chat
            const area = document.getElementById('chat-area');
            area.innerHTML = '';
            // Show welcome with starter cards
            const welcome = document.createElement('div');
            welcome.className = 'welcome';
            welcome.id = 'welcome';
            welcome.innerHTML = `
                <div class="welcome-avatar">
                    <div class="welcome-avatar-glyph">&#9775;</div>
                </div>
                <h2>Hello. I'm Codette.</h2>
                <p class="welcome-subtext">I'm curious, warm, and built to think from multiple angles at once. Ask me anything — I'll bring the right perspectives to it.</p>
                <div class="welcome-cocoon-hint" id="welcome-cocoon-hint">${_startupCocoonCount > 0 ? '<span>&#128190; ' + _startupCocoonCount + ' memories loaded</span>' : ''}</div>
                <div class="welcome-grid">
                    <div class="welcome-card" onclick="askQuestion('Explain why objects fall to the ground')">
                        <div class="welcome-card-title" style="color:var(--newton)">&#9883; Physics</div>
                        <div class="welcome-card-desc">Explain why objects fall to the ground</div>
                    </div>
                    <div class="welcome-card" onclick="askQuestion('Design a creative solution for sustainable cities')">
                        <div class="welcome-card-title" style="color:var(--davinci)">&#9784; Creativity</div>
                        <div class="welcome-card-desc">Design a creative solution for sustainable cities</div>
                    </div>
                    <div class="welcome-card" onclick="askQuestion('I\\'m feeling overwhelmed — can you help me think through it?')">
                        <div class="welcome-card-title" style="color:var(--empathy)">&#9825; Support</div>
                        <div class="welcome-card-desc">I'm feeling overwhelmed — can you help me think through it?</div>
                    </div>
                    <div class="welcome-card" onclick="askQuestion('What is consciousness and can AI have it?')">
                        <div class="welcome-card-title" style="color:var(--consciousness)">&#9670; Consciousness</div>
                        <div class="welcome-card-desc">What is consciousness and can AI have it?</div>
                    </div>
                </div>
            `;
            area.appendChild(welcome);
            // Reset metrics
            document.getElementById('metric-coherence').textContent = '0.00';
            document.getElementById('metric-tension').textContent = '0.00';
            document.getElementById('metric-eta').textContent = '--';
            document.getElementById('bar-coherence').style.width = '0%';
            document.getElementById('bar-tension').style.width = '0%';
            document.getElementById('cocoon-attractors').textContent = '0';
            document.getElementById('cocoon-glyphs').textContent = '0';
            // Reset subsystem panels
            ['section-aegis','section-nexus','section-resonance','section-memory','section-guardian'].forEach(id => {
                const el = document.getElementById(id);
                if (el) el.style.display = 'none';
            });
            updateMemoryMarkersUI([]);
            updateContinuitySummaryUI('');
            updateDecisionLandmarksUI([]);
            // Reset spiderweb
            if (spiderwebViz) {
                spiderwebViz._initDefaultState();
                // null, not 0 — a new conversation has measured nothing, and 0
                // would draw a coherence ring claiming it had.
                spiderwebViz.coherence = null;
                spiderwebViz.dispersion = null;
                spiderwebViz.distinct = null;
                spiderwebViz.turn = { order: [], firedAt: {}, startedAt: 0 };
                spiderwebViz.attractors = [];
            }
            // Reset status chips
            _totalEthicalChecks = 0;
            _updateStatusChips();
            loadSessions();
        });
}

function loadSessions() {
    fetch('/api/sessions')
        .then(r => r.json())
        .then(data => {
            const list = document.getElementById('session-list');
            const sessions = data.sessions || [];
            document.getElementById('cocoon-sessions').textContent = sessions.length;

            list.innerHTML = sessions.map(s => `
                <div class="session-item" onclick="loadSession('${s.session_id}')"
                     title="${s.title}">
                    ${s.title || 'Untitled'}
                </div>
            `).join('');
        })
        .catch(() => {});
}

function loadSession(sessionId) {
    fetch('/api/session/load', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId }),
    })
    .then(r => r.json())
    .then(data => {
        if (data.error) return;

        // Clear and rebuild chat
        const area = document.getElementById('chat-area');
        area.innerHTML = '';

        (data.messages || []).forEach(msg => {
            addMessage(msg.role, msg.content, msg.metadata || {});
        });

        if (data.state) {
            updateCocoonUI(data.state);
        }
    })
    .catch(err => {
        console.log('Failed to load session:', err);
    });
}

// ── Session Export/Import ──
function exportSession() {
    fetch('/api/session/export', { method: 'POST' })
        .then(r => {
            if (!r.ok) throw new Error('Export failed');
            const disposition = r.headers.get('Content-Disposition') || '';
            const match = disposition.match(/filename="(.+)"/);
            const filename = match ? match[1] : 'codette_session.json';
            return r.blob().then(blob => ({ blob, filename }));
        })
        .then(({ blob, filename }) => {
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.click();
            URL.revokeObjectURL(url);
        })
        .catch(err => {
            console.log('Export failed:', err);
        });
}

function importSession(event) {
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (e) => {
        try {
            const data = JSON.parse(e.target.result);
            fetch('/api/session/import', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data),
            })
            .then(r => r.json())
            .then(result => {
                if (result.error) {
                    addMessage('error', `Import failed: ${result.error}`);
                    return;
                }
                // Rebuild chat from imported session
                const area = document.getElementById('chat-area');
                area.innerHTML = '';
                (result.messages || []).forEach(msg => {
                    addMessage(msg.role, msg.content, msg.metadata || {});
                });
                if (result.state) {
                    updateCocoonUI(result.state);
                }
                loadSessions();
            })
            .catch(err => {
                addMessage('error', `Import failed: ${err.message}`);
            });
        } catch (parseErr) {
            addMessage('error', 'Invalid JSON file');
        }
    };
    reader.readAsText(file);
    // Reset file input so same file can be imported again
    event.target.value = '';
}

// ── Reconnection ──
function startReconnectPolling() {
    if (reconnectTimer) return; // Already polling
    reconnectTimer = setInterval(() => {
        fetch('/api/status')
            .then(r => r.json())
            .then(status => {
                setConnected();
                updateStatus(status);
                addMessage('error', 'Server reconnected!');
            })
            .catch(() => {
                // Still disconnected, keep polling
            });
    }, 5000);
}

// ── Subsystem UI Updates ──
function updateSubsystemUI(state) {
    updateAegisUI(state.aegis);
    updateNexusUI(state.nexus);
    updateResonanceUI(state.resonance);
    updateMemoryUI(state.memory);
    updateGuardianUI(state.guardian);
}

function updateAegisUI(aegis) {
    const section = document.getElementById('section-aegis');
    if (!aegis) { section.style.display = 'none'; return; }
    section.style.display = '';

    const eta = aegis.eta || 0;
    document.getElementById('aegis-eta').textContent = eta.toFixed(4);
    document.getElementById('bar-aegis-eta').style.width = (eta * 100) + '%';
    document.getElementById('aegis-evals').textContent = aegis.total_evaluations || 0;
    document.getElementById('aegis-vetoes').textContent = aegis.veto_count || 0;

    const trendEl = document.getElementById('aegis-trend');
    const trend = aegis.alignment_trend || '--';
    trendEl.textContent = trend;
    trendEl.className = 'metric-value';
    if (trend === 'improving') trendEl.classList.add('trend-improving');
    else if (trend === 'declining') trendEl.classList.add('trend-declining');
    else if (trend === 'stable') trendEl.classList.add('trend-stable');
}

function updateNexusUI(nexus) {
    const section = document.getElementById('section-nexus');
    if (!nexus) { section.style.display = 'none'; return; }
    section.style.display = '';

    document.getElementById('nexus-processed').textContent = nexus.total_processed || 0;
    document.getElementById('nexus-interventions').textContent = nexus.interventions || 0;
    const rate = (nexus.intervention_rate || 0) * 100;
    document.getElementById('nexus-rate').textContent = rate.toFixed(1) + '%';

    // Risk dots for recent signals
    const risksEl = document.getElementById('nexus-risks');
    const risks = nexus.recent_risks || [];
    risksEl.innerHTML = risks.map(r =>
        `<span class="risk-dot ${r}" title="${r} risk"></span>`
    ).join('');
}

function updateResonanceUI(resonance) {
    const section = document.getElementById('section-resonance');
    if (!resonance) { section.style.display = 'none'; return; }
    section.style.display = '';

    const psi = resonance.psi_r || 0;
    document.getElementById('resonance-psi').textContent = psi.toFixed(4);
    // Normalize psi_r to 0-100% bar (clamp between -2 and 2)
    const psiNorm = Math.min(100, Math.max(0, (psi + 2) / 4 * 100));
    document.getElementById('bar-resonance-psi').style.width = psiNorm + '%';

    document.getElementById('resonance-quality').textContent =
        (resonance.resonance_quality || 0).toFixed(4);
    document.getElementById('resonance-convergence').textContent =
        (resonance.convergence_rate || 0).toFixed(4);
    document.getElementById('resonance-stability').textContent =
        resonance.stability || '--';

    const peakEl = document.getElementById('resonance-peak');
    const atPeak = resonance.at_peak || false;
    peakEl.textContent = atPeak ? 'ACTIVE' : 'dormant';
    peakEl.className = 'metric-value' + (atPeak ? ' peak-active' : '');
}

function updateMemoryUI(memory) {
    const section = document.getElementById('section-memory');
    if (!memory) { section.style.display = 'none'; return; }
    section.style.display = '';

    document.getElementById('memory-count').textContent = memory.total_memories || 0;

    // Emotional profile tags
    const emotionsEl = document.getElementById('memory-emotions');
    const profile = memory.emotional_profile || {};
    const sorted = Object.entries(profile).sort((a, b) => b[1] - a[1]);
    emotionsEl.innerHTML = sorted.slice(0, 8).map(([emotion, count]) =>
        `<span class="emotion-tag${count > 0 ? ' active' : ''}" title="${count} memories">${emotion} ${count}</span>`
    ).join('');
}

function updateGuardianUI(guardian) {
    const section = document.getElementById('section-guardian');
    if (!guardian) { section.style.display = 'none'; return; }
    section.style.display = '';

    const ethics = guardian.ethics || {};
    document.getElementById('guardian-ethics').textContent =
        (ethics.ethical_score !== undefined) ? ethics.ethical_score.toFixed(4) : '--';
    const trust = guardian.trust || {};
    document.getElementById('guardian-trust').textContent =
        trust.total_interactions || 0;
}

function updateMemoryMarkersUI(markers) {
    const container = document.getElementById('memory-markers');
    if (!container) return;

    if (!markers || markers.length === 0) {
        container.innerHTML = '<div class="memory-marker-empty">No recent markers yet.</div>';
        return;
    }

    container.innerHTML = markers.map(marker => `
        <div class="memory-marker">
            <div class="memory-marker-role">${escapeHtml(marker.role || 'memory')}</div>
            <div class="memory-marker-text">${escapeHtml(marker.text || '')}</div>
        </div>
    `).join('');
}

function updateContinuitySummaryUI(summary) {
    const el = document.getElementById('continuity-summary');
    if (!el) return;
    el.textContent = summary || 'No active continuity summary yet.';
}

function updateDecisionLandmarksUI(landmarks) {
    const container = document.getElementById('decision-landmarks');
    if (!container) return;

    if (!landmarks || landmarks.length === 0) {
        container.innerHTML = '<div class="memory-marker-empty">No decision landmarks yet.</div>';
        return;
    }

    container.innerHTML = landmarks.map(item => `
        <div class="decision-landmark">
            <div class="decision-landmark-label">${escapeHtml(item.label || 'Decision')}</div>
            <div class="decision-landmark-text">${escapeHtml(item.summary || '')}</div>
        </div>
    `).join('');
}

// ── Utilities ──
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function renderMarkdown(text) {
    // Lightweight markdown renderer — no dependencies
    let html = escapeHtml(text);

    // Code blocks: ```lang\n...\n```
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g,
        '<pre class="code-block"><code>$2</code></pre>');

    // Inline code: `code`
    html = html.replace(/`([^`\n]+)`/g, '<code class="inline-code">$1</code>');

    // Bold: **text** or __text__
    html = html.replace(/\*\*([^*\n]+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/__([^_\n]+?)__/g, '<strong>$1</strong>');

    // Headers: ### text (on its own line) — before bullets to avoid conflict
    html = html.replace(/^### (.+)$/gm, '<div class="md-h3">$1</div>');
    html = html.replace(/^## (.+)$/gm, '<div class="md-h2">$1</div>');
    html = html.replace(/^# (.+)$/gm, '<div class="md-h1">$1</div>');

    // Bullet lists: - item or * item — before italic to prevent * conflicts
    html = html.replace(/^[\-\*] (.+)$/gm, '<div class="md-li">$1</div>');

    // Numbered lists: 1. item
    html = html.replace(/^\d+\. (.+)$/gm, '<div class="md-li md-oli">$1</div>');

    // Italic: *text* or _text_ — AFTER bullets, restricted to single line
    html = html.replace(/(?<!\w)\*([^*\n]+?)\*(?!\w)/g, '<em>$1</em>');
    html = html.replace(/(?<!\w)_([^_\n]+?)_(?!\w)/g, '<em>$1</em>');

    // Line breaks (preserve double newlines as paragraph breaks)
    html = html.replace(/\n\n/g, '<br><br>');
    html = html.replace(/\n/g, '<br>');

    return html;
}

// ── Governor & Memory Dashboard ──────────────────────────────
// Polls /api/governor every 10s and updates the side panel
function pollGovernorDashboard() {
    fetch('/api/governor')
        .then(r => r.json())
        .then(data => {
            // Governor state
            if (data.governor) {
                const g = data.governor;
                const el = (id) => document.getElementById(id);
                if (el('gov-answer-rate')) {
                    el('gov-answer-rate').textContent = (g.answer_detection_rate * 100).toFixed(0) + '%';
                }
                if (el('gov-evals')) {
                    el('gov-evals').textContent = g.total_evaluations;
                }
                if (el('gov-load')) {
                    const recent = g.recent_complexities || [];
                    const last = recent.length > 0 ? recent[recent.length - 1] : '--';
                    el('gov-load').textContent = last;
                    if (g.consecutive_complex >= 3) {
                        el('gov-load').style.color = 'var(--quantum)';
                    } else {
                        el('gov-load').style.color = '';
                    }
                }
            }

            // Memory stats
            if (data.memory) {
                const m = data.memory;
                const el = (id) => document.getElementById(id);
                if (el('gov-memory-count')) {
                    el('gov-memory-count').textContent = m.total_cocoons;
                }
                if (el('gov-cache-rate')) {
                    el('gov-cache-rate').textContent = (m.cache_hit_rate * 100).toFixed(0) + '%';
                }
            }

            // Identity confidence (no PII — just the number)
            if (data.identity_summary) {
                const i = data.identity_summary;
                const el = (id) => document.getElementById(id);
                if (el('gov-identity-conf')) {
                    const conf = i.current_confidence;
                    el('gov-identity-conf').textContent = conf > 0 ? (conf * 100).toFixed(0) + '%' : '--';
                    // Update bar
                    const bar = el('bar-identity-conf');
                    if (bar) {
                        bar.style.width = (conf * 100) + '%';
                        bar.style.background = conf >= 0.8 ? 'var(--philosophy)' :
                                              conf >= 0.4 ? 'var(--davinci)' : 'var(--quantum)';
                    }
                }
            }
        })
        .catch(() => {}); // Silent fail — dashboard is non-critical

    setTimeout(pollGovernorDashboard, 10000); // Every 10s
}

// Start dashboard polling after 5s (let model load first)
setTimeout(pollGovernorDashboard, 5000);

// Polls /api/drift every 60s and updates the Longitudinal Drift panel
async function pollDrift() {
    try {
        const res = await fetch('/api/drift');
        if (!res.ok) return;
        const data = await res.json();

        // Unhide panel on first successful response
        const panel = document.getElementById('drift-panel');
        if (panel) panel.style.display = '';

        // psi_r readout
        const psiEl = document.getElementById('psi-value');
        if (psiEl) psiEl.textContent = (data.psi_r || 0).toFixed(3);

        // State label with colour
        const stateEl = document.getElementById('drift-state');
        if (stateEl) {
            stateEl.textContent = data.state || '--';
            stateEl.style.color =
                data.state === 'coherent'     ? 'var(--empathy, #00e5cc)' :
                data.state === 'high-tension' ? 'var(--quantum, #7c6bff)' :
                data.state === 'resonant'     ? 'var(--accent, #00e5ff)'  : '';
        }

        // epsilon / gamma readouts
        const epsEl = document.getElementById('drift-epsilon');
        if (epsEl) epsEl.textContent = (data.epsilon || 0).toFixed(3);
        const gamEl = document.getElementById('drift-gamma');
        if (gamEl) gamEl.textContent = (data.gamma || 0).toFixed(3);

        // psi_r waveform sparkline
        drawPsiSparkline(data.psi_history || []);

        // Hook list
        const hookList = document.getElementById('hook-list');
        if (hookList) {
            hookList.innerHTML = '';
            (data.hooks || []).forEach(h => {
                const li = document.createElement('li');
                const label = String(h.label || '');
                const pct = ((h.strength || 0) * 100).toFixed(0);
                li.style.cssText = `opacity:${Math.max(0.4, h.strength || 0.5)};
                    display:flex;align-items:flex-start;gap:4px;margin-bottom:3px`;
                li.innerHTML = `<button onclick="resolveHook(this,'${
                    label.replace(/'/g, "\\'")
                    }')" style="background:none;border:1px solid #555;border-radius:3px;
                    color:#aaa;cursor:pointer;font-size:10px;line-height:1;padding:1px 4px;
                    flex-shrink:0" title="Mark resolved">&times;</button>
                    <span style="color:#aaa;word-break:break-word">${
                        label.replace(/&/g,'&amp;').replace(/</g,'&lt;')
                    } <span style="color:#555">(${pct}%)</span></span>`;
                hookList.appendChild(li);
            });
        }
    } catch (e) {
        // Backend not running — panel stays hidden, no error surfaced to user
    }
}

function drawPsiSparkline(history) {
    const canvas = document.getElementById('drift-psi-sparkline');
    if (!canvas || !canvas.getContext || history.length < 2) return;
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    const min = Math.min(...history);
    const max = Math.max(...history);
    const range = max - min || 1;
    const pts = history.map((v, i) => ({
        x: (i / (history.length - 1)) * (W - 4) + 2,
        y: H - 4 - ((v - min) / range) * (H - 8),
    }));

    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i].x, pts[i].y);
    ctx.strokeStyle = 'var(--quantum, #7c6bff)';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    const last = pts[pts.length - 1];
    ctx.beginPath();
    ctx.arc(last.x, last.y, 2.5, 0, Math.PI * 2);
    ctx.fillStyle = 'var(--quantum, #7c6bff)';
    ctx.fill();
}

function resolveHook(btn, hookText) {
    fetch('/api/resolve_hook', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({hook: hookText}),
    })
    .then(r => r.json())
    .then(data => {
        if (data.resolved) {
            const li = btn.closest('li');
            if (li) li.style.opacity = '0.2';
        }
    })
    .catch(() => {});
}

setInterval(pollDrift, 3000);
pollDrift();
