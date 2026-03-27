#!/usr/bin/env python3
"""LAN Chat - 局域网实时文本消息系统（支持指定目标发送）"""

from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, disconnect
import socket

app = Flask(__name__)
app.config["SECRET_KEY"] = "lan-chat-secret"
socketio = SocketIO(app, cors_allowed_origins="*")

# Track connected clients: {sid: {"hostname": xxx, "name": xxx}}
clients = {}


def get_client_hostname():
    try:
        return request.sid  # use socket id as fallback
    except:
        return "unknown"


@socketio.on("connect")
def on_connect():
    hostname = request.environ.get("HTTP_X_FORWARDED_FOR") or request.remote_addr or "unknown"
    clients[request.sid] = {"hostname": hostname, "name": None}
    broadcast_users()


@socketio.on("disconnect")
def on_disconnect():
    clients.pop(request.sid, None)
    broadcast_users()


@socketio.on("set_name")
def on_set_name(data):
    name = data or "匿名"
    if request.sid in clients:
        old_name = clients[request.sid].get("name") or clients[request.sid].get("hostname")
        clients[request.sid]["name"] = name
        send({"system": True, "text": f"{name} 加入了聊天"}, broadcast=True)
    broadcast_users()


@socketio.on("message")
def on_message(data):
    target = data.get("target")  # None = broadcast
    text = data.get("text", "")
    time = data.get("time", "")
    name = data.get("name", "匿名")
    msg = {"name": name, "text": text, "time": time, "system": False}

    if target:
        # Send to target with private flag
        emit("message", {**msg, "private": True, "for_sid": target}, room=target)
        # Confirm to sender
        emit("message", {**msg, "private": True, "for_name": clients.get(target, {}).get("name") or "匿名"}, room=request.sid)
    else:
        send(msg, broadcast=True)


@socketio.on("file")
def on_file(data):
    target = data.get("target")
    name = data.get("name", "匿名")
    file_data = data.get("file")
    time = data.get("time", "")
    msg = {"name": name, "file": file_data, "time": time, "system": False}

    if target:
        emit("file", {**msg, "private": True, "for_sid": target}, room=target)
        emit("file", {**msg, "private": True, "for_name": clients.get(target, {}).get("name") or "匿名"}, room=request.sid)
    else:
        send(msg, broadcast=True)


@socketio.on("get_users")
def on_get_users():
    emit("users", {"users": get_user_list()})


def get_user_list():
    return [
        {"sid": sid, "name": info.get("name") or info.get("hostname"), "hostname": info.get("hostname", "")}
        for sid, info in clients.items()
    ]


def broadcast_users():
    emit("users", {"users": get_user_list()}, broadcast=True)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)
    print(f"LAN Chat 启动: http://{ip}:5000")
    socketio.run(app, host="0.0.0.0", port=5000, debug=False, allow_unsafe_werkzeug=True)
