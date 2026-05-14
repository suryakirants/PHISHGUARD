# socket_instance.py
from flask_socketio import SocketIO

# Create the socketio instance (no app binding yet)
socketio = SocketIO(cors_allowed_origins="*", async_mode="threading")
