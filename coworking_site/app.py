from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
import random
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_course_project'

DB_FILE = 'database.db'

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists(DB_FILE):
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Таблицы
        cur.execute('''CREATE TABLE servers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, ip TEXT NOT NULL, os TEXT)''')
        cur.execute('''CREATE TABLE logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, 
            server_id INTEGER, 
            log_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP, 
            level TEXT NOT NULL, 
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            FOREIGN KEY (server_id) REFERENCES servers (id) ON DELETE CASCADE
        )''')
        cur.execute('''CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, login TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL)''')
        
        # Создаем пользователей
        hashed_admin = generate_password_hash('admin')
        cur.execute("INSERT INTO users (login, password, role) VALUES ('admin', ?, 'Администратор')", (hashed_admin,))
        
        hashed_user = generate_password_hash('user')
        cur.execute("INSERT INTO users (login, password, role) VALUES ('user', ?, 'Оператор')", (hashed_user,))

        # Тестовые серверы
        cur.execute("INSERT INTO servers (name, ip, os) VALUES ('Server-01', '192.168.1.10', 'Ubuntu 22.04')")
        cur.execute("INSERT INTO servers (name, ip, os) VALUES ('Server-02', '192.168.1.11', 'Ubuntu 22.04')")
        
        # Тестовые логи
        logs_data = [
            (1, 'INFO', 'Запуск службы сбора логов', 1), 
            (1, 'ERROR', 'Ошибка подключения к БД', 0),
            (2, 'WARNING', 'Заполнение диска 80%', 0),
            (2, 'INFO', 'Пользователь авторизован', 1)
        ]
        cur.executemany("INSERT INTO logs (server_id, level, message, is_read) VALUES (?, ?, ?, ?)", logs_data)
        
        conn.commit()
        conn.close()

# --- АВТОРИЗАЦИЯ И РЕГИСТРАЦИЯ ---
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        login_input = request.form['login']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE login = ?", (login_input,)).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['role'] = user['role']
            return redirect(url_for('index'))
        else:
            flash('Неверный логин или пароль', 'error')
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        login_input = request.form['login']
        password = request.form['password']
        
        conn = get_db_connection()
        try:
            hashed_pw = generate_password_hash(password)
            conn.execute("INSERT INTO users (login, password, role) VALUES (?, ?, 'Оператор')", (login_input, hashed_pw))
            conn.commit()
            flash('Регистрация успешна! Войдите в систему.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Пользователь с таким логином уже существует', 'error')
        finally:
            conn.close()
            
    return render_template('register.html')

# --- ГЛАВНАЯ (ЖУРНАЛ) ---
@app.route('/index')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    
    total_logs = conn.execute("SELECT COUNT(*) FROM logs").fetchone()[0]
    errors_count = conn.execute("SELECT COUNT(*) FROM logs WHERE level = 'ERROR'").fetchone()[0]
    
    sort_by = request.args.get('sort', 'log_time')
    order = request.args.get('order', 'desc')
    
    allowed_sort = ['id', 'name', 'log_time', 'level', 'is_read']
    if sort_by not in allowed_sort:
        sort_by = 'log_time'
    if order not in ['asc', 'desc']:
        order = 'desc'
        
    query = f'''
        SELECT logs.id, servers.name, logs.log_time, logs.level, logs.message, logs.is_read 
        FROM logs JOIN servers ON logs.server_id = servers.id 
        ORDER BY {sort_by} {order} LIMIT 50
    '''
    logs = conn.execute(query).fetchall()
    conn.close()
    
    return render_template('index.html', logs=logs, total_logs=total_logs, errors_count=errors_count, current_sort=sort_by, current_order=order)

