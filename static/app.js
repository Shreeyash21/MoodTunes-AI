const emotions = ["happy", "sad", "angry", "calm", "stressed", "surprised", "neutral"];

const emotionColors = {
  happy: "#ffdf5d",
  sad: "#66a6ff",
  angry: "#ff5f6d",
  calm: "#34f5c5",
  stressed: "#ff9f43",
  surprised: "#ff4fa3",
  neutral: "#d8e2e2",
};

const state = {
  sessionId: getSessionId(),
  stream: null,
  timer: null,
  cadence: 1500,
  lastEmotion: "neutral",
  lastRecommendationKey: "",
  frameCount: 0,
  latest: null,
  waveformPhase: 0,
};

const nodes = {
  webcam: document.querySelector("#webcam"),
  overlay: document.querySelector("#overlayCanvas"),
  capture: document.querySelector("#captureCanvas"),
  placeholder: document.querySelector("#cameraPlaceholder"),
  start: document.querySelector("#startButton"),
  stop: document.querySelector("#stopButton"),
  autoMusic: document.querySelector("#autoMusic"),
  cadence: document.querySelector("#cadenceRange"),
  modelStatus: document.querySelector("#modelStatus"),
  spotifyStatus: document.querySelector("#spotifyStatus"),
  frameStatus: document.querySelector("#frameStatus"),
  liveBadge: document.querySelector("#liveBadge"),
  confidenceChip: document.querySelector("#confidenceChip"),
  primaryEmotion: document.querySelector("#primaryEmotion"),
  emotionLabel: document.querySelector("#emotionLabel"),
  emotionCore: document.querySelector("#emotionCore"),
  scoreList: document.querySelector("#scoreList"),
  faceList: document.querySelector("#faceList"),
  recommendationLabel: document.querySelector("#recommendationLabel"),
  trackName: document.querySelector("#trackName"),
  trackReason: document.querySelector("#trackReason"),
  energyMetric: document.querySelector("#energyMetric"),
  valenceMetric: document.querySelector("#valenceMetric"),
  spotifyFrame: document.querySelector("#spotifyFrame"),
  openSpotify: document.querySelector("#openSpotify"),
  historyCanvas: document.querySelector("#historyCanvas"),
  waveformCanvas: document.querySelector("#waveformCanvas"),
  historyList: document.querySelector("#historyList"),
  dominantEmotion: document.querySelector("#dominantEmotion"),
  stressIndex: document.querySelector("#stressIndex"),
  calmIndex: document.querySelector("#calmIndex"),
  volatilityIndex: document.querySelector("#volatilityIndex"),
  avgConfidence: document.querySelector("#avgConfidence"),
  alertStack: document.querySelector("#alertStack"),
  emotionDistribution: document.querySelector("#emotionDistribution"),
  liked: document.querySelector("#likedButton"),
  saved: document.querySelector("#savedButton"),
  skipped: document.querySelector("#skippedButton"),
};

nodes.start.addEventListener("click", startCamera);
nodes.stop.addEventListener("click", stopCamera);
nodes.cadence.addEventListener("input", (event) => {
  state.cadence = Number(event.target.value);
  if (state.stream) {
    scheduleAnalysis();
  }
});

nodes.liked.addEventListener("click", () => sendFeedback("liked"));
nodes.saved.addEventListener("click", () => sendFeedback("saved"));
nodes.skipped.addEventListener("click", () => sendFeedback("skipped"));

bootstrap();
requestAnimationFrame(drawWaveform);

async function bootstrap() {
  try {
    const health = await fetchJson("/api/health");
    nodes.modelStatus.textContent = `Model: ${health.emotionEngine.mode}`;
    nodes.spotifyStatus.textContent = `Spotify: ${health.spotify.mode}`;
  } catch (error) {
    nodes.modelStatus.textContent = "Model: offline";
    nodes.spotifyStatus.textContent = "Spotify: offline";
  }
  renderScores(Object.fromEntries(emotions.map((emotion) => [emotion, emotion === "neutral" ? 1 : 0])));
  renderFaces([]);
  renderAnalytics({
    totalFrames: 0,
    counts: Object.fromEntries(emotions.map((emotion) => [emotion, 0])),
    dominantEmotion: "neutral",
    averageConfidence: 0,
    stressIndex: 0,
    calmIndex: 0,
    volatility: 0,
    alerts: [],
  });
  renderHistory([]);
  drawHistory([]);
}
}

