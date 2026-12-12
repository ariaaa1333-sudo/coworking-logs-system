import time
import random
import datetime

LOG_FILE = 'server.log'

def generate_log():
    levels = ['INFO', 'INFO', 'WARNING', 'ERROR']
    messages = [
        'Пользователь подключился к Wi-Fi',
        'Скачивание файла завершено',
        'Попытка ввода неверного пароля',
        'Ошибка записи на диск',
        'Плановое обновление системы',
        'Проверка антивируса пройдена'
    ]
    
    level = random.choice(levels)
    message = random.choice(messages)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    log_line = f"{now}|{level}|{message}\n"
    
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(log_line)
    
    print(f"[СЕРВЕР] Записан лог: {log_line.strip()}")

if __name__ == '__main__':
    print("Имитация сервера запущена. Логи пишутся в файл server.log...")
    open(LOG_FILE, 'w', encoding='utf-8').close() # Очищаем файл при старте
    
    while True:
        generate_log()
        time.sleep(3) # Генерируем лог каждые 3 секунды