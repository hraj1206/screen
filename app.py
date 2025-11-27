import os
import io
import time
import logging
from flask import Flask, render_template, Response, request, abort, send_from_directory, jsonify
from PIL import Image
import mss
import pyautogui
from flask_socketio import SocketIO

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("lan-remote")

pyautogui.FAILSAFE = False

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 5000))
FPS = int(os.environ.get("FPS", 8))
DEFAULT_SCALE = float(os.environ.get("SCALE", 0.6))
JPEG_QUALITY = int(os.environ.get("QUALITY", 60))

TOKEN = "harsh"

app = Flask(__name__, static_folder="static", template_folder="templates")
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

def check_token_from_request(req):
    token = req.args.get("token") or req.headers.get("X-Auth-Token")
    return token == TOKEN

@app.route("/")
def index():
    return render_template("index.html", token=TOKEN)

def mjpeg_generator(fps=8, scale=0.6, quality=60):
    delay = 1.0 / float(fps)
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        while True:
            img = sct.grab(monitor)
            im = Image.frombytes("RGB", img.size, img.rgb)
            if scale and scale != 1.0:
                new_size = (max(1, int(im.width * scale)), max(1, int(im.height * scale)))
                im = im.resize(new_size, Image.BILINEAR)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=quality)
            frame = buf.getvalue()
            yield (b"--frame\r\n"
                   b"Content-Type: image/jpeg\r\n\r\n" + frame + b"\r\n")
            time.sleep(delay)

@app.route("/video_feed")
def video_feed():
    if not check_token_from_request(request):
        return abort(401)
    fps = int(request.args.get("fps", FPS))
    scale = float(request.args.get("scale", DEFAULT_SCALE))
    quality = int(request.args.get("quality", JPEG_QUALITY))
    log.info("Serving /video_feed -> fps=%s scale=%s quality=%s", fps, scale, quality)
    return Response(mjpeg_generator(fps=fps, scale=scale, quality=quality),
                    mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(app.static_folder, filename)

@app.route("/test_action")
def test_action():
    if not check_token_from_request(request):
        return abort(401)
    try:
        pyautogui.moveTo(100, 100, duration=0.0)
        pyautogui.click()
        return jsonify({"ok": True, "msg": "moved and clicked"})
    except Exception as e:
        log.exception("test_action failed")
        return jsonify({"ok": False, "error": str(e)}), 500

@socketio.on("connect")
def on_connect(auth):
    token = None
    if isinstance(auth, dict):
        token = auth.get("token")
    if not token:
        token = request.args.get("token")
    if token != TOKEN:
        log.warning("Socket connection rejected (bad token) auth=%s args=%s", auth, dict(request.args))
        return False
    log.info("Socket connected sid=%s remote=%s", request.sid, request.remote_addr)

@socketio.on("disconnect")
def on_disconnect():
    log.info("Socket disconnected sid=%s", request.sid)

def _log_and_return(data_name, data):
    log.info("EVENT %s: %s", data_name, data)
    return data

@socketio.on("mouse_move")
def handle_mouse_move(data):
    _log_and_return("mouse_move", data)
    try:
        x = float(data.get("x", 0.5))
        y = float(data.get("y", 0.5))
        w, h = pyautogui.size()
        px = int(max(0, min(1, x)) * (w - 1))
        py = int(max(0, min(1, y)) * (h - 1))
        pyautogui.moveTo(px, py, duration=0)
    except Exception as e:
        log.exception("mouse_move error: %s", e)

@socketio.on("click")
def handle_click(data):
    _log_and_return("click", data)
    try:
        button = data.get("button", "left")
        pyautogui.click(button=button)
    except Exception as e:
        log.exception("click error: %s", e)

@socketio.on("mouse_down")
def handle_mouse_down(data):
    _log_and_return("mouse_down", data)
    try:
        pyautogui.mouseDown(button=data.get("button", "left"))
    except Exception as e:
        log.exception("mouse_down error: %s", e)

@socketio.on("mouse_up")
def handle_mouse_up(data):
    _log_and_return("mouse_up", data)
    try:
        pyautogui.mouseUp(button=data.get("button", "left"))
    except Exception as e:
        log.exception("mouse_up error: %s", e)

@socketio.on("scroll")
def handle_scroll(data):
    _log_and_return("scroll", data)
    try:
        dy = int(data.get("dy", 0))
        if dy:
            pyautogui.scroll(dy)
    except Exception as e:
        log.exception("scroll error: %s", e)

@socketio.on("key_down")
def handle_key_down(data):
    _log_and_return("key_down", data)
    try:
        key = data.get("key")
        if key:
            pyautogui.keyDown(key)
    except Exception as e:
        log.exception("key_down error: %s", e)

@socketio.on("key_up")
def handle_key_up(data):
    _log_and_return("key_up", data)
    try:
        key = data.get("key")
        if key:
            pyautogui.keyUp(key)
    except Exception as e:
        log.exception("key_up error: %s", e)

@socketio.on("type_text")
def handle_type_text(data):
    _log_and_return("type_text", data)
    try:
        text = data.get("text", "")
        if text:
            pyautogui.typewrite(str(text))
    except Exception as e:
        log.exception("type_text error: %s", e)

if __name__ == "__main__":
    log.info("\n--- LAN Screen Share + Remote Control (debug) ---")
    log.info("Access token (fixed): %s", TOKEN)
    log.info("Open client: http://<HOST_IP>:%s (client will use the embedded token)", PORT)
    socketio.run(app, host=HOST, port=PORT)
kkkkkkk