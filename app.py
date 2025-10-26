from flask import Flask, render_template, request, jsonify, session
from flask_socketio import SocketIO, emit
import os
import uuid
import time
from datetime import datetime

# 1. Initialize Flask and SocketIO
# Determine the absolute path for the 'public' folder to ensure templates are found correctly
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_FOLDER = os.path.join(BASE_DIR, 'public')

# Initialize Flask, telling it to look inside 'public' for static assets and templates
app = Flask(__name__, 
            static_folder=PUBLIC_FOLDER, 
            template_folder=PUBLIC_FOLDER)

# IMPORTANT: CHANGE THIS to a complex, hidden string for production!
app.config['SECRET_KEY'] = 'your_new_super_secure_flask_secret_key' 
socketio = SocketIO(app)

# --- Simple In-Memory Authentication (No Database) ---
# Stores {session_id: username} to link session to the user.
USERS = {} 

# --- Authentication Route ---

@app.route('/api/auth/login', methods=['POST'])
def login():
    """
    Handles user login. Since we removed MongoDB, this simply validates
    that a username is provided and assigns a unique session ID.
    """
    data = request.get_json()
    username = data.get('username')
    
    if not username:
        return jsonify({'message': 'Username is required'}), 400

    # 1. Generate a unique session ID (acting as a simple "token")
    session_id = str(uuid.uuid4())
    
    # 2. Store user info in the secure Flask session and in our USERS dictionary
    session['username'] = username
    session['session_id'] = session_id
    USERS[session_id] = username
    
    # 3. Return success message and the username
    return jsonify({'token': session_id, 'username': username, 'message': 'Login successful'})

# --- Main Route to serve the chat page ---

@app.route('/')
def index():
    """Renders the single page chat application from public/index.html."""
    return render_template('index.html')

# --- WebSocket Event Handlers ---

@socketio.on('connect')
def handle_connect():
    """Handles new SocketIO connections."""
    
    # Check if the user is authenticated via the HTTP session cookie
    if 'username' not in session:
        print('Unauthorized connection attempt. Disconnecting.')
        return False # Flask-SocketIO automatically denies connection if False is returned
    
    username = session['username']
    print(f'User connected: {request.sid} (User: {username})')
    
    # Notify everyone else that a user joined
    # include_self=False prevents sending the message back to the sender
    emit('system message', f'{username} has joined the chat.', broadcast=True, include_self=False)
    # Welcome message to the connecting user
    emit('system message', f'Welcome, {username}! Start chatting.')


@socketio.on('chat message')
def handle_message(data):
    """Handles incoming chat messages from the client."""
    
    # Double-check authentication
    if 'username' not in session:
        return 

    username = session['username']
    message_text = data.get('text', '')
    
    if not message_text:
        return # Ignore empty messages

    print(f'[RECV from {username}]: {message_text}') 

    # Prepare the message payload
    full_message = {
        'senderUsername': username,
        'text': message_text,
        'timestamp': datetime.now().strftime("%I:%M:%S %p")
    }
    
    # Emit the message to all connected clients
    emit('chat message', full_message, broadcast=True)
    print(f'[SENT Broadcast]: {full_message["text"]}')


@socketio.on('disconnect')
def handle_disconnect():
    """Handles client disconnections."""
    if 'username' in session:
        username = session['username']
        # Note: Clean up USERS dictionary if necessary, but for simple chat, 
        # relying on the session expiring is often sufficient.
        print(f'User disconnected: {request.sid} (User: {username})')
        # Notify everyone that a user left
        emit('system message', f'{username} left the chat.', broadcast=True, include_self=False)


# 4. Start the server
if __name__ == '__main__':
    print("-" * 50)
    print("Python/Flask Server Initialized.")
    print("Access the application at: http://127.0.0.1:5000")
    print("Run this command in a terminal with your venv activated:")
    print("python app.py")
    print("-" * 50)
    
    # Flask-SocketIO runs on port 5000 by default. Set debug=True for automatic restarts.
    socketio.run(app, debug=True, port=5000)