async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: "user",
      },
      audio: false,
    });
    state.stream = stream;
    nodes.webcam.srcObject = stream;
    nodes.placeholder.style.display = "none";
    nodes.start.disabled = true;
    nodes.stop.disabled = false;
    nodes.liveBadge.textContent = "Live";
    nodes.liveBadge.style.borderColor = "rgba(52, 245, 197, 0.5)";
    scheduleAnalysis();
  } catch (error) {
    nodes.liveBadge.textContent = "Camera blocked";
    nodes.placeholder.innerHTML = "<strong>Camera unavailable</strong><span>Check browser permissions and try again</span>";
  }
}

function stopCamera() {
  if (state.timer) {
    clearTimeout(state.timer);
  }
  if (state.stream) {
    state.stream.getTracks().forEach((track) => track.stop());
  }
  state.stream = null;
  state.timer = null;
  nodes.webcam.srcObject = null;
  nodes.placeholder.style.display = "grid";
  nodes.start.disabled = false;
  nodes.stop.disabled = true;
  nodes.liveBadge.textContent = "Standby";
  clearOverlay();
}

function scheduleAnalysis() {
  if (state.timer) {
    clearTimeout(state.timer);
  }
  state.timer = setTimeout(async () => {
    await analyzeCurrentFrame();
    if (state.stream) {
      scheduleAnalysis();
    }
  }, state.cadence);
}

async function analyzeCurrentFrame() {
  if (!nodes.webcam.videoWidth || !nodes.webcam.videoHeight) {
    return;
  }

  const maxWidth = 640;
  const ratio = nodes.webcam.videoHeight / nodes.webcam.videoWidth;
  const width = maxWidth;
  const height = Math.round(maxWidth * ratio);
  nodes.capture.width = width;
  nodes.capture.height = height;
  const context = nodes.capture.getContext("2d");
  context.save();
  context.scale(-1, 1);
  context.drawImage(nodes.webcam, -width, 0, width, height);
  context.restore();

  const image = nodes.capture.toDataURL("image/jpeg", 0.72);
  try {
    const payload = await fetchJson("/api/analyze-frame", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image,
        width,
        height,
        sessionId: state.sessionId,
      }),
    });
    state.latest = payload;
    state.frameCount += 1;
    updateInterface(payload);
  } catch (error) {
    nodes.liveBadge.textContent = "Analysis error";
  }
}

function updateInterface(payload) {
  const { analysis, recommendation, history, analytics } = payload;
  const emotion = analysis.primaryEmotion;
  const confidence = Math.round(analysis.confidence * 100);
  const color = emotionColors[emotion] || emotionColors.neutral;

  state.lastEmotion = emotion;
  nodes.frameStatus.textContent = `Frames: ${state.frameCount}`;
  nodes.primaryEmotion.textContent = emotion;
  nodes.emotionLabel.textContent = `${analysis.faceCount} face signal via ${analysis.model.mode}`;
  nodes.confidenceChip.textContent = `${confidence}%`;
  nodes.emotionCore.style.background = `radial-gradient(circle, ${hexToRgba(color, 0.26)}, transparent 58%), rgba(255, 255, 255, 0.04)`;
  nodes.emotionCore.style.borderColor = hexToRgba(color, 0.34);

  renderScores(analysis.scores);
  renderFaces(analysis.faces);
  drawOverlay(analysis.faces, analysis.frame);
  renderRecommendation(recommendation);
  renderAnalytics(analytics);
  renderHistory(history);
  drawHistory(history);
}

function renderScores(scores) {
  nodes.scoreList.innerHTML = emotions
    .map((emotion) => {
      const value = Math.round((scores[emotion] || 0) * 100);
      const color = emotionColors[emotion] || emotionColors.neutral;
      return `
        <div class="score-row">
          <span>${emotion}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${value}%; background:${color}"></div></div>
          <span>${value}%</span>
        </div>
      `;
    })
    .join("");
}

