import io, time, threading
from flask import Flask, render_template, Response, request, abort
from PIL import Image
import mss
import pyautogui
from flask_socketio import SocketIO

# ---------------- BASIC CONFIG ----------------
pyautogui.FAILSAFE = False

HOST = "0.0.0.0"
PORT = 5000
TOKEN = "harsh"

SETTINGS = {
    "fps": 8,
    "scale": 0.6,
    "quality": 60,
    "mouse_speed": 1.0
}

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
clients = set()

# ---------------- HELPERS ----------------
def check_token(req):
    return (req.args.get("token") or req.headers.get("X-Auth-Token")) == TOKEN

def is_mobile(req):
    ua = (req.headers.get("User-Agent") or "").lower()
    return any(x in ua for x in ["android", "iphone", "ipad", "mobile"])

# ---------------- ROUTES ----------------
@app.route("/")
def index():
    # PC default
    return render_template("index.html", token=TOKEN)

@app.route("/mobile")
def mobile():
    # Force mobile UI
    return render_template("mobile.html", token=TOKEN)

@app.route("/auto")
def auto():
    # 🔥 Auto-detect device
    if is_mobile(request):
        return render_template("mobile.html", token=TOKEN)
    return render_template("index.html", token=TOKEN)

@app.route("/video_feed")
def video_feed():
    if not check_token(request):
        abort(401)
    return Response(mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")

# ---------------- SCREEN CAPTURE ----------------
def mjpeg():
    with mss.mss() as sct:
        mon = sct.monitors[1]
        while True:
            img = sct.grab(mon)
            im = Image.frombytes("RGB", img.size, img.rgb)

            s = SETTINGS["scale"]
            im = im.resize((int(im.width * s), int(im.height * s)))

            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=SETTINGS["quality"])
            yield (
                b"--frame\r\n"
                b"Content-Type:image/jpeg\r\n\r\n" +
                buf.getvalue() +
                b"\r\n"
            )
            time.sleep(1 / max(1, SETTINGS["fps"]))

# ---------------- SOCKET.IO ----------------
@socketio.on("connect")
def connect(auth):
    if (auth or {}).get("token") != TOKEN and request.args.get("token") != TOKEN:
        return False
    clients.add(request.sid)

@socketio.on("disconnect")
def disconnect():
    clients.discard(request.sid)

# ---------------- INPUT EVENTS ----------------
@socketio.on("mouse_move")
def mouse_move(d):
    w, h = pyautogui.size()
    speed = SETTINGS["mouse_speed"]
    x = int(max(0, min(1, d["x"])) * (w - 1))
    y = int(max(0, min(1, d["y"])) * (h - 1))
    cx, cy = pyautogui.position()
    pyautogui.moveTo(
        cx + (x - cx) * speed,
        cy + (y - cy) * speed,
        duration=0
    )

@socketio.on("click")
def click(d):
    pyautogui.click(button=d.get("button", "left"))

@socketio.on("mouse_down")
def mouse_down(d):
    pyautogui.mouseDown(button=d.get("button", "left"))

@socketio.on("mouse_up")
def mouse_up(d):
    pyautogui.mouseUp(button=d.get("button", "left"))

@socketio.on("scroll")
def scroll(d):
    pyautogui.scroll(int(d.get("dy", 0)))

@socketio.on("key_down")
def key_down(d):
    pyautogui.keyDown(d["key"])

@socketio.on("key_up")
def key_up(d):
    pyautogui.keyUp(d["key"])

@socketio.on("type_text")
def type_text(d):
    pyautogui.write(str(d.get("text", "")))

@socketio.on("joystick_move")
def joystick(d):
    dx, dy, i = float(d["dx"]), float(d["dy"]), float(d["intensity"])
    speed = (8 + (i ** 2) * 22) * SETTINGS["mouse_speed"]
    x, y = pyautogui.position()
    pyautogui.moveTo(x + dx * speed, y + dy * speed, duration=0)

@socketio.on("settings")
def update_settings(d):
    SETTINGS["fps"] = int(d.get("fps", SETTINGS["fps"]))
    SETTINGS["quality"] = int(d.get("quality", SETTINGS["quality"]))
    SETTINGS["scale"] = float(d.get("scale", SETTINGS["scale"]))
    SETTINGS["mouse_speed"] = float(d.get("mouse_speed", SETTINGS["mouse_speed"]))

# ---------------- CURSOR SYNC ----------------
def cursor_loop():
    while True:
        x, y = pyautogui.position()
        w, h = pyautogui.size()
        socketio.emit(
            "cursor_pos",
            {"x": x / (w - 1), "y": y / (h - 1)},
            to=list(clients)
        )
        time.sleep(0.03)

# ---------------- MAIN ----------------
if __name__ == "__main__":
    threading.Thread(target=cursor_loop, daemon=True).start()
    socketio.run(app, host=HOST, port=PORT, allow_unsafe_werkzeug=True)
