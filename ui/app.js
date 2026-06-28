// app.js
const API_URL = "http://127.0.0.1:8000/chat/stream";
const THREAD_ID = crypto.randomUUID();

// Logistics quotes to cycle through while trace is pending
const LOGISTICS_QUOTES = [
    "Analyzing fleet telemetry...",
    "Validating cross-border manifests...",
    "Querying logistics control tower...",
    "Synchronizing global supply chain nodes...",
    "Checking operational liability policies...",
    "Resolving shipment milestones..."
];

// Initialize UI States
document.getElementById('manifestNo').textContent =
  'AGT-' + new Date().getFullYear() + '-' + Math.floor(1000 + Math.random()*9000);

const themeToggle = document.getElementById('themeToggle');
themeToggle.addEventListener('click', () => {
  const currentTheme = document.documentElement.getAttribute('data-theme');
  const targetTheme = currentTheme === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', targetTheme);
  themeToggle.innerHTML = `<span class="material-symbols-outlined">${targetTheme === 'dark' ? 'dark_mode' : 'light_mode'}</span>`;
});

function sendSuggestion(el){
  const textContent = el.lastChild.textContent.trim();
  document.getElementById('userInput').value = textContent;
  handleSend();
}

function clearEmptyState(){
  const empty = document.getElementById('emptyState');
  if (empty) empty.remove();
}

function appendUserMessage(text){
  clearEmptyState();
  const messages = document.getElementById('messages');
  const row = document.createElement('div');
  row.className = 'msg-row user';
  row.innerHTML = `<div class="bubble">${escapeHtml(text)}</div>`;
  messages.appendChild(row);
  messages.scrollTop = messages.scrollHeight;
}

function createAgentRow(){
  clearEmptyState();
  const messages = document.getElementById('messages');
  const row = document.createElement('div');
  row.className = 'msg-row agent';
  
  // NOTE: 'open' attribute removed to start collapsed by default
  row.innerHTML = `
    <details class="trace-block">
      <summary class="trace-summary">
        <div class="trace-meta-left">
          <span class="material-symbols-outlined trace-chevron">chevron_right</span>
          <span class="trace-label">INITIALIZING PIPELINE...</span>
        </div>
        <span class="material-symbols-outlined text-muted TargetSpin" style="font-size:18px; animation: spin 1s linear infinite;">sync</span>
      </summary>
      <div class="trace-steps"></div>
    </details>
    <div class="bubble" style="display:none;"></div>
  `;

  messages.appendChild(row);
  messages.scrollTop = messages.scrollHeight;
  return row;
}

function addStep(stepsContainer, label){
  const step = document.createElement('div');
  step.className = 'step';
  step.innerHTML = `
    <span class="material-symbols-outlined step-ico">check_circle</span>
    <div class="step-label">${escapeHtml(label)}</div>
    <div class="step-time">${new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit', second:'2-digit'})}</div>
  `;
  stepsContainer.appendChild(step);
}

async function streamBackend(message, onEvent){
  const res = await fetch(API_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: message, thread_id: THREAD_ID }),
  });
  if (!res.ok) throw new Error("Terminal Network Error: " + res.status);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true){
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop();

    for (const part of parts){
      if (part.startsWith("data: ")){
        const data = JSON.parse(part.slice(6));
        onEvent(data);
      }
    }
  }
}

async function runTurn(query){
  const row = createAgentRow();
  const messages = document.getElementById('messages');
  const stepsContainer = row.querySelector('.trace-steps');
  const traceBlock = row.querySelector('.trace-block');
  const summaryLabel = row.querySelector('.trace-label');
  const spinner = row.querySelector('.TargetSpin');
  const bubble = row.querySelector('.bubble');

  const startTime = performance.now();
  let stepCount = 0;
  
  // Timer for cycling quotes every 3 seconds
  let quoteIndex = 0;
  let currentQuote = "INITIALIZING PIPELINE...";
  const quoteTimer = setInterval(() => {
      currentQuote = LOGISTICS_QUOTES[quoteIndex % LOGISTICS_QUOTES.length];
      summaryLabel.textContent = `${currentQuote} · ${stepCount} STEPS`;
      quoteIndex++;
  }, 3000);

  try {
    await streamBackend(query, (data) => {
      if (data.type === 'trace'){
        addStep(stepsContainer, data.text);
        stepCount++;
        // Immediately update step count while keeping current quote
        summaryLabel.textContent = `${currentQuote} · ${stepCount} STEPS`;
        messages.scrollTop = messages.scrollHeight;
      } else if (data.type === 'done'){
        clearInterval(quoteTimer); // Stop spinning quotes
        
        // Parse Markdown using marked.js
        bubble.innerHTML = marked.parse(data.response);
        bubble.style.display = 'block';
        
        spinner.textContent = "check_circle";
        spinner.style.animation = "none";
        spinner.style.color = "#005d90";
        
        const elapsedSec = ((performance.now() - startTime) / 1000).toFixed(1);
        summaryLabel.textContent = `COMPLETED · ${stepCount} SUBROUTINES · ${elapsedSec}s`;
        traceBlock.removeAttribute('open'); // Ensure it closes/stays closed on finish
        
        messages.scrollTop = messages.scrollHeight;
      }
    });
  } catch (err) {
    clearInterval(quoteTimer);
    summaryLabel.textContent = 'ROUTING BREAKOUT EXCEPTION';
    spinner.textContent = "error";
    spinner.style.animation = "none";
    spinner.style.color = "red";
    bubble.innerHTML = marked.parse(`**System failure isolating backend nodes:** ${err.message}`);
    bubble.style.display = 'block';
  }
}

async function handleSend(){
  const input = document.getElementById('userInput');
  const btn = document.getElementById('sendBtn');
  const query = input.value.trim();
  if (!query) return;

  appendUserMessage(query);
  input.value = '';
  btn.disabled = true;

  await runTurn(query);

  btn.disabled = false;
  input.focus();
}

document.getElementById('userInput').addEventListener('keypress', function (e) {
    if (e.key === 'Enter') handleSend();
});

function escapeHtml(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#039;");
}