function renderFaces(faces) {
  if (!faces.length) {
    nodes.faceList.innerHTML = `<div class="face-card"><span><strong>standby</strong> no face signal</span><span>0%</span></div>`;
    return;
  }

  nodes.faceList.innerHTML = faces
    .map((face) => {
      const confidence = Math.round(face.confidence * 100);
      return `
        <div class="face-card">
          <span><strong>${face.emotion}</strong> ${face.id}</span>
          <span>${confidence}%</span>
        </div>
      `;
    })
    .join("");
}

function renderRecommendation(recommendation) {
  nodes.recommendationLabel.textContent = recommendation.label;
  nodes.trackName.textContent = recommendation.name;
  nodes.trackReason.textContent = recommendation.reason;
  nodes.energyMetric.textContent = `Energy ${Math.round(recommendation.energy * 100)}%`;
  nodes.valenceMetric.textContent = `Valence ${Math.round(recommendation.valence * 100)}%`;
  nodes.openSpotify.href = recommendation.spotifyUrl;

  const key = `${recommendation.emotion}:${recommendation.embedUrl}`;
  if (nodes.autoMusic.checked && key !== state.lastRecommendationKey) {
    state.lastRecommendationKey = key;
    nodes.spotifyFrame.src = recommendation.embedUrl;
  }
}

function renderAnalytics(analytics) {
  nodes.dominantEmotion.textContent = `Dominant: ${analytics.dominantEmotion}`;
  nodes.stressIndex.textContent = asPercent(analytics.stressIndex);
  nodes.calmIndex.textContent = asPercent(analytics.calmIndex);
  nodes.volatilityIndex.textContent = asPercent(analytics.volatility);
  nodes.avgConfidence.textContent = asPercent(analytics.averageConfidence);

  nodes.alertStack.innerHTML = analytics.alerts.length
    ? analytics.alerts
        .map((alert) => `<div class="alert"><strong>${alert.type}</strong><span>${alert.message}</span></div>`)
        .join("")
    : `<div class="alert"><strong>steady</strong><span>No stress alert active.</span></div>`;

  const total = Math.max(analytics.totalFrames, 1);
  nodes.emotionDistribution.innerHTML = emotions
    .map((emotion) => {
      const value = Math.round(((analytics.counts[emotion] || 0) / total) * 100);
      const color = emotionColors[emotion] || emotionColors.neutral;
      return `
        <div class="distribution-row">
          <span>${emotion}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${value}%; background:${color}"></div></div>
          <span>${value}%</span>
        </div>
      `;
    })
    .join("");
}

function renderHistory(history) {
  const recent = history.slice(-6).reverse();
  nodes.historyList.innerHTML = recent.length
    ? recent
        .map((event) => {
          const time = new Date(event.timestamp * 1000).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          });
          return `<div class="history-item"><span><strong>${event.emotion}</strong> ${time}</span><span>${Math.round(event.confidence * 100)}%</span></div>`;
        })
        .join("")
    : `<div class="history-item"><span><strong>neutral</strong> waiting for signal</span><span>0%</span></div>`;
}

function drawOverlay(faces, frame) {
  const canvas = nodes.overlay;
  const rect = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * scale);
  canvas.height = Math.round(rect.height * scale);
  const context = canvas.getContext("2d");
  context.scale(scale, scale);
  context.clearRect(0, 0, rect.width, rect.height);

  const scaleX = rect.width / frame.width;
  const scaleY = rect.height / frame.height;
  faces.forEach((face) => {
    const color = emotionColors[face.emotion] || emotionColors.neutral;
    const x = face.box.x * scaleX;
    const y = face.box.y * scaleY;
    const width = face.box.width * scaleX;
    const height = face.box.height * scaleY;
    context.strokeStyle = color;
    context.lineWidth = 2;
    context.shadowBlur = 14;
    context.shadowColor = color;
    context.strokeRect(x, y, width, height);
    context.shadowBlur = 0;
    context.fillStyle = hexToRgba(color, 0.18);
    context.fillRect(x, y, width, 28);
    context.fillStyle = "#ecfff9";
    context.font = "700 13px system-ui";
    context.fillText(`${face.emotion} ${Math.round(face.confidence * 100)}%`, x + 8, y + 19);
  });
}

function clearOverlay() {
  const context = nodes.overlay.getContext("2d");
  context.clearRect(0, 0, nodes.overlay.width, nodes.overlay.height);
}

