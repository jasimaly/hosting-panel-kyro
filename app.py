from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_cors import CORS
import jwt
import os
import json
import shutil
import zipfile
from datetime import datetime, timedelta, timezone
from functools import wraps
import uuid

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'wlxffkyro')
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

CORS(app, supports_credentials=True)

# Configuration
ADMIN_EMAIL = 'bwkyt99@gmail.com'
ADMIN_PASSWORD = 'kyro@123'
JWT_SECRET = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJlbWFpbCI6ImJ3a3l0OTlAZ21haWwuY29tIiwicGFzc3dvcmQiOiJreXJvQDEyMyIsImlhdCI6MTc4NDYyNTc2NSwiZXhwIjoxNzg1MjMwNTY1fQ.chG0rdgD49QybGFECbKo-UYC2GIcxGnydiXYu7s3_0I'

# Mock Servers Data
SERVERS = [
    {
        'id': '1',
        'name': 'Web Server 1',
        'status': 'running',
        'ip': '192.168.1.101',
        'type': 'Apache',
        'uptime': '45d 12h',
        'cpu': '15%',
        'memory': '2.4GB/8GB',
        'disk': '120GB/500GB'
    },
    {
        'id': '2',
        'name': 'Web Server 2',
        'status': 'stopped',
        'ip': '192.168.1.102',
        'type': 'Nginx',
        'uptime': '0d 0h',
        'cpu': '0%',
        'memory': '0GB/8GB',
        'disk': '150GB/500GB'
    },
    {
        'id': '3',
        'name': 'Database Server',
        'status': 'running',
        'ip': '192.168.1.103',
        'type': 'MySQL',
        'uptime': '12d 8h',
        'cpu': '8%',
        'memory': '3.2GB/16GB',
        'disk': '200GB/1TB'
    },
    {
        'id': '4',
        'name': 'App Server',
        'status': 'running',
        'ip': '192.168.1.104',
        'type': 'Node.js',
        'uptime': '3d 4h',
        'cpu': '22%',
        'memory': '1.8GB/8GB',
        'disk': '80GB/250GB'
    },
    {
        'id': '5',
        'name': 'Cache Server',
        'status': 'stopped',
        'ip': '192.168.1.105',
        'type': 'Redis',
        'uptime': '0d 0h',
        'cpu': '0%',
        'memory': '0GB/4GB',
        'disk': '20GB/100GB'
    }
]

# Create uploads directory
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Helper Functions
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        if not token:
            return jsonify({'success': False, 'message': 'Token is missing'}), 401
        try:
            token = token.split(' ')[1]
            data = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
        except Exception as e:
            print(f"Token error: {e}")
            return jsonify({'success': False, 'message': 'Invalid token'}), 401
        return f(*args, **kwargs)
    return decorated

# Routes
@app.route('/')
def index():
    if 'user' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        print(f"Login attempt: {email}")
        
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session['user'] = email
            session.permanent = True
            session.modified = True
            print(f"Session set: {session.get('user')}")
            return redirect(url_for('dashboard'))
        
        return render_template('login.html', error='Invalid credentials')
    
    return render_template('login.html')

