import time
import sqlite3
import os

LOG_FILE = 'server.log'
DB_FILE = 'database.db'

last_position = 0

def send_logs():
    global last_position
    
    if not os.path.exists(LOG_FILE):
        return

    with open(LOG_FILE, 'r', encoding='utf-8') as f:
        f.seek(last_position)
        new_lines = f.readlines()
        last_position = f.tell()

        if not new_lines:
            return

        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        server = conn.execute("SELECT id FROM servers LIMIT 1").fetchone()
        server_id = server['id'] if server else 1

        for line in new_lines:
            if not line.strip():
                continue
            try:
                parts = line.strip().split('|')
                if len(parts) == 3:
                    log_time, level, message = parts
                    conn.execute(
                        "INSERT INTO logs (server_id, log_time, level, message) VALUES (?, ?, ?, ?)",
                        (server_id, log_time, level, message)
                    )
                    print(f"[АГЕНТ] Отправлено в БД: {message}")
            except Exception as e:
                print(f"Ошибка: {e}")
        
        conn.commit()
        conn.close()

if __name__ == '__main__':
    print("Агент сбора логов запущен. Следим за server.log...")
    while True:
        send_logs()
        time.sleep(2) # Проверяем файл каждые 2 секунды