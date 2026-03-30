import os
import threading
import time
from flask import Flask, render_template_string, Response, request, jsonify

# =============================================================================
# CONFIGURAÇÃO DO FLASK
# =============================================================================
app = Flask(__name__)

# Dicionário para armazenar dados das câmeras ativas
# Estrutura: { 'session_id': {'name': str, 'frame': bytes, 'active': bool, 'timestamp': float} }
active_cameras = {}
lock = threading.Lock()

# =============================================================================
# TEMPLATES HTML (Embutidos para facilitar o deploy)
# =============================================================================

DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>📡 Central de Monitoramento</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Segoe UI', system-ui, sans-serif; background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%); color: #fff; min-height: 100vh; }
        header { background: rgba(255,255,255,0.1); backdrop-filter: blur(10px); padding: 1rem 2rem; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.1); }
        header h1 { font-size: 1.5rem; font-weight: 600; }
        .container { max-width: 1200px; margin: 2rem auto; padding: 0 1rem; }
        .info-box { background: rgba(255,255,255,0.05); border-radius: 12px; padding: 1rem; margin-bottom: 1.5rem; border: 1px solid rgba(255,255,255,0.1); }
        .info-box code { background: rgba(0,0,0,0.3); padding: 2px 6px; border-radius: 4px; font-family: monospace; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 1.5rem; }
        .card { background: rgba(255,255,255,0.05); border-radius: 16px; overflow: hidden; border: 1px solid rgba(255,255,255,0.1); transition: transform 0.2s, box-shadow 0.2s; }
        .card:hover { transform: translateY(-4px); box-shadow: 0 12px 40px rgba(0,0,0,0.3); }
        .card-header { padding: 1rem; background: rgba(0,0,0,0.2); display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.05); }
        .card-header .name { font-weight: 600; font-size: 1.1rem; }
        .status-dot { width: 10px; height: 10px; border-radius: 50%; background: #666; }
        .status-dot.online { background: #00e676; box-shadow: 0 0 10px #00e676; }
        .video-container { width: 100%; aspect-ratio: 16/9; background: #000; display: flex; align-items: center; justify-content: center; position: relative; }
        .video-container img { width: 100%; height: 100%; object-fit: contain; }
        .video-container .placeholder { color: #666; font-size: 0.9rem; }
        .card-footer { padding: 1rem; display: flex; gap: 0.5rem; flex-wrap: wrap; }
        .btn { padding: 0.5rem 1rem; border-radius: 8px; text-decoration: none; font-size: 0.9rem; font-weight: 500; border: none; cursor: pointer; transition: opacity 0.2s; display: inline-flex; align-items: center; gap: 0.3rem; }
        .btn-primary { background: #3b82f6; color: white; }
        .btn-secondary { background: rgba(255,255,255,0.1); color: white; }
        .btn:hover { opacity: 0.9; }
        .btn:active { transform: scale(0.98); }
        .empty-state { text-align: center; padding: 3rem; color: #888; }
        .empty-state p { margin-top: 0.5rem; }
        @media (max-width: 600px) {
            header { flex-direction: column; gap: 1rem; text-align: center; }
            .grid { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <header>
        <h1>📡 Central de Monitoramento</h1>
        <div style="font-size: 0.9rem; opacity: 0.8;">Câmeras ativas: <span id="count">0</span></div>
    </header>

    <div class="container">
        <div class="info-box">
            <strong>📋 Como usar:</strong>
            <p style="margin-top: 0.5rem; line-height: 1.5;">
                1. Envie este link para o usuário: <code id="baseUrl">https://seu-app.onrender.com/join/ID_UNICO</code><br>
                2. Substitua <code>ID_UNICO</code> por um nome (ex: <code>Joao</code>, <code>Sala01</code>)<br>
                3. Quando o usuário acessar e permitir a câmera, ela aparecerá abaixo automaticamente.
            </p>
        </div>

        <div id="cameraGrid" class="grid">
            <div class="empty-state">
                <div style="font-size: 3rem;">📭</div>
                <p>Nenhuma câmera conectada ainda.</p>
                <p style="font-size: 0.9rem;">Aguardando conexões...</p>
            </div>
        </div>
    </div>

    <script>
        const baseUrl = window.location.origin;
        document.getElementById('baseUrl').textContent = baseUrl + '/join/ID_UNICO';

        async function loadCameras() {
            try {
                const res = await fetch('/api/cameras');
                const data = await res.json();
                const grid = document.getElementById('cameraGrid');
                const count = document.getElementById('count');

                count.textContent = data.cameras.length;

                if (data.cameras.length === 0) {
                    grid.innerHTML = `
                        <div class="empty-state">
                            <div style="font-size: 3rem;">📭</div>
                            <p>Nenhuma câmera conectada ainda.</p>
                            <p style="font-size: 0.9rem;">Aguardando conexões...</p>
                        </div>`;
                    return;
                }

                grid.innerHTML = '';
                data.cameras.forEach(cam => {
                    const videoUrl = `/video/${cam.id}?t=${Date.now()}`;
                    const inviteLink = `${baseUrl}/join/${cam.id}`;

                    const card = document.createElement('div');
                    card.className = 'card';
                    card.innerHTML = `
                        <div class="card-header">
                            <span class="name">📱 ${cam.name}</span>
                            <span class="status-dot online" title="Online"></span>
                        </div>
                        <div class="video-container">
                            <img src="${videoUrl}" alt="Stream de ${cam.name}" onerror="this.parentElement.innerHTML='<div class=\\'placeholder\\'>Aguardando frame...</div>'">
                        </div>
                        <div class="card-footer">
                            <a href="${inviteLink}" class="btn btn-secondary" target="_blank" onclick="navigator.clipboard.writeText('${inviteLink}'); alert('Link copiado!'); return false;">🔗 Copiar Link</a>
                            <button class="btn btn-primary" onclick="openFullscreen('${cam.id}')">🔍 Abrir</button>
                        </div>
                    `;
                    grid.appendChild(card);
                });
            } catch (err) {
                console.error('Erro ao carregar câmeras:', err);
            }
        }

        function openFullscreen(cameraId) {
            const win = window.open(`/video/${cameraId}`, '_blank');
            if (win) win.document.title = `Câmera: ${cameraId}`;
        }

        // Carrega imediatamente e atualiza a cada 2 segundos
        loadCameras();
        setInterval(loadCameras, 2000);
    </script>
</body>
</html>
"""

CLIENT_HTML = """
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <title>📹 Transmitir Câmera</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: system-ui, -apple-system, sans-serif; background: #000; color: #fff; min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 1rem; }
        .container { width: 100%; max-width: 500px; text-align: center; }
        h1 { margin-bottom: 1.5rem; font-weight: 600; }
        .setup-box { background: rgba(255,255,255,0.1); border-radius: 16px; padding: 1.5rem; border: 1px solid rgba(255,255,255,0.1); }
        input { width: 100%; padding: 0.8rem; border-radius: 10px; border: 1px solid rgba(255,255,255,0.2); background: rgba(255,255,255,0.1); color: #fff; font-size: 1rem; margin-bottom: 1rem; }
        input::placeholder { color: rgba(255,255,255,0.5); }
        input:focus { outline: none; border-color: #3b82f6; }
        button { width: 100%; padding: 1rem; border-radius: 10px; border: none; background: #22c55e; color: white; font-size: 1rem; font-weight: 600; cursor: pointer; transition: background 0.2s; }
        button:hover { background: #16a34a; }
        button:disabled { background: #666; cursor: not-allowed; }
        video { width: 100%; border-radius: 12px; background: #111; margin: 1rem 0; transform: scaleX(-1); }
        #status { padding: 0.8rem; background: rgba(34,197,94,0.2); border-radius: 8px; color: #22c55e; font-size: 0.9rem; margin-top: 1rem; }
        #status.error { background: rgba(239,68,68,0.2); color: #ef4444; }
        .hidden { display: none !important; }
        .info { font-size: 0.85rem; color: #888; margin-top: 1rem; line-height: 1.4; }
    </style>
</head>
<body>
    <div class="container">
        <h1>📹 Transmitir Câmera</h1>

        <div id="setupBox" class="setup-box">
            <p style="margin-bottom: 1rem; opacity: 0.9;">Digite seu nome para identificar esta câmera:</p>
            <input type="text" id="userName" placeholder="Ex: João, Sala de Reunião..." maxlength="30">
            <button id="startBtn" onclick="startCamera()">🎥 Iniciar Transmissão</button>
            <p class="info">🔒 Sua câmera será transmitida apenas para o administrador. Toque em "Permitir" quando solicitado.</p>
        </div>

        <video id="video" autoplay playsinline muted class="hidden"></video>
        <canvas id="canvas" class="hidden"></canvas>
        <div id="status" class="hidden">✅ Transmitindo... <span id="fps" style="opacity: 0.7;"></span></div>
    </div>

    <script>
        const sessionId = "{{ session_id }}";
        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const statusDiv = document.getElementById('status');
        const fpsSpan = document.getElementById('fps');
        let streaming = false;
        let frameCount = 0;
        let lastFpsUpdate = Date.now();

        async function startCamera() {
            const name = document.getElementById('userName').value.trim();
            if (!name) {
                alert("Por favor, digite um nome para identificar sua câmera.");
                return;
            }

            const btn = document.getElementById('startBtn');
            btn.disabled = true;
            btn.textContent = "Conectando...";

            try {
                // Registra o nome no servidor
                await fetch(`/register/${sessionId}`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({name: name})
                });

                // Mostra interface de vídeo
                document.getElementById('setupBox').classList.add('hidden');
                video.classList.remove('hidden');
                statusDiv.classList.remove('hidden');

                // Acessa a câmera traseira ('environment')
                const stream = await navigator.mediaDevices.getUserMedia({ 
                    video: { 
                        facingMode: 'environment', 
                        width: { ideal: 640 }, 
                        height: { ideal: 480 }
                    },
                    audio: false
                });

                video.srcObject = stream;
                streaming = true;
                btn.textContent = "Transmitindo";

                // Inicia loop de envio de frames
                sendFrames();

                // Monitora FPS
                setInterval(() => {
                    const now = Date.now();
                    const delta = (now - lastFpsUpdate) / 1000;
                    fpsSpan.textContent = `(${Math.round(frameCount / delta)} FPS)`;
                    frameCount = 0;
                    lastFpsUpdate = now;
                }, 1000);

            } catch (err) {
                console.error('Erro na câmera:', err);
                statusDiv.textContent = `❌ Erro: ${err.message || 'Não foi possível acessar a câmera'}`;
                statusDiv.classList.add('error');
                document.getElementById('setupBox').classList.remove('hidden');
                btn.disabled = false;
                btn.textContent = "🎥 Tentar Novamente";
            }
        }

        function sendFrames() {
            if (!streaming || !video.videoWidth) {
                setTimeout(sendFrames, 100);
                return;
            }

            // Ajusta canvas para resolução do vídeo
            if (canvas.width !== video.videoWidth) {
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
            }

            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0);

            // Converte para JPEG com qualidade balanceada (0.5 = bom equilíbrio qualidade/tamanho)
            canvas.toBlob((blob) => {
                if (!blob || !streaming) return;

                // Envia frame via POST
                fetch(`/upload/${sessionId}`, {
                    method: 'POST',
                    body: blob,
                    keepalive: true
                }).catch(e => console.log("Erro de envio (ignorável):", e));

                frameCount++;
            }, 'image/jpeg', 0.5);

            // Controla taxa de envio (~15 FPS = 66ms entre frames)
            setTimeout(sendFrames, 66);
        }

        // Limpa recursos ao fechar a página
        window.addEventListener('beforeunload', () => {
            streaming = false;
            if (video.srcObject) {
                video.srcObject.getTracks().forEach(track => track.stop());
            }
        });
    </script>
</body>
</html>
"""


# =============================================================================
# ROTAS DO FLASK
# =============================================================================

@app.route('/')
def dashboard():
    """Página principal: Dashboard para o administrador"""
    return render_template_string(DASHBOARD_HTML)


@app.route('/join/<session_id>')
def client_page(session_id):
    """Página para o usuário do celular: Acessa a câmera"""
    return render_template_string(CLIENT_HTML, session_id=session_id)


@app.route('/register/<session_id>', methods=['POST'])
def register_camera(session_id):
    """Registra o nome da câmera quando o usuário inicia"""
    try:
        data = request.get_json()
        name = data.get('name', 'Anônimo') if data else 'Anônimo'

        with lock:
            active_cameras[session_id] = {
                'name': name[:30],  # Limita tamanho do nome
                'frame': b'',
                'active': True,
                'timestamp': time.time()
            }
        return jsonify({'status': 'ok'}), 200
    except Exception as e:
        print(f"Erro ao registrar câmera: {e}")
        return jsonify({'status': 'error'}), 500


@app.route('/upload/<session_id>', methods=['POST'])
def upload_frame(session_id):
    """Recebe frames JPEG dos clientes"""
    if request.data:
        with lock:
            # Cria entrada se não existir
            if session_id not in active_cameras:
                active_cameras[session_id] = {
                    'name': 'Desconhecido',
                    'frame': b'',
                    'active': True,
                    'timestamp': time.time()
                }
            # Atualiza frame e timestamp
            active_cameras[session_id]['frame'] = request.data
            active_cameras[session_id]['timestamp'] = time.time()
            active_cameras[session_id]['active'] = True
        return '', 200
    return '', 400


@app.route('/api/cameras')
def get_cameras():
    """API: Retorna lista de câmeras ativas para o dashboard"""
    with lock:
        now = time.time()
        # Filtra câmeras ativas (último frame há menos de 10 segundos)
        cameras = [
            {'id': cid, 'name': info['name']}
            for cid, info in active_cameras.items()
            if info['active'] and (now - info['timestamp']) < 10
        ]
    return jsonify({'cameras': cameras})


@app.route('/video/<session_id>')
def stream_video(session_id):
    """Stream MJPEG: Serve frames para o navegador em tempo real"""

    def generate():
        while True:
            with lock:
                if session_id in active_cameras:
                    frame = active_cameras[session_id]['frame']
                    # Marca como inativa se ficar 15s sem atualizar
                    if time.time() - active_cameras[session_id]['timestamp'] > 15:
                        active_cameras[session_id]['active'] = False
                else:
                    frame = b''

            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            else:
                time.sleep(0.1)  # Evita CPU spike quando sem frame

    return Response(
        generate(),
        mimetype='multipart/x-mixed-replace; boundary=frame',
        headers={'Cache-Control': 'no-cache, no-store, must-revalidate'}
    )


# =============================================================================
# INICIALIZAÇÃO (Compatível com Render + Local)
# =============================================================================

if __name__ == '__main__':
    # Porta dinâmica: usa variável do Render ou padrão 10000 para local
    port = int(os.environ.get('PORT', 10000))

    print(f"🚀 Servidor iniciado na porta {port}")
    print(f"📱 Link para celular: https://SEU_APP.onrender.com/join/ID_UNICO")
    print(f"💻 Dashboard: https://SEU_APP.onrender.com/")

    # threaded=True é essencial para lidar com múltiplas conexões simultâneas
    app.run(host='0.0.0.0', port=port, debug=True, threaded=True)