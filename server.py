import threading
import time
import uuid
from flask import Flask, render_template_string, Response, request, jsonify, redirect, url_for

app = Flask(__name__)

# Armazena frames e infos das câmeras
# Estrutura: { 'session_id': {'name': 'Joao', 'frame': bytes, 'active': True} }
active_cameras = {}
lock = threading.Lock()

# --- HTML DO DASHBOARD (ADMIN) ---
DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <title>Central de Monitoramento</title>
    <style>
        body { font-family: 'Segoe UI', sans-serif; background-color: #1a1a1a; color: #fff; text-align: center; margin: 0; }
        header { background: #333; padding: 15px; box-shadow: 0 2px 5px #000; }
        .container { max-width: 1000px; margin: 20px auto; padding: 20px; }
        .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
        .card { background: #2a2a2a; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 6px #000; }
        .card-header { padding: 10px; background: #444; font-weight: bold; display: flex; justify-content: space-between; }
        .video-container { width: 100%; height: 250px; background: #000; display: flex; align-items: center; justify-content: center; }
        img { max-width: 100%; max-height: 100%; }
        .status-dot { height: 10px; width: 10px; background-color: #bbb; border-radius: 50%; display: inline-block; }
        .online { background-color: #0f0; box-shadow: 0 0 5px #0f0; }
        .btn-link { background: #007bff; color: white; padding: 5px 10px; text-decoration: none; border-radius: 4px; font-size: 12px; }
    </style>
</head>
<body>
    <header>
        <h1>📡 Monitoramento em Tempo Real</h1>
        <p>Links de acesso gerados abaixo</p>
    </header>
    <div class="container">
        <div id="cameraGrid" class="grid">
            <!-- Câmeras serão inseridas aqui via JS -->
        </div>
    </div>

    <script>
        function loadCameras() {
            fetch('/api/cameras')
                .then(res => res.json())
                .then(data => {
                    const grid = document.getElementById('cameraGrid');
                    grid.innerHTML = '';

                    if (data.cameras.length === 0) {
                        grid.innerHTML = '<p>Nenhuma câmera conectada no momento.</p>';
                        return;
                    }

                    data.cameras.forEach(cam => {
                        const link = window.location.origin + '/join/' + cam.id;
                        const html = `
                            <div class="card">
                                <div class="card-header">
                                    <span>📱 ${cam.name}</span>
                                    <span class="status-dot online" title="Online"></span>
                                </div>
                                <div class="video-container">
                                    <img src="/video/${cam.id}?t=${new Date().getTime()}" alt="Stream">
                                </div>
                                <div style="padding: 10px;">
                                    <p style="font-size: 12px; color: #aaa;">Link para convidar:</p>
                                    <a href="${link}" class="btn-link" target="_blank">Copiar Link de Acesso</a>
                                </div>
                            </div>
                        `;
                        grid.innerHTML += html;
                    });
                });
        }
        setInterval(loadCameras, 2000);
        loadCameras();
    </script>
</body>
</html>
"""

# --- HTML DO CLIENTE (CELULAR) ---
CLIENT_HTML = """
<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <title>Transmitir Câmera</title>
    <style>
        body { margin: 0; background: #000; color: #fff; font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; }
        video { width: 100%; max-width: 500px; background: #222; transform: scaleX(-1); }
        #status { margin-top: 10px; padding: 10px; background: #333; width: 100%; text-align: center; }
        button { padding: 15px 30px; font-size: 18px; background: #28a745; color: white; border: none; border-radius: 5px; margin-top: 20px; cursor: pointer; }
        .hidden { display: none; }
    </style>
</head>
<body>
    <h2 id="title">Configurar Câmera</h2>

    <div id="setupBox">
        <input type="text" id="userName" placeholder="Seu Nome (ex: João)" style="padding: 10px; font-size: 16px; width: 80%; margin-bottom: 10px;">
        <br>
        <button onclick="startCamera()">Iniciar Transmissão</button>
    </div>

    <video id="video" autoplay playsinline class="hidden"></video>
    <canvas id="canvas" class="hidden"></canvas>
    <div id="status" class="hidden">Enviando imagens...</div>

    <script>
        const sessionId = "{{ session_id }}";
        const video = document.getElementById('video');
        const canvas = document.getElementById('canvas');
        const statusDiv = document.getElementById('status');
        let streaming = false;

        async function startCamera() {
            const name = document.getElementById('userName').value;
            if (!name) { alert("Por favor, digite seu nome."); return; }

            // Registra o nome no servidor
            await fetch('/register/' + sessionId, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({name: name})
            });

            document.getElementById('setupBox').classList.add('hidden');
            document.getElementById('title').classList.add('hidden');
            video.classList.remove('hidden');
            statusDiv.classList.remove('hidden');

            try {
                // Acessa a câmera (traseira por padrão 'environment')
                const stream = await navigator.mediaDevices.getUserMedia({ 
                    video: { facingMode: 'environment', width: { ideal: 640 }, height: { ideal: 480 } } 
                });
                video.srcObject = stream;
                streaming = true;
                sendFrames();
            } catch (err) {
                alert("Erro ao acessar câmera: " + err);
                console.error(err);
            }
        }

        function sendFrames() {
            if (!streaming) return;

            // Desenha o frame atual no canvas
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0);

            // Converte para Blob JPEG
            canvas.toBlob((blob) => {
                if (!blob) return;

                // Envia para o servidor
                fetch('/upload/' + sessionId, {
                    method: 'POST',
                    body: blob
                }).catch(e => console.log("Erro envio", e));

            }, 'image/jpeg', 0.6); // Qualidade 0.6 para economizar dados

            // Controla FPS (aprox 15fps)
            setTimeout(sendFrames, 66); 
        }
    </script>
</body>
</html>
"""


@app.route('/')
def dashboard():
    return render_template_string(DASHBOARD_HTML)


@app.route('/join/<session_id>')
def client_page(session_id):
    return render_template_string(CLIENT_HTML, session_id=session_id)


@app.route('/register/<session_id>', methods=['POST'])
def register_camera(session_id):
    data = request.json
    name = data.get('name', 'Anônimo')
    with lock:
        if session_id not in active_cameras:
            active_cameras[session_id] = {'name': name, 'frame': b'', 'active': True}
        else:
            active_cameras[session_id]['name'] = name
    return "OK", 200


@app.route('/upload/<session_id>', methods=['POST'])
def upload_frame(session_id):
    if request.data:
        with lock:
            if session_id not in active_cameras:
                active_cameras[session_id] = {'name': 'Desconhecido', 'frame': b'', 'active': True}
            active_cameras[session_id]['frame'] = request.data
            active_cameras[session_id]['active'] = True
        return "OK", 200
    return "Error", 400


@app.route('/api/cameras')
def get_cameras():
    with lock:
        # Retorna lista com ID e Nome
        cameras = [{'id': k, 'name': v['name']} for k, v in active_cameras.items() if v['active']]
    return jsonify({'cameras': cameras})


@app.route('/video/<session_id>')
def stream_video(session_id):
    def generate():
        while True:
            with lock:
                if session_id in active_cameras:
                    frame = active_cameras[session_id]['frame']
                else:
                    frame = b''

            if frame:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
            else:
                time.sleep(0.1)

    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    # Threaded é importante para lidar com múltiplos clientes
    app.run(host='0.0.0.0', port=5000, debug=True, threaded=True)