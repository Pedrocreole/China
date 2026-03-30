from flask import Flask, Response, render_template_string
import cv2
import threading

app = Flask(__name__)

# HTML para mostrar o vídeo
HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Teste de Câmera</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            text-align: center;
            background: #f0f0f0;
            padding: 20px;
        }
        h1 {
            color: #333;
        }
        img {
            border: 3px solid #333;
            border-radius: 10px;
            max-width: 100%;
            box-shadow: 0 0 10px rgba(0,0,0,0.3);
        }
        .info {
            background: white;
            padding: 15px;
            border-radius: 8px;
            margin: 20px auto;
            max-width: 600px;
        }
        button {
            padding: 10px 20px;
            font-size: 16px;
            margin: 10px;
            cursor: pointer;
        }
    </style>
</head>
<body>
    <h1>📷 Teste de Câmera do Notebook</h1>
    <div class="info">
        <p>✅ Câmera funcionando!</p>
        <p>🚀 Stream de vídeo ao vivo</p>
    </div>
    <img src="/video_feed" width="800" height="600">
    <br>
    <button onclick="location.reload()">🔄 Recarregar</button>
</body>
</html>
"""

# Variável global para a câmera
camera = None


def get_camera():
    global camera
    if camera is None:
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            print("Erro: Não foi possível abrir a câmera")
            return None
        print("✅ Câmera aberta com sucesso!")
    return camera


def generate_frames():
    cap = get_camera()
    if cap is None:
        return

    while True:
        success, frame = cap.read()
        if not success:
            break
        else:
            # Codifica o frame como JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()

            # Envia o frame no formato correto para streaming
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')


@app.route('/')
def index():
    return render_template_string(HTML)


@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    print("=" * 50)
    print("📡 Servidor de teste da câmera")
    print("=" * 50)
    print("Acesse no seu navegador:")
    print("  http://127.0.0.1:5000")
    print("  http://localhost:5000")
    print("")
    print("💡 Dicas:")
    print("  - Se a câmera não abrir, tente fechar outros programas")
    print("  - Pressione CTRL+C para parar o servidor")
    print("=" * 50)

    # Testa a câmera antes de iniciar
    test_cam = cv2.VideoCapture(0)
    if test_cam.isOpened():
        print("✅ Câmera encontrada e funcionando!")
        test_cam.release()
    else:
        print("❌ Câmera NÃO encontrada!")
        print("Verifique se:")
        print("  - A câmera do notebook está habilitada")
        print("  - Nenhum outro programa está usando a câmera")
        print("  - Os drivers estão instalados")

    app.run(host='127.0.0.1', port=5000, debug=True, threaded=True)