# --- ДЕЙСТВИЯ С ЛОГАМИ ---
@app.route('/delete_log/<int:id>')
def delete_log(id):
    if session.get('role') != 'Администратор':
        flash('Доступ запрещен', 'error')
        return redirect(url_for('index'))
    conn = get_db_connection()
    conn.execute("DELETE FROM logs WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('Запись удалена', 'success')
    return redirect(url_for('index'))

@app.route('/mark_read/<int:id>')
def mark_read(id):
    conn = get_db_connection()
    conn.execute("UPDATE logs SET is_read = 1 WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('index'))

@app.route('/edit_log/<int:id>', methods=['GET', 'POST'])
def edit_log(id):
    if session.get('role') != 'Администратор':
        return redirect(url_for('index'))
    conn = get_db_connection()
    if request.method == 'POST':
        message = request.form['message']
        level = request.form['level']
        conn.execute("UPDATE logs SET message = ?, level = ? WHERE id = ?", (message, level, id))
        conn.commit()
        conn.close()
        flash('Запись обновлена', 'success')
        return redirect(url_for('index'))
    log = conn.execute("SELECT * FROM logs WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template('edit_log.html', log=log)

@app.route('/add_random_log')
def add_random_log():
    if session.get('role') != 'Администратор':
        return redirect(url_for('index'))
    conn = get_db_connection()
    # Берем случайный существующий сервер
    server = conn.execute("SELECT id FROM servers ORDER BY RANDOM() LIMIT 1").fetchone()
    if server:
        server_id = server['id']
        level = random.choice(['INFO', 'WARNING', 'ERROR'])
        message = random.choice(['Потеря связи', 'Очистка кэша', 'Плановое ТО', 'Сбой синхронизации'])
        conn.execute("INSERT INTO logs (server_id, level, message) VALUES (?, ?, ?)", (server_id, level, message))
        conn.commit()
    conn.close()
    return redirect(url_for('index'))

# --- УПРАВЛЕНИЕ СЕРВЕРАМИ (CRUD) ---
@app.route('/servers', methods=['GET', 'POST'])
def servers():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST' and session.get('role') != 'Администратор':
        flash('Ошибка доступа: только Администратор может добавлять серверы!', 'error')
        return redirect(url_for('servers'))
        
    conn = get_db_connection()
    if request.method == 'POST':
        name = request.form['name']
        ip = request.form['ip']
        os_name = request.form['os']
        conn.execute("INSERT INTO servers (name, ip, os) VALUES (?, ?, ?)", (name, ip, os_name))
        conn.commit()
        flash('Сервер успешно добавлен!', 'success')
        
    servers_list = conn.execute("SELECT * FROM servers").fetchall()
    conn.close()
    return render_template('servers.html', servers=servers_list)

@app.route('/delete_server/<int:id>')
def delete_server(id):
    if session.get('role') != 'Администратор':
        flash('Доступ запрещен', 'error')
        return redirect(url_for('servers'))
    conn = get_db_connection()
    conn.execute("DELETE FROM servers WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash('Сервер и все его логи удалены', 'success')
    return redirect(url_for('servers'))

@app.route('/edit_server/<int:id>', methods=['GET', 'POST'])
def edit_server(id):
    if session.get('role') != 'Администратор':
        return redirect(url_for('servers'))
    conn = get_db_connection()
    if request.method == 'POST':
        name = request.form['name']
        ip = request.form['ip']
        os_name = request.form['os']
        conn.execute("UPDATE servers SET name = ?, ip = ?, os = ? WHERE id = ?", (name, ip, os_name, id))
        conn.commit()
        conn.close()
        flash('Данные сервера обновлены', 'success')
        return redirect(url_for('servers'))
    server = conn.execute("SELECT * FROM servers WHERE id = ?", (id,)).fetchone()
    conn.close()
    return render_template('edit_server.html', server=server)

# --- КАЛЬКУЛЯТОР ---
@app.route('/calc', methods=['GET', 'POST'])
def calc():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    result = None
    if request.method == 'POST':
        try:
            servers = int(request.form['servers'])
            logs_per_day = int(request.form['logs_per_day'])
            size_kb = float(request.form['size_kb'])
            days = int(request.form['days'])
            compression = float(request.form['compression'])
            
            total_kb = servers * logs_per_day * size_kb * days
            total_compressed_kb = total_kb * compression
            total_with_reserve = total_compressed_kb * 1.3 # +30% запаса
            result = round(total_with_reserve / 1024 / 1024, 2)
        except ValueError:
            flash('Введите корректные числа', 'error')
    return render_template('calc.html', result=result)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)