@app.route('/api/login', methods=['POST'])
def api_login():
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        print(f"API Login attempt: {email}")
        
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            # Set session
            session['user'] = email
            session.permanent = True
            session.modified = True
            print(f"API Session set: {session.get('user')}")
            
            token = jwt.encode({
                'email': email,
                'exp': datetime.now(timezone.utc) + timedelta(hours=24)
            }, JWT_SECRET)
            
            return jsonify({
                'success': True,
                'token': token,
                'user': {'email': email}
            })
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    except Exception as e:
        print(f"API Login error: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/dashboard')
def dashboard():
    print(f"Dashboard accessed. Session: {session.get('user')}")
    if 'user' not in session:
        print("No user in session, redirecting to login")
        return redirect(url_for('login'))
    return render_template('dashboard.html', servers=SERVERS)

@app.route('/server/<server_id>')
def server_console(server_id):
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('server_console.html', server_id=server_id)

@app.route('/api/servers', methods=['GET'])
@token_required
def get_servers():
    return jsonify(SERVERS)

@app.route('/api/servers/<server_id>', methods=['GET'])
@token_required
def get_server(server_id):
    server = next((s for s in SERVERS if s['id'] == server_id), None)
    if server:
        return jsonify(server)
    return jsonify({'message': 'Server not found'}), 404

@app.route('/api/servers/<server_id>/<action>', methods=['POST'])
@token_required
def server_action(server_id, action):
    server = next((s for s in SERVERS if s['id'] == server_id), None)
    if not server:
        return jsonify({'success': False, 'message': 'Server not found'}), 404
    
    if action in ['start', 'stop', 'restart', 'kill']:
        if action in ['start', 'restart']:
            server['status'] = 'running'
            server['uptime'] = '0d 0h'
        else:
            server['status'] = 'stopped'
        return jsonify({'success': True, 'message': f'Server {action}ed successfully'})
    return jsonify({'success': False, 'message': 'Invalid action'}), 400

@app.route('/api/console/execute', methods=['POST'])
@token_required
def execute_command():
    data = request.json
    command = data.get('command', '')
    server_id = data.get('serverId', '')
    
    # Mock command responses
    output = ''
    if command == 'help':
        output = 'Available commands: ls, pwd, whoami, ps aux, df -h, clear, help, echo, date, status\n'
    elif command.startswith('ls'):
        output = 'file1.txt\nfile2.py\nfolder1/\nconfig.json\nREADME.md\n'
    elif command.startswith('pwd'):
        output = f'/home/user/{server_id or "server"}\n'
    elif command.startswith('whoami'):
        output = 'admin\n'
    elif command.startswith('ps aux'):
        output = 'USER       PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND\nroot         1  0.0  0.1  12345  6789 ?        Ss   Jan01   0:01 /sbin/init\n'
    elif command.startswith('df -h'):
        output = 'Filesystem      Size  Used Avail Use% Mounted on\n/dev/sda1       100G   45G   55G  45% /\n'
    elif command == 'clear':
        output = '\n' * 100
    elif command.startswith('echo'):
        output = command[5:] + '\n'
    elif command.startswith('date'):
        output = datetime.now().strftime('%Y-%m-%d %H:%M:%S') + '\n'
    elif command.startswith('status'):
        output = f'Server {server_id} is running\nUptime: 12h 30m\nCPU: 15%\nMemory: 2.4GB/8GB\n'
    elif command == 'exit':
        output = 'Session terminated\n'
    else:
        output = f"Command '{command}' executed successfully\n"
    
    return jsonify({'output': output, 'error': ''})

@app.route('/api/files/<server_id>', methods=['GET'])
@token_required
def get_files(server_id):
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    if not os.path.exists(server_dir):
        os.makedirs(server_dir)
        return jsonify([])
    
    files = []
    for item in os.listdir(server_dir):
        item_path = os.path.join(server_dir, item)
        stat = os.stat(item_path)
        files.append({
            'name': item,
            'type': 'folder' if os.path.isdir(item_path) else 'file',
            'size': stat.st_size,
            'modified': datetime.fromtimestamp(stat.st_mtime).isoformat()
        })
    return jsonify(files)

@app.route('/api/files/<server_id>/upload', methods=['POST'])
@token_required
def upload_file(server_id):
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    if not os.path.exists(server_dir):
        os.makedirs(server_dir)
    
    file.save(os.path.join(server_dir, file.filename))
    return jsonify({'success': True, 'message': 'File uploaded successfully'})

@app.route('/api/files/<server_id>/folder', methods=['POST'])
@token_required
def create_folder(server_id):
    data = request.json
    folder_name = data.get('folderName')
    if not folder_name:
        return jsonify({'error': 'Folder name required'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    folder_path = os.path.join(server_dir, folder_name)
    os.makedirs(folder_path, exist_ok=True)
    return jsonify({'success': True, 'message': 'Folder created'})

@app.route('/api/files/<server_id>/file', methods=['POST'])
@token_required
def create_file(server_id):
    data = request.json
    file_name = data.get('fileName')
    content = data.get('content', '')
    
    if not file_name:
        return jsonify({'error': 'File name required'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    file_path = os.path.join(server_dir, file_name)
    with open(file_path, 'w') as f:
        f.write(content)
    return jsonify({'success': True, 'message': 'File created'})

@app.route('/api/files/<server_id>/<file_name>', methods=['DELETE'])
@token_required
def delete_file(server_id, file_name):
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    file_path = os.path.join(server_dir, file_name)
    if os.path.exists(file_path):
        if os.path.isdir(file_path):
            shutil.rmtree(file_path)
        else:
            os.remove(file_path)
        return jsonify({'success': True, 'message': 'Deleted successfully'})
    return jsonify({'error': 'File not found'}), 404

@app.route('/api/files/<server_id>/rename', methods=['PUT'])
@token_required
def rename_file(server_id):
    data = request.json
    old_name = data.get('oldName')
    new_name = data.get('newName')
    
    if not old_name or not new_name:
        return jsonify({'error': 'Old and new names required'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    old_path = os.path.join(server_dir, old_name)
    new_path = os.path.join(server_dir, new_name)
    
    if os.path.exists(old_path):
        os.rename(old_path, new_path)
        return jsonify({'success': True, 'message': 'Renamed successfully'})
    return jsonify({'error': 'File not found'}), 404

@app.route('/api/files/<server_id>/copy', methods=['POST'])
@token_required
def copy_file(server_id):
    data = request.json
    source = data.get('source')
    destination = data.get('destination')
    
    if not source or not destination:
        return jsonify({'error': 'Source and destination required'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    src_path = os.path.join(server_dir, source)
    dst_path = os.path.join(server_dir, destination)
    
    if os.path.exists(src_path):
        if os.path.isdir(src_path):
            shutil.copytree(src_path, dst_path)
        else:
            shutil.copy2(src_path, dst_path)
        return jsonify({'success': True, 'message': 'Copied successfully'})
    return jsonify({'error': 'Source not found'}), 404

@app.route('/api/files/<server_id>/unarchive', methods=['POST'])
@token_required
def unarchive_file(server_id):
    data = request.json
    file_name = data.get('fileName')
    
    if not file_name:
        return jsonify({'error': 'File name required'}), 400
    
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    file_path = os.path.join(server_dir, file_name)
    
    if not os.path.exists(file_path) or not file_name.endswith('.zip'):
        return jsonify({'error': 'Invalid zip file'}), 400
    
    extract_dir = os.path.join(server_dir, os.path.splitext(file_name)[0])
    with zipfile.ZipFile(file_path, 'r') as zip_ref:
        zip_ref.extractall(extract_dir)
    
    return jsonify({'success': True, 'message': 'Unarchived successfully'})

@app.route('/api/files/<server_id>/download/<file_name>', methods=['GET'])
@token_required
def download_file(server_id, file_name):
    from flask import send_file
    server_dir = os.path.join(UPLOAD_FOLDER, server_id)
    file_path = os.path.join(server_dir, file_name)
    return send_file(file_path, as_attachment=True)

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
