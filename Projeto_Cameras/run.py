from pyngrok import ngrok
from app import socketio, app

public_url = ngrok.connect(5000)
print("URL:", public_url)

socketio.run(app, host="0.0.0.0", port=5000)