function drawHistory(history) {
  const canvas = nodes.historyCanvas;
  const context = scaledCanvasContext(canvas);
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  context.clearRect(0, 0, width, height);
  drawGrid(context, width, height);

  const timeline = history.slice(-30);
  if (!timeline.length) {
    context.fillStyle = "rgba(236, 255, 249, 0.58)";
    context.font = "700 16px system-ui";
    context.fillText("Awaiting mood history", 20, height / 2);
    return;
  }

  const step = width / Math.max(timeline.length - 1, 1);
  context.lineWidth = 3;
  context.lineJoin = "round";
  context.beginPath();
  timeline.forEach((event, index) => {
    const emotionIndex = emotions.indexOf(event.emotion);
    const y = 22 + (emotionIndex / Math.max(emotions.length - 1, 1)) * (height - 44);
    const x = index * step;
    if (index === 0) {
      context.moveTo(x, y);
    } else {
      context.lineTo(x, y);
    }
  });
  context.strokeStyle = "#34f5c5";
  context.shadowBlur = 18;
  context.shadowColor = "rgba(52, 245, 197, 0.45)";
  context.stroke();
  context.shadowBlur = 0;

  timeline.forEach((event, index) => {
    const emotionIndex = emotions.indexOf(event.emotion);
    const y = 22 + (emotionIndex / Math.max(emotions.length - 1, 1)) * (height - 44);
    const x = index * step;
    context.fillStyle = emotionColors[event.emotion] || emotionColors.neutral;
    context.beginPath();
    context.arc(x, y, 4 + event.confidence * 5, 0, Math.PI * 2);
    context.fill();
  });
}

function drawWaveform() {
  const canvas = nodes.waveformCanvas;
  const context = scaledCanvasContext(canvas);
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const color = emotionColors[state.lastEmotion] || emotionColors.neutral;
  state.waveformPhase += 0.035;

  context.clearRect(0, 0, width, height);
  drawGrid(context, width, height, 36);

  const bars = 64;
  const barWidth = width / bars;
  for (let index = 0; index < bars; index += 1) {
    const wave = Math.sin(index * 0.42 + state.waveformPhase) * 0.5 + 0.5;
    const pulse = Math.sin(index * 0.13 - state.waveformPhase * 1.8) * 0.5 + 0.5;
    const barHeight = 18 + (wave * 0.62 + pulse * 0.38) * (height - 38);
    const x = index * barWidth + 2;
    const y = (height - barHeight) / 2;
    context.fillStyle = hexToRgba(color, 0.34 + wave * 0.5);
    context.fillRect(x, y, Math.max(barWidth - 4, 2), barHeight);
  }

  requestAnimationFrame(drawWaveform);
}

function drawGrid(context, width, height, gap = 42) {
  context.save();
  context.strokeStyle = "rgba(236, 255, 249, 0.06)";
  context.lineWidth = 1;
  for (let x = 0; x < width; x += gap) {
    context.beginPath();
    context.moveTo(x, 0);
    context.lineTo(x, height);
    context.stroke();
  }
  for (let y = 0; y < height; y += gap) {
    context.beginPath();
    context.moveTo(0, y);
    context.lineTo(width, y);
    context.stroke();
  }
  context.restore();
}

function scaledCanvasContext(canvas) {
  const rect = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(rect.width * scale) || canvas.height !== Math.round(rect.height * scale)) {
    canvas.width = Math.round(rect.width * scale);
    canvas.height = Math.round(rect.height * scale);
  }
  const context = canvas.getContext("2d");
  context.setTransform(scale, 0, 0, scale, 0, 0);
  return context;
}

async function sendFeedback(action) {
  if (!state.latest) {
    return;
  }
  await fetchJson("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      sessionId: state.sessionId,
      emotion: state.latest.analysis.primaryEmotion,
      action,
    }),
  });
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

function asPercent(value) {
  return `${Math.round((value || 0) * 100)}%`;
}

function hexToRgba(hex, alpha) {
  const clean = hex.replace("#", "");
  const value = Number.parseInt(clean, 16);
  const red = (value >> 16) & 255;
  const green = (value >> 8) & 255;
  const blue = value & 255;
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

function getSessionId() {
  const stored = localStorage.getItem("moodtunes-session-id");
  if (stored) {
    return stored;
  }
  const next = `session-${crypto.randomUUID()}`;
  localStorage.setItem("moodtunes-session-id", next);
  return next;
}
