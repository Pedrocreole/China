"""
WebCam Streamer - Versão com Páginas Separadas
- Página do Notebook: / (visualizar câmeras)
- Página do Celular: /mobile (transmitir câmera)
"""

import os
import base64
import time
import threading
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify, Response
from flask_socketio import SocketIO, join_room

app = Flask(__name__)
app.config["SECRET_KEY"] = "webcam-streamer-secret"

# Configuração do Socket.IO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

cameras = {}
cameras_lock = threading.Lock()

# ==================== PÁGINA DO NOTEBOOK (VISUALIZAÇÃO) ====================

NOTEBOOK_PAGE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>WebCam Streamer - Notebook</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            background: linear-gradient(135deg, #0d1117 0%, #010409 100%);
            color: #e6edf3;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            min-height: 100vh;
            padding: 20px;
        }

        .container {
            max-width: 1400px;
            margin: 0 auto;
        }

        .header {
            background: #161b22;
            border-radius: 16px;
            padding: 30px;
            margin-bottom: 30px;
            text-align: center;
            border: 1px solid #30363d;
        }

        h1 {
            font-size: 2rem;
            color: #58a6ff;
            margin-bottom: 10px;
        }

        .subtitle {
            color: #8b949e;
            margin-bottom: 20px;
        }

        .info-box {
            background: #0d1117;
            border-radius: 12px;
            padding: 20px;
            margin: 20px 0;
            border: 1px solid #30363d;
        }

        .url-display {
            background: #010409;
            padding: 15px;
            border-radius: 8px;
            font-family: monospace;
            font-size: 1.1rem;
            color: #3fb950;
            word-break: break-all;
            margin: 15px 0;
        }

        .btn-copy {
            background: #1f6feb;
            color: white;
            border: none;
            padding: 10px 24px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 1rem;
            transition: all 0.3s;
        }

        .btn-copy:hover {
            background: #388bfd;
            transform: scale(1.05);
        }

        .cameras-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(500px, 1fr));
            gap: 24px;
            margin-top: 20px;
        }

        .camera-card {
            background: #161b22;
            border-radius: 16px;
            overflow: hidden;
            border: 1px solid #30363d;
            transition: transform 0.2s, border-color 0.2s;
        }

        .camera-card:hover {
            transform: translateY(-4px);
            border-color: #58a6ff;
        }

        .camera-header {
            background: #21262d;
            padding: 15px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #30363d;
        }

        .camera-name {
            font-size: 1.1rem;
            font-weight: bold;
            color: #58a6ff;
        }

        .camera-fps {
            font-family: monospace;
            font-size: 0.9rem;
            background: #0d1117;
            padding: 4px 12px;
            border-radius: 20px;
            color: #3fb950;
        }

        .video-container {
            background: #000;
            aspect-ratio: 16/9;
            position: relative;
        }

        .video-container canvas {
            width: 100%;
            height: 100%;
            display: block;
        }

        .no-signal {
            position: absolute;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: rgba(0,0,0,0.8);
            color: #8b949e;
            flex-direction: column;
            gap: 10px;
        }

        .camera-footer {
            background: #21262d;
            padding: 12px 20px;
            display: flex;
            justify-content: space-between;
            font-size: 0.85rem;
            border-top: 1px solid #30363d;
        }

        .status-online {
            color: #3fb950;
        }

        .status-offline {
            color: #f85149;
        }

        .empty-state {
            text-align: center;
            padding: 80px;
            background: #161b22;
            border-radius: 16px;
            border: 2px dashed #30363d;
        }

        .empty-icon {
            font-size: 64px;
            margin-bottom: 20px;
        }

        .stats-bar {
            display: flex;
            gap: 20px;
            justify-content: center;
            margin-top: 20px;
        }

        .stat {
            background: #21262d;
            padding: 8px 16px;
            border-radius: 20px;
            font-size: 0.85rem;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📷 WebCam Streamer</h1>
            <div class="subtitle">Transforme seu celular em uma câmera wireless</div>

            <div class="info-box">
                <div style="margin-bottom: 10px;">📱 LINK PARA O CELULAR:</div>
                <div class="url-display" id="mobileUrl">Carregando...</div>
                <button class="btn-copy" onclick="copyUrl()">📋 Copiar Link</button>
                <div class="stats-bar">
                    <div class="stat">🔌 Mesma rede WiFi</div>
                    <div class="stat">📱 Abra no celular</div>
                    <div class="stat">🎥 Clique em Iniciar</div>
                </div>
            </div>
        </div>

        <h2 style="margin-bottom: 20px;">📡 Câmeras Conectadas</h2>

        <div id="camerasContainer" class="cameras-grid">
            <div class="empty-state">
                <div class="empty-icon">📱</div>
                <h3>Nenhuma câmera conectada</h3>
                <p style="margin-top: 10px; color: #8b949e;">
                    1. Copie o link acima<br>
                    2. Abra no navegador do celular<br>
                    3. Clique em "INICIAR CÂMERA"<br>
                    4. Permita o acesso à câmera
                </p>
            </div>
        </div>
    </div>

    <script src="https://cdn.socket.io/4.7.4/socket.io.min.js"></script>
    <script>
        const socket = io();
        const cameras = {};

        // Mostrar URL do celular
        const mobileUrl = window.location.protocol + '//' + window.location.host + '/mobile';
        document.getElementById('mobileUrl').textContent = mobileUrl;

        function copyUrl() {
            navigator.clipboard.writeText(mobileUrl);
            alert('✅ Link copiado! Abra no navegador do celular');
        }

        function createCameraCard(cameraId, cameraName) {
            const container = document.getElementById('camerasContainer');
            const empty = container.querySelector('.empty-state');
            if (empty) empty.remove();

            const card = document.createElement('div');
            card.className = 'camera-card';
            card.id = `camera-${cameraId}`;
            card.innerHTML = `
                <div class="camera-header">
                    <span class="camera-name" id="name-${cameraId}">${escapeHtml(cameraName)}</span>
                    <span class="camera-fps" id="fps-${cameraId}">0 fps</span>
                </div>
                <div class="video-container">
                    <canvas id="canvas-${cameraId}" width="1280" height="720"></canvas>
                    <div class="no-signal" id="nosignal-${cameraId}" style="display: none;">
                        <div>📷</div>
                        <div>Aguardando sinal...</div>
                    </div>
                </div>
                <div class="camera-footer">
                    <span id="status-${cameraId}" class="status-online">🟢 Conectado</span>
                    <span>📊 Frames: <span id="frames-${cameraId}">0</span></span>
                </div>
            `;
            container.appendChild(card);
            cameras[cameraId] = { frameCount: 0 };
        }

        function updateCameraFrame(cameraId, frameData, fps) {
            if (!cameras[cameraId]) {
                createCameraCard(cameraId, frameData.name || 'Câmera');
            }

            const canvas = document.getElementById(`canvas-${cameraId}`);
            const nosignal = document.getElementById(`nosignal-${cameraId}`);

            if (canvas) {
                const img = new Image();
                img.onload = () => {
                    const ctx = canvas.getContext('2d');
                    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
                    if (nosignal) nosignal.style.display = 'none';
                };
                img.src = 'data:image/jpeg;base64,' + frameData.frame;
            }

            document.getElementById(`fps-${cameraId}`).textContent = (fps || 0) + ' fps';
            cameras[cameraId].frameCount = (cameras[cameraId].frameCount || 0) + 1;
            document.getElementById(`frames-${cameraId}`).textContent = cameras[cameraId].frameCount;
        }

        function updateCameraStatus(cameraId, connected, name) {
            if (!cameras[cameraId] && connected) {
                createCameraCard(cameraId, name || 'Câmera');
            }

            if (cameras[cameraId]) {
                const statusEl = document.getElementById(`status-${cameraId}`);
                if (statusEl) {
                    if (connected) {
                        statusEl.className = 'status-online';
                        statusEl.innerHTML = '🟢 Conectado';
                    } else {
                        statusEl.className = 'status-offline';
                        statusEl.innerHTML = '🔴 Desconectado';
                    }
                }
                if (name) {
                    document.getElementById(`name-${cameraId}`).textContent = name;
                }
            }
        }

        socket.on('connect', () => {
            console.log('✅ Conectado ao servidor');
            socket.emit('join_viewer');
        });

        socket.on('camera_connected', (data) => {
            console.log('📱 Câmera conectada:', data.id);
            updateCameraStatus(data.id, true, data.name);
        });

        socket.on('camera_disconnected', (data) => {
            console.log('📱 Câmera desconectada:', data.id);
            updateCameraStatus(data.id, false);
        });

        socket.on('camera_frame', (data) => {
            updateCameraFrame(data.camera_id, data, data.fps);
        });

        function escapeHtml(str) {
            const div = document.createElement('div');
            div.appendChild(document.createTextNode(str || ''));
            return div.innerHTML;
        }
    </script>
</body>
</html>"""

# ==================== PÁGINA DO CELULAR (TRANSMISSOR) ====================

MOBILE_PAGE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <title>WebCam Streamer - Celular</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            background: linear-gradient(135deg, #0d1117 0%, #010409 100%);
            color: #e6edf3;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            min-height: 100vh;
            padding: 16px;
        }

        .container {
            max-width: 500px;
            margin: 0 auto;
        }

        .card {
            background: #161b22;
            border-radius: 20px;
            padding: 24px;
            margin-bottom: 20px;
            border: 1px solid #30363d;
        }

        h2 {
            text-align: center;
            color: #58a6ff;
            margin-bottom: 20px;
            font-size: 1.5rem;
        }

        .preview-area {
            background: #000;
            border-radius: 16px;
            overflow: hidden;
            aspect-ratio: 16/9;
            margin-bottom: 20px;
            position: relative;
            border: 2px solid #30363d;
        }

        #videoPreview {
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }

        .preview-overlay {
            position: absolute;
            inset: 0;
            display: flex;
            align-items: center;
            justify-content: center;
            background: rgba(0,0,0,0.85);
            flex-direction: column;
            gap: 15px;
            cursor: pointer;
        }

        .big-play {
            width: 80px;
            height: 80px;
            background: #1f6feb;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 40px;
            transition: transform 0.3s;
        }

        .big-play:active {
            transform: scale(0.95);
        }

        .status-badge {
            display: block;
            width: 100%;
            padding: 12px;
            text-align: center;
            border-radius: 12px;
            margin-bottom: 16px;
            font-weight: bold;
            font-size: 1rem;
        }

        .status-offline {
            background: rgba(218,54,51,0.2);
            color: #f85149;
            border: 1px solid rgba(218,54,51,0.3);
        }

        .status-online {
            background: rgba(63,185,80,0.2);
            color: #3fb950;
            border: 1px solid rgba(63,185,80,0.3);
        }

        .status-streaming {
            background: rgba(31,111,235,0.2);
            color: #58a6ff;
            border: 1px solid rgba(31,111,235,0.3);
        }

        .input-group {
            margin-bottom: 16px;
        }

        .input-group label {
            display: block;
            margin-bottom: 8px;
            color: #8b949e;
            font-size: 0.85rem;
            font-weight: 500;
        }

        input, select {
            width: 100%;
            padding: 12px;
            background: #0d1117;
            border: 1px solid #30363d;
            border-radius: 12px;
            color: #e6edf3;
            font-size: 1rem;
        }

        button {
            width: 100%;
            padding: 16px;
            border-radius: 12px;
            border: none;
            font-size: 1.1rem;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            margin-bottom: 12px;
        }

        button:active {
            transform: scale(0.98);
        }

        .btn-start {
            background: linear-gradient(135deg, #1f6feb, #388bfd);
            color: white;
        }

        .btn-stop {
            background: linear-gradient(135deg, #da3633, #f85149);
            color: white;
        }

        .btn-secondary {
            background: #21262d;
            color: white;
            border: 1px solid #30363d;
        }

        .stats-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 12px;
            margin: 20px 0;
        }

        .stat-card {
            background: #0d1117;
            padding: 12px;
            text-align: center;
            border-radius: 12px;
            border: 1px solid #21262d;
        }

        .stat-value {
            font-size: 1.5rem;
            font-weight: bold;
            color: #58a6ff;
            font-family: monospace;
        }

        .stat-label {
            font-size: 0.7rem;
            color: #8b949e;
            margin-top: 4px;
        }

        .log-area {
            background: #0d1117;
            padding: 12px;
            border-radius: 12px;
            font-family: monospace;
            font-size: 0.7rem;
            max-height: 100px;
            overflow-y: auto;
            border: 1px solid #21262d;
        }

        .log-entry {
            padding: 4px 0;
            border-bottom: 1px solid #21262d;
        }

        .log-success {
            color: #3fb950;
        }

        .log-error {
            color: #f85149;
        }

        .button-group {
            display: flex;
            gap: 10px;
            margin-top: 10px;
        }

        .button-group button {
            flex: 1;
            margin-bottom: 0;
        }

        .hidden {
            display: none;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="card">
            <h2>📱 Transmissor de Câmera</h2>

            <div class="status-badge status-offline" id="statusDisplay">
                🔴 Desconectado
            </div>

            <div class="preview-area">
                <video id="videoPreview" autoplay playsinline muted></video>
                <div class="preview-overlay" id="previewOverlay" onclick="startCamera()">
                    <div class="big-play">▶</div>
                    <div>Clique para iniciar a câmera</div>
                </div>
            </div>

            <div class="stats-grid hidden" id="statsPanel">
                <div class="stat-card">
                    <div class="stat-value" id="statFps">0</div>
                    <div class="stat-label">FPS</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value" id="statFrames">0</div>
                    <div class="stat-label">Frames</div>
                </div>
                <div class="stat-card">
                    <div class="stat-value" id="statKb">0</div>
                    <div class="stat-label">KB/Frame</div>
                </div>
            </div>

            <div class="input-group">
                <label>📝 Nome da Câmera</label>
                <input type="text" id="cameraNameInput" value="Meu Celular">
            </div>

            <div class="input-group">
                <label>🎨 Qualidade da Imagem</label>
                <select id="qualitySelect">
                    <option value="0.5">Baixa (Mais rápido)</option>
                    <option value="0.7" selected>Média (Recomendado)</option>
                    <option value="0.9">Alta (Melhor qualidade)</option>
                </select>
            </div>

            <div class="input-group">
                <label>⚡ Taxa de Quadros (FPS)</label>
                <select id="fpsSelect">
                    <option value="10">10 FPS (Economia)</option>
                    <option value="15" selected>15 FPS (Recomendado)</option>
                    <option value="24">24 FPS (Suave)</option>
                    <option value="30">30 FPS (Muito suave)</option>
                </select>
            </div>

            <button class="btn-start" id="startBtn" onclick="startCamera()">
                🎥 INICIAR CÂMERA
            </button>

            <button class="btn-stop hidden" id="stopBtn" onclick="stopCamera()">
                ⏹️ PARAR CÂMERA
            </button>

            <div class="button-group">
                <button class="btn-secondary" id="flipBtn" onclick="flipCamera()" disabled>
                    🔄 Virar
                </button>
                <button class="btn-secondary" id="photoBtn" onclick="takePhoto()" disabled>
                    📸 Foto
                </button>
            </div>

            <div class="log-area" id="logArea">
                <div class="log-entry">🎬 Sistema pronto</div>
                <div class="log-entry">📱 Clique em "INICIAR CÂMERA"</div>
            </div>
        </div>
    </div>

    <script src="https://cdn.socket.io/4.7.4/socket.io.min.js"></script>
    <script>
        // Variáveis
        let mediaStream = null;
        let isActive = false;
        let frameInterval = null;
        let totalFrames = 0;
        let lastFpsTime = Date.now();
        let fpsCounter = 0;
        let currentFacing = 'user';
        let deviceId = 'mobile_' + Date.now() + '_' + Math.random().toString(36).substr(2, 6);

        // Elementos DOM
        const videoElement = document.getElementById('videoPreview');
        const startBtn = document.getElementById('startBtn');
        const stopBtn = document.getElementById('stopBtn');
        const flipBtn = document.getElementById('flipBtn');
        const photoBtn = document.getElementById('photoBtn');
        const statusDisplay = document.getElementById('statusDisplay');
        const statsPanel = document.getElementById('statsPanel');
        const previewOverlay = document.getElementById('previewOverlay');
        const logArea = document.getElementById('logArea');

        // Socket.IO
        const socket = io();

        function addLog(message, type = '') {
            const logEntry = document.createElement('div');
            logEntry.className = 'log-entry';
            if (type === 'success') logEntry.classList.add('log-success');
            if (type === 'error') logEntry.classList.add('log-error');
            const time = new Date().toLocaleTimeString();
            logEntry.textContent = `[${time}] ${message}`;
            logArea.insertBefore(logEntry, logArea.firstChild);
            if (logArea.children.length > 15) {
                logArea.removeChild(logArea.lastChild);
            }
        }

        function updateStatusDisplay(text, type) {
            statusDisplay.textContent = text;
            statusDisplay.className = 'status-badge status-' + type;
        }

        socket.on('connect', () => {
            addLog('✅ Conectado ao servidor', 'success');
            updateStatusDisplay('🟢 Conectado ao servidor', 'online');
        });

        socket.on('disconnect', () => {
            addLog('❌ Desconectado do servidor', 'error');
            updateStatusDisplay('🔴 Desconectado', 'offline');
            if (isActive) stopCamera();
        });

        async function startCamera() {
            addLog('📷 Solicitando acesso à câmera...');

            try {
                mediaStream = await navigator.mediaDevices.getUserMedia({
                    video: {
                        facingMode: currentFacing,
                        width: { ideal: 1280 },
                        height: { ideal: 720 }
                    },
                    audio: false
                });

                videoElement.srcObject = mediaStream;
                previewOverlay.classList.add('hidden');
                statsPanel.classList.remove('hidden');
                startBtn.classList.add('hidden');
                stopBtn.classList.remove('hidden');
                flipBtn.disabled = false;
                photoBtn.disabled = false;

                const cameraName = document.getElementById('cameraNameInput').value;
                socket.emit('camera_connect', {
                    camera_id: deviceId,
                    name: cameraName
                });

                isActive = true;
                startSendingFrames();
                updateStatusDisplay('📡 Transmitindo ao vivo', 'streaming');
                addLog('✅ Câmera iniciada! Transmitindo para o notebook...', 'success');

            } catch (error) {
                addLog('❌ Erro ao acessar câmera: ' + error.message, 'error');
                alert('Erro ao acessar a câmera. Verifique as permissões.');
            }
        }

        function stopCamera() {
            isActive = false;

            if (frameInterval) {
                clearInterval(frameInterval);
                frameInterval = null;
            }

            if (mediaStream) {
                mediaStream.getTracks().forEach(track => track.stop());
                mediaStream = null;
            }

            videoElement.srcObject = null;
            previewOverlay.classList.remove('hidden');
            statsPanel.classList.add('hidden');
            startBtn.classList.remove('hidden');
            stopBtn.classList.add('hidden');
            flipBtn.disabled = true;
            photoBtn.disabled = true;

            socket.emit('camera_disconnect', { camera_id: deviceId });

            totalFrames = 0;
            document.getElementById('statFrames').textContent = '0';
            document.getElementById('statFps').textContent = '0';

            updateStatusDisplay('🟢 Conectado ao servidor', 'online');
            addLog('⏹️ Transmissão encerrada', 'success');
        }

        async function flipCamera() {
            currentFacing = currentFacing === 'user' ? 'environment' : 'user';

            if (mediaStream) {
                mediaStream.getTracks().forEach(track => track.stop());
            }

            try {
                mediaStream = await navigator.mediaDevices.getUserMedia({
                    video: {
                        facingMode: currentFacing,
                        width: { ideal: 1280 },
                        height: { ideal: 720 }
                    },
                    audio: false
                });
                videoElement.srcObject = mediaStream;
                addLog('🔄 Câmera virada: ' + (currentFacing === 'user' ? 'Frontal' : 'Traseira'), 'success');
            } catch (error) {
                addLog('❌ Erro ao virar câmera: ' + error.message, 'error');
            }
        }

        function takePhoto() {
            const canvas = document.createElement('canvas');
            canvas.width = videoElement.videoWidth;
            canvas.height = videoElement.videoHeight;
            canvas.getContext('2d').drawImage(videoElement, 0, 0);

            const link = document.createElement('a');
            link.download = 'foto_' + Date.now() + '.jpg';
            link.href = canvas.toDataURL('image/jpeg', 0.9);
            link.click();
            addLog('📸 Foto salva!', 'success');
        }

        function startSendingFrames() {
            const canvas = document.createElement('canvas');
            const targetFps = parseInt(document.getElementById('fpsSelect').value);
            const interval = 1000 / targetFps;

            if (frameInterval) clearInterval(frameInterval);

            frameInterval = setInterval(() => {
                if (!isActive || !videoElement || videoElement.readyState < 2) return;

                const quality = parseFloat(document.getElementById('qualitySelect').value);
                const width = videoElement.videoWidth || 640;
                const height = videoElement.videoHeight || 480;

                canvas.width = width;
                canvas.height = height;
                canvas.getContext('2d').drawImage(videoElement, 0, 0, width, height);

                const dataUrl = canvas.toDataURL('image/jpeg', quality);
                const base64 = dataUrl.split(',')[1];
                const cameraName = document.getElementById('cameraNameInput').value;

                socket.emit('camera_frame', {
                    camera_id: deviceId,
                    name: cameraName,
                    frame: base64,
                    width: width,
                    height: height
                });

                totalFrames++;
                fpsCounter++;
                const kbSize = Math.round(base64.length * 0.75 / 1024);
                document.getElementById('statKb').textContent = kbSize;
                document.getElementById('statFrames').textContent = totalFrames;

                const now = Date.now();
                if (now - lastFpsTime >= 1000) {
                    document.getElementById('statFps').textContent = fpsCounter;
                    fpsCounter = 0;
                    lastFpsTime = now;
                }
            }, interval);
        }
    </script>
</body>
</html>"""


# ==================== ROTAS ====================

@app.route("/")
def notebook():
    """Página do Notebook - Visualiza as câmeras"""
    return render_template_string(NOTEBOOK_PAGE)


@app.route("/mobile")
def mobile():
    """Página do Celular - Transmite a câmera"""
    return render_template_string(MOBILE_PAGE)


@app.route("/api/cameras")
def api_cameras():
    with cameras_lock:
        cams = []
        for cam_id, cam in cameras.items():
            cams.append({
                "id": cam_id,
                "name": cam["name"],
                "connected": cam["connected"],
                "fps": cam["fps"],
                "frame_count": cam["frame_count"]
            })
        return jsonify({"cameras": cams})


# ==================== SOCKET.IO EVENTOS ====================

@socketio.on("connect")
def handle_connect():
    print(f"📡 Cliente conectado: {request.sid}")


@socketio.on("join_viewer")
def handle_join_viewer():
    join_room("viewers")
    print(f"👁️ Visualizador conectado")


@socketio.on("camera_connect")
def handle_camera_connect(data):
    camera_id = data.get("camera_id")
    with cameras_lock:
        cameras[camera_id] = {
            "id": camera_id,
            "name": data.get("name", "Câmera"),
            "connected": True,
            "connected_at": datetime.now().strftime("%H:%M:%S"),
            "last_frame": None,
            "fps": 0,
            "frame_count": 0,
            "socket_id": request.sid
        }
    socketio.emit("camera_connected", {
        "id": camera_id,
        "name": data.get("name", "Câmera")
    }, room="viewers")
    print(f"📱 Câmera conectada: {camera_id} - {data.get('name')}")


@socketio.on("camera_disconnect")
def handle_camera_disconnect(data):
    camera_id = data.get("camera_id")
    with cameras_lock:
        if camera_id in cameras:
            cameras[camera_id]["connected"] = False
    socketio.emit("camera_disconnected", {"id": camera_id}, room="viewers")
    print(f"📱 Câmera desconectada: {camera_id}")


@socketio.on("camera_frame")
def handle_camera_frame(data):
    camera_id = data.get("camera_id")
    if not camera_id:
        return

    with cameras_lock:
        if camera_id in cameras:
            now = time.time()
            cam = cameras[camera_id]
            if cam["last_frame_time"]:
                elapsed = now - cam["last_frame_time"]
                if elapsed > 0:
                    cam["fps"] = round(1.0 / elapsed, 1)
            cam["last_frame"] = data.get("frame")
            cam["last_frame_time"] = now
            cam["frame_count"] += 1
            cam["name"] = data.get("name", cam["name"])
            fps = cam["fps"]

    socketio.emit("camera_frame", {
        "camera_id": camera_id,
        "name": data.get("name", ""),
        "frame": data.get("frame"),
        "fps": fps
    }, room="viewers")


# ==================== MAIN ====================

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = "0.0.0.0"

    print("\n" + "=" * 60)
    print("📷 WEBCAM STREAMER - Servidor Rodando!")
    print("=" * 60)
    print(f"\n📍 PÁGINA DO NOTEBOOK (Visualizar):")
    print(f"   http://localhost:{port}/")
    print(f"\n📱 PÁGINA DO CELULAR (Transmitir):")
    print(f"   http://<SEU_IP>:{port}/mobile")
    print("\n" + "=" * 60)
    print("\n🔍 Para descobrir seu IP local:")
    print("   Windows: ipconfig | findstr IPv4")
    print("   Mac/Linux: ifconfig | grep inet")
    print("\n📱 Passo a passo:")
    print("   1. Abra a página do NOTEBOOK no computador")
    print("   2. Copie o link da página do CELULAR")
    print("   3. Abra no navegador do celular")
    print("   4. Clique no botão 'INICIAR CÂMERA'")
    print("   5. Permita o acesso à câmera")
    print("   6. A imagem aparecerá no notebook em tempo real!")
    print("=" * 60 + "\n")

    socketio.run(app, host=host, port=port, debug=True, allow_unsafe_werkzeug=True)