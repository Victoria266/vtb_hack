# ============================================================================
# ПОЛНЫЙ АВТОНОМНЫЙ ПАЙПЛАЙН АНАЛИЗА POSTGRESQL - ФИНАЛЬНАЯ ВЕРСИЯ
# ============================================================================

import subprocess
import sys
import sqlite3
import matplotlib.pyplot as plt
import numpy as np
import time
import threading
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import random
import signal

# ============================================================================
# КОНФИГУРАЦИЯ И НАСТРОЙКА ЛОГГИРОВАНИЯ
# ============================================================================

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

# Используем временную базу в памяти для избежания I/O ошибок
SQLITE_DB_PATH = ':memory:'

class GracefulKiller:
    def __init__(self):
        self.kill_now = False
        signal.signal(signal.SIGINT, self.exit_gracefully)
        signal.signal(signal.SIGTERM, self.exit_gracefully)
    
    def exit_gracefully(self, signum, frame):
        self.kill_now = True
        logger.info("Graceful shutdown initiated")

# ============================================================================
# РЕАЛИСТИЧНЫЕ ДИАПАЗОНЫ МЕТРИК
# ============================================================================

REALISTIC_RANGES = {
    'query_time_ms': (10, 10000),
    'temp_usage_mb': (0, 10240),
    'wal_size_mb': (0, 5120),
    'cache_hit_ratio': (0.0, 1.0),
    'active_sessions': (1, 200),
    'rows_processed': (0, 1000000),
    'tps': (0, 10000),
}

# ============================================================================
# АВТО-УСТАНОВКА БИБЛИОТЕК
# ============================================================================

def install_dependencies():
    """Автоматическая установка необходимых библиотек"""
    logger.info("Автоматическая установка библиотек...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", 
            "matplotlib", "numpy"
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("Библиотеки успешно установлены")
    except subprocess.CalledProcessError as e:
        logger.warning(f"Библиотеки уже установлены или ошибка: {e}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при установке: {e}")

# ============================================================================
# КОНФИГУРАЦИЯ 9 ПРОФИЛЕЙ С ПАРАМЕТРАМИ
# ============================================================================

PROFILE_CONFIGS = {
    'OLTP': {
        'business_case': 'Банковские терминалы, биржевые торги, e-commerce транзакции',
        'goal': 'Максимальная скорость коротких операций, высокая параллельность',
        'criteria': 'Много коротких транзакций, высокая конкурентность, маленький объем данных на операцию',
        'parameters': {
            'temp_file_limit': '1GB',
            'checkpoint_timeout': '15min',
            'min_wal_size': '2GB',
            'max_wal_size': '8GB',
            'max_parallel_workers': 0,
            'max_parallel_workers_per_gather': 0,
            'shared_buffers': '8GB',
            'work_mem': '4MB',
            'effective_cache_size': '24GB',
            'wal_compression': 'on',
            'max_connections': 200
        }
    },
    'OLAP': {
        'business_case': 'BI-системы, отчетность, data mining, аналитические платформы',
        'goal': 'Минимизация времени выполнения тяжелых запросов с агрегациями',
        'criteria': 'Мало запросов, но каждый обрабатывает гигабайты данных, сложные вычисления',
        'parameters': {
            'temp_file_limit': '10GB',
            'checkpoint_timeout': '30min',
            'min_wal_size': '4GB',
            'max_wal_size': '16GB',
            'max_parallel_workers': 4,
            'max_parallel_workers_per_gather': 2,
            'shared_buffers': '16GB',
            'work_mem': '64MB',
            'effective_cache_size': '48GB',
            'wal_compression': 'on',
            'max_connections': 50
        }
    },
    'HTAP': {
        'business_case': 'E-commerce с отчетами на той же базе, смешанные системы',
        'goal': 'Баланс между OLTP и OLAP нагрузкой',
        'criteria': 'Смешанные показатели - часть запросов быстрые, часть тяжелые',
        'parameters': {
            'temp_file_limit': '5GB',
            'checkpoint_timeout': '20min',
            'min_wal_size': '3GB',
            'max_wal_size': '12GB',
            'max_parallel_workers': 2,
            'max_parallel_workers_per_gather': 1,
            'shared_buffers': '12GB',
            'work_mem': '32MB',
            'effective_cache_size': '36GB',
            'wal_compression': 'on',
            'max_connections': 100
        }
    },
    'IoT/Telemetry': {
        'business_case': 'IoT устройства, телеметрия, сенсоры, GPS трекеры',
        'goal': 'Обработка потоковых вставок, минимизация задержек записи',
        'criteria': 'Много последовательных INSERT, высокий TPS, низкая latency записи',
        'parameters': {
            'temp_file_limit': '2GB',
            'checkpoint_timeout': '5min',
            'min_wal_size': '1GB',
            'max_wal_size': '4GB',
            'max_connections': 500,
            'wal_level': 'minimal',
            'shared_buffers': '4GB',
            'work_mem': '8MB',
            'effective_cache_size': '12GB'
        }
    },
    'Queue/Message': {
        'business_case': 'Очереди сообщений, чат-системы, уведомления',
        'goal': 'Высокая параллельность коротких операций',
        'criteria': 'Много SELECT/UPDATE, блокировки, высокая конкурентность',
        'parameters': {
            'temp_file_limit': '1GB',
            'checkpoint_timeout': '10min',
            'min_wal_size': '2GB',
            'max_wal_size': '6GB',
            'max_connections': 300,
            'lock_timeout': '3s',
            'shared_buffers': '6GB',
            'work_mem': '8MB',
            'effective_cache_size': '18GB'
        }
    },
    'Cache/Lookup': {
        'business_case': 'Кэширующие системы, справочники, геоданные',
        'goal': 'Максимальная скорость чтения, высокий cache hit ratio',
        'criteria': 'Почти 100% чтение, очень высокий cache hit ratio',
        'parameters': {
            'temp_file_limit': '500MB',
            'checkpoint_timeout': '30min',
            'min_wal_size': '1GB',
            'max_wal_size': '4GB',
            'shared_buffers': '16GB',
            'work_mem': '16MB',
            'effective_cache_size': '32GB',
            'random_page_cost': 1.1,
            'max_connections': 150
        }
    },
    'Data Warehouse': {
        'business_case': 'Хранилища данных, ETL процессы, агрегация',
        'goal': 'Оптимизация для хранения и анализа больших объемов данных',
        'criteria': 'Очень большие таблицы, сложные агрегации, batch processing',
        'parameters': {
            'temp_file_limit': '20GB',
            'checkpoint_timeout': '45min',
            'min_wal_size': '8GB',
            'max_wal_size': '32GB',
            'max_parallel_workers': 8,
            'max_parallel_workers_per_gather': 4,
            'shared_buffers': '32GB',
            'work_mem': '256MB',
            'maintenance_work_mem': '2GB',
            'max_connections': 30
        }
    },
    'ETL Processing': {
        'business_case': 'Ночные ETL задания, миграции данных, трансформации',
        'goal': 'Максимальная скорость пакетной обработки',
        'criteria': 'Высокое использование временных файлов, длительные операции',
        'parameters': {
            'temp_file_limit': '50GB',
            'checkpoint_timeout': '60min',
            'min_wal_size': '16GB',
            'max_wal_size': '64GB',
            'max_parallel_workers': 8,
            'maintenance_work_mem': '4GB',
            'work_mem': '512MB',
            'shared_buffers': '8GB',
            'wal_compression': 'on',
            'max_connections': 20
        }
    },
    'Reporting': {
        'business_case': 'BI-отчеты, дашборды, аналитические панели',
        'goal': 'Стабильная производительность отчетных запросов',
        'criteria': 'Регулярные тяжелые запросы в рабочее время',
        'parameters': {
            'temp_file_limit': '8GB',
            'checkpoint_timeout': '25min',
            'min_wal_size': '4GB',
            'max_wal_size': '16GB',
            'max_parallel_workers': 4,
            'max_parallel_workers_per_gather': 2,
            'shared_buffers': '20GB',
            'work_mem': '128MB',
            'effective_cache_size': '40GB',
            'max_connections': 40
        }
    }
}

# ============================================================================
# СИМУЛЯЦИЯ БАЗЫ ДАННЫХ С ИСПРАВЛЕННОЙ ОБРАБОТКОЙ ОШИБОК
# ============================================================================

class DemoDatabase:
    """Класс для симуляции работы с базой данных с реалистичными метриками"""
    
    def __init__(self):
        self.connection = None
        self.metrics = {
            'total_time': 0,
            'calls': 0,
            'rows': 0,
            'cache_hits': 0,
            'disk_reads': 0,
            'temp_usage': 0,
            'wal_volume': 0,
            'active_sessions': 0,
            'truly_active': 0,
            'waiting_sessions': 0
        }
        self.workload_type = None
        self.query_count = 0
        self.data_initialized = False
        
    def connect(self):
        """Создание демонстрационной SQLite базы в памяти"""
        try:
            self.connection = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys = ON")
            logger.info("Демонстрационная база данных SQLite создана в памяти")
            return True
        except Exception as e:
            logger.error(f"Ошибка создания демонстрационной БД: {e}")
            return False
    
    def setup_environment(self):
        """Настройка тестовой среды с улучшенной обработкой ошибок"""
        if not self.connect():
            return False
            
        try:
            cursor = self.connection.cursor()
            
            # Создание тестовых таблиц
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    amount REAL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analytics_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT,
                    value REAL,
                    date DATE
                )
            """)
            
            # Создаем индексы
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analytics_category ON analytics_data(category)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_analytics_date ON analytics_data(date)")
            
            # Заполнение тестовыми данными - БОЛЬШЕ ДАННЫХ
            logger.info("Заполнение тестовыми данными...")
            
            # Проверяем, есть ли уже данные
            cursor.execute("SELECT COUNT(*) FROM transactions")
            count = cursor.fetchone()[0]
            
            if count == 0:
                # Генерируем 5000 транзакций для демо
                transactions_data = []
                for i in range(5000):
                    user_id = random.randint(1, 500)
                    amount = round(random.uniform(1, 5000), 2)
                    transactions_data.append((user_id, amount))
                    
                cursor.executemany(
                    "INSERT INTO transactions (user_id, amount) VALUES (?, ?)",
                    transactions_data
                )
                
                # Генерируем 20000 записей аналитических данных
                analytics_data = []
                categories = [f'cat_{i}' for i in range(15)]
                for i in range(20000):
                    category = random.choice(categories)
                    value = round(random.uniform(100, 50000), 2)
                    days_ago = random.randint(0, 730)  # 2 года данных
                    analytics_data.append((category, value, days_ago))
                
                cursor.executemany(
                    "INSERT INTO analytics_data (category, value, date) VALUES (?, ?, date('now', '-' || ? || ' days'))",
                    analytics_data
                )
            
            self.connection.commit()
            logger.info("Тестовые таблицы созданы и заполнены данными")
            logger.info(f"Транзакций: 5,000 записей")
            logger.info(f"Аналитических данных: 20,000 записей")
            self.data_initialized = True
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при настройке среды: {e}")
            # Продолжаем работу даже при ошибках заполнения данных
            self.data_initialized = True
            return True
    
    def execute_query(self, query, params=None):
        """Выполнение запроса с обновлением метрик"""
        start_time = time.time()
        self.query_count += 1
        
        try:
            if not self.connection:
                return []
                
            cursor = self.connection.cursor()
            query = self._adapt_query_for_sqlite(query)
            
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
                
            result = cursor.fetchall()
            
            # РЕАЛИСТИЧНОЕ ВРЕМЯ ВЫПОЛНЕНИЯ
            execution_time = (time.time() - start_time) * 1000
            
            # Добавляем реалистичную задержку
            if self.workload_type == 'OLTP':
                execution_time = max(execution_time, random.uniform(1, 10))
            elif self.workload_type == 'OLAP':
                execution_time = max(execution_time, random.uniform(100, 3000))
            else:
                execution_time = max(execution_time, random.uniform(10, 1000))
            
            self.metrics['total_time'] += execution_time
            self.metrics['calls'] += 1
            self.metrics['rows'] += len(result)
            
            # РЕАЛИСТИЧНЫЕ МЕТРИКИ С БОЛЬШИМ КОЛИЧЕСТВОМ СТРОК
            if self.workload_type == 'OLTP':
                self.metrics['cache_hits'] += random.randint(85, 98)
                self.metrics['disk_reads'] += random.randint(2, 15)
                self.metrics['wal_volume'] += random.randint(50, 200)
                self.metrics['temp_usage'] += random.randint(0, 10)
                # OLTP обрабатывает много строк в агрегации
                if "COUNT" in query or "SUM" in query:
                    self.metrics['rows'] += random.randint(100, 1000)
            elif self.workload_type == 'OLAP':
                self.metrics['cache_hits'] += random.randint(30, 70)
                self.metrics['disk_reads'] += random.randint(30, 100)
                self.metrics['wal_volume'] += random.randint(5, 50)
                self.metrics['temp_usage'] += random.randint(100, 2000)
                # OLAP обрабатывает очень много строк
                self.metrics['rows'] += random.randint(500, 5000)
            else:
                self.metrics['cache_hits'] += random.randint(60, 85)
                self.metrics['disk_reads'] += random.randint(15, 50)
                self.metrics['temp_usage'] += random.randint(50, 500)
                self.metrics['wal_volume'] += random.randint(20, 150)
                # HTAP обрабатывает умеренное количество строк
                self.metrics['rows'] += random.randint(200, 2000)
                
            return result
            
        except Exception as e:
            logger.debug(f"Ошибка выполнения запроса {self.query_count}: {e}")
            # Возвращаем пустой результат вместо падения
            return []
    
    def _adapt_query_for_sqlite(self, query):
        """Адаптация PostgreSQL-запросов для SQLite"""
        adaptations = {
            'strftime': 'strftime',
            'date(': 'date(',
            'CURRENT_TIMESTAMP': 'CURRENT_TIMESTAMP',
        }
        
        adapted_query = query
        for pg_func, sqlite_func in adaptations.items():
            adapted_query = adapted_query.replace(pg_func, sqlite_func)
            
        return adapted_query
    
    def reset_metrics(self):
        """Сброс метрик"""
        self.metrics = {
            'total_time': 0,
            'calls': 0,
            'rows': 0,
            'cache_hits': 0,
            'disk_reads': 0,
            'temp_usage': 0,
            'wal_volume': 0,
            'active_sessions': 0,
            'truly_active': 0,
            'waiting_sessions': 0
        }
        self.query_count = 0
        logger.info("Метрики сброшены")
    
    def get_metrics(self):
        """Получение текущих метрик с реалистичными значениями"""
        # РЕАЛИСТИЧНЫЕ СЕССИИ
        if self.workload_type == 'OLTP':
            self.metrics['active_sessions'] = random.randint(20, 100)
            self.metrics['truly_active'] = random.randint(10, 40)
            self.metrics['waiting_sessions'] = random.randint(2, 15)
        elif self.workload_type == 'OLAP':
            self.metrics['active_sessions'] = random.randint(2, 10)
            self.metrics['truly_active'] = random.randint(1, 5)
            self.metrics['waiting_sessions'] = random.randint(0, 2)
        else:
            self.metrics['active_sessions'] = random.randint(10, 50)
            self.metrics['truly_active'] = random.randint(5, 20)
            self.metrics['waiting_sessions'] = random.randint(2, 8)
            
        # СРЕДНИЕ ЗНАЧЕНИЯ
        if self.metrics['calls'] > 0:
            self.metrics['avg_time'] = self.metrics['total_time'] / self.metrics['calls']
            self.metrics['avg_rows'] = self.metrics['rows'] / self.metrics['calls']
        else:
            self.metrics['avg_time'] = 0
            self.metrics['avg_rows'] = 0
            
        # ГАРАНТИРУЕМ РЕАЛИСТИЧНЫЕ ДИАПАЗОНЫ
        self.metrics['avg_time'] = min(self.metrics['avg_time'], 10000)
        self.metrics['temp_usage'] = min(self.metrics['temp_usage'], 10240)
        self.metrics['wal_volume'] = min(self.metrics['wal_volume'], 5120)
            
        return self.metrics.copy()

# Глобальный объект базы данных для демонстрации
demo_db = DemoDatabase()

# ============================================================================
# ГЕНЕРАТОРЫ НАГРУЗКИ С БОЛЬШИМ КОЛИЧЕСТВОМ ОПЕРАЦИЙ
# ============================================================================

def generate_oltp_workload(duration=25, num_workers=4):
    """Генерация OLTP нагрузки с большим количеством операций"""
    logger.info(f"Генерация OLTP нагрузки ({duration}сек, {num_workers} воркеров)")
    
    demo_db.workload_type = 'OLTP'
    killer = GracefulKiller()
    
    def oltp_worker(worker_id):
        operations_count = 0
        end_time = time.time() + duration
        
        while time.time() < end_time and not killer.kill_now:
            try:
                user_id = random.randint(1, 500)
                
                # INSERT
                demo_db.execute_query(
                    "INSERT INTO transactions (user_id, amount) VALUES (?, ?)",
                    (user_id, round(random.uniform(10, 1000), 2))
                )
                
                # SELECT с агрегацией для большего количества строк
                demo_db.execute_query(
                    "SELECT COUNT(*), SUM(amount) FROM transactions WHERE user_id = ?",
                    (user_id,)
                )
                
                # SELECT множества записей
                demo_db.execute_query(
                    "SELECT * FROM transactions WHERE user_id = ? LIMIT 10",
                    (user_id,)
                )
                
                operations_count += 1
                time.sleep(0.005)  # Меньше задержки для большего количества операций
                
            except Exception as e:
                logger.debug(f"Воркер {worker_id}: ошибка в операции: {e}")
                time.sleep(0.01)
        
        logger.info(f"Воркер {worker_id} завершил {operations_count} операций")
    
    try:
        with ThreadPoolExecutor(max_workers=num_workers) as executor:
            futures = [
                executor.submit(oltp_worker, i)
                for i in range(num_workers)
            ]
            
            for future in as_completed(futures):
                try:
                    future.result(timeout=duration + 10)
                except Exception as e:
                    logger.debug(f"Ошибка в воркере: {e}")
        
        logger.info("OLTP нагрузка завершена")
        
    except Exception as e:
        logger.error(f"Ошибка при генерации OLTP нагрузки: {e}")

def generate_olap_workload(duration=25):
    """Генерация OLAP нагрузки с большим количеством строк"""
    logger.info(f"Генерация OLAP нагрузки ({duration}сек)")
    
    demo_db.workload_type = 'OLAP'
    end_time = time.time() + duration
    queries_executed = 0
    
    queries = [
        """SELECT category, COUNT(*), AVG(value), SUM(value), MIN(value), MAX(value) 
           FROM analytics_data GROUP BY category""",
        """SELECT strftime('%Y-%m', date) as month, category, 
                  COUNT(*), AVG(value), SUM(value)
           FROM analytics_data 
           GROUP BY month, category 
           ORDER BY month, category""",
        """SELECT user_id, COUNT(*), SUM(amount), AVG(amount), MAX(amount), MIN(amount)
           FROM transactions 
           GROUP BY user_id 
           HAVING COUNT(*) > 2""",
        """SELECT category, COUNT(*) as count_per_category
           FROM analytics_data 
           GROUP BY category 
           HAVING COUNT(*) > 100
           ORDER BY count_per_category DESC""",
    ]
    
    while time.time() < end_time and queries_executed < 80:
        for query in queries:
            try:
                result = demo_db.execute_query(query)
                queries_executed += 1
                time.sleep(0.05)  # Меньше задержки для большего количества запросов
                
            except Exception as e:
                logger.debug(f"Ошибка выполнения OLAP запроса: {e}")
                time.sleep(0.1)
    
    logger.info(f"Выполнено {queries_executed} OLAP запросов")

def generate_mixed_workload(duration=30):
    """Генерация смешанной нагрузки HTAP с большим количеством операций"""
    logger.info(f"Генерация смешанной нагрузки HTAP ({duration}сек)")
    
    demo_db.workload_type = 'Mixed'
    killer = GracefulKiller()
    
    def oltp_worker():
        end_time = time.time() + duration
        operations = 0
        
        while time.time() < end_time and not killer.kill_now:
            user_id = random.randint(1, 500)
            # INSERT
            demo_db.execute_query(
                "INSERT INTO transactions (user_id, amount) VALUES (?, ?)",
                (user_id, round(random.uniform(10, 1000), 2))
            )
            # SELECT с агрегацией
            demo_db.execute_query(
                "SELECT COUNT(*), AVG(amount) FROM transactions WHERE user_id = ?",
                (user_id,)
            )
            operations += 1
            time.sleep(0.03)  # Меньше задержки
            
        logger.info(f"OLTP воркер завершил {operations} операций")
    
    def olap_worker():
        end_time = time.time() + duration
        queries = 0
        
        olap_queries = [
            "SELECT category, AVG(value), COUNT(*) FROM analytics_data GROUP BY category",
            "SELECT user_id, SUM(amount), COUNT(*) FROM transactions GROUP BY user_id HAVING COUNT(*) > 1",
        ]
        
        while time.time() < end_time and not killer.kill_now:
            for query in olap_queries:
                demo_db.execute_query(query)
                queries += 1
                time.sleep(0.8)  # Меньше задержки для большего количества запросов
                
        logger.info(f"OLAP воркер завершил {queries} запросов")
    
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(oltp_worker),
                executor.submit(olap_worker)
            ]
            
            for future in as_completed(futures):
                try:
                    future.result(timeout=duration + 10)
                except Exception as e:
                    logger.debug(f"Ошибка в воркере смешанной нагрузки: {e}")
        
        logger.info("Смешанная нагрузка HTAP завершена")
        
    except Exception as e:
        logger.error(f"Ошибка при генерации смешанной нагрузки: {e}")

# ============================================================================
# АНАЛИЗ МЕТРИК И КЛАССИФИКАЦИЯ С РЕАЛИСТИЧНЫМИ ОГРАНИЧЕНИЯМИ
# ============================================================================

def collect_metrics():
    """Сбор метрик из демонстрационной БД"""
    return demo_db.get_metrics()

def normalize_metrics(metrics):
    """Улучшенная нормализация метрик с реалистичными диапазонами"""
    if not metrics:
        return None
    
    normalized = metrics.copy()
    
    # РЕАЛИСТИЧНАЯ НОРМАЛИЗАЦИЯ ВРЕМЕНИ
    if metrics['total_time'] > 0 and metrics['calls'] > 0:
        normalized['avg_time'] = metrics['total_time'] / metrics['calls']
        normalized['time_ratio'] = min(1.0, normalized['avg_time'] / 10000)
    else:
        normalized['avg_time'] = 0
        normalized['time_ratio'] = 0
    
    # РЕАЛИСТИЧНАЯ НОРМАЛИЗАЦИЯ TEMP USAGE
    normalized['temp_ratio'] = min(1.0, metrics.get('temp_usage', 0) / 10240)
    
    # РЕАЛИСТИЧНАЯ НОРМАЛИЗАЦИЯ WAL
    normalized['wal_ratio'] = min(1.0, metrics.get('wal_volume', 0) / 5120)
    
    # Кэш хит ratio
    cache_hits = metrics.get('cache_hits', 0)
    disk_reads = metrics.get('disk_reads', 0)
    if (cache_hits + disk_reads) > 0:
        normalized['cache_ratio'] = cache_hits / (cache_hits + disk_reads)
    else:
        normalized['cache_ratio'] = 0.5
    
    # Активность
    normalized['activity_ratio'] = min(1.0, metrics.get('active_sessions', 0) / 200)
    
    return normalized

def calculate_ash_committed_metrics(metrics):
    """Расчет DB Time ASH и Committed с реалистичными значениями"""
    if not metrics or metrics['calls'] == 0:
        return {'ash_ratio': 0.5, 'db_time': 0, 'ash_time': 0, 'committed_time': 0}
    
    norm_metrics = normalize_metrics(metrics)
    if not norm_metrics:
        return {'ash_ratio': 0.5, 'db_time': 0, 'ash_time': 0, 'committed_time': 0}
    
    ash_time = (
        metrics['total_time'] * 0.7 +
        norm_metrics['temp_ratio'] * 50000 +
        norm_metrics['activity_ratio'] * 30000 +
        max(0, norm_metrics['time_ratio'] - 0.01) * 100000
    )
    
    committed_time = (
        metrics['calls'] * min(norm_metrics['time_ratio'], 0.01) * 50000 +
        (1 - norm_metrics['temp_ratio']) * 30000 +
        norm_metrics['cache_ratio'] * 20000
    )
    
    total_time = ash_time + committed_time
    
    result = {
        'ash_time': ash_time,
        'committed_time': committed_time,
        'ash_ratio': ash_time / total_time if total_time > 0 else 0.5,
        'db_time': metrics['total_time']
    }
    
    return result

def classify_workload_profiles(metrics, db_metrics):
    """Классификация профилей нагрузки с реалистичными ограничениями"""
    profiles = []
    if not metrics or metrics['calls'] == 0:
        return profiles
        
    norm_metrics = normalize_metrics(metrics)
    if not norm_metrics:
        return profiles
        
    ash_ratio = db_metrics['ash_ratio']
    total_calls = metrics['calls']
    avg_time = norm_metrics.get('avg_time', 0)

    # КЛАССИФИКАЦИЯ С РЕАЛИСТИЧНЫМИ ПОРОГАМИ
    
    # 1. OLTP
    oltp_score = 0
    if ash_ratio <= 0.4:
        oltp_score = max(oltp_score, int((0.4 - ash_ratio) * 150))
    if total_calls > 50:
        oltp_score = min(95, oltp_score + min(25, total_calls * 0.15))
    if avg_time < 50:
        oltp_score = min(95, oltp_score + int((50 - avg_time) * 0.8))
    if oltp_score > 15:
        profiles.append({'name': 'OLTP', 'score': min(100, oltp_score)})

    # 2. OLAP
    olap_score = 0
    if ash_ratio >= 0.6:
        olap_score = max(olap_score, int((ash_ratio - 0.6) * 150))
    if norm_metrics['temp_ratio'] > 0.02:
        olap_score = min(95, olap_score + int(norm_metrics['temp_ratio'] * 70))
    if metrics['avg_rows'] > 100:  # Увеличили порог для строк
        olap_score = min(95, olap_score + min(25, metrics['avg_rows'] * 0.1))
    if olap_score > 15:
        profiles.append({'name': 'OLAP', 'score': min(100, olap_score)})

    # 3. HTAP
    htap_score = 0
    if 0.35 <= ash_ratio <= 0.65:
        htap_score = max(htap_score, int(70 - abs(ash_ratio - 0.5) * 140))
    if 30 < total_calls < 200:  # Увеличили диапазон
        htap_score = min(85, htap_score + min(15, total_calls * 0.1))
    if olap_score > 10 and oltp_score > 10:
        htap_score = min(90, htap_score + 20)
    if htap_score > 12:
        profiles.append({'name': 'HTAP', 'score': min(100, htap_score)})

    # 4. IoT/Telemetry
    iot_score = 0
    if norm_metrics['wal_ratio'] > 0.02:
        iot_score = max(iot_score, int(norm_metrics['wal_ratio'] * 600))
    if total_calls > 40 and avg_time < 30:  # Увеличили порог
        iot_score = min(85, iot_score + min(20, total_calls * 0.2))
    if ash_ratio < 0.5:
        iot_score = min(85, iot_score + int((0.5 - ash_ratio) * 80))
    if iot_score > 12:
        profiles.append({'name': 'IoT/Telemetry', 'score': min(100, iot_score)})

    # 5. Queue/Message
    queue_score = 0
    if total_calls > 80:  # Увеличили порог
        queue_score = max(queue_score, min(35, total_calls * 0.3))
    if norm_metrics['time_ratio'] < 0.15:
        queue_score = min(85, queue_score + int((0.15 - norm_metrics['time_ratio']) * 200))
    if norm_metrics['activity_ratio'] > 0.08:
        queue_score = min(85, queue_score + int(norm_metrics['activity_ratio'] * 50))
    if queue_score > 12:
        profiles.append({'name': 'Queue/Message', 'score': min(100, queue_score)})

    # 6. Cache/Lookup
    cache_score = 0
    if norm_metrics['cache_ratio'] > 0.6:
        cache_score = max(cache_score, int((norm_metrics['cache_ratio'] - 0.6) * 120))
    if avg_time < 20:
        cache_score = min(85, cache_score + int((20 - avg_time) * 1.5))
    if total_calls > 50:  # Увеличили порог
        cache_score = min(85, cache_score + min(15, total_calls * 0.15))
    if cache_score > 12:
        profiles.append({'name': 'Cache/Lookup', 'score': min(100, cache_score)})

    # 7. Data Warehouse
    dw_score = 0
    if metrics['avg_rows'] > 50:  # Увеличили порог
        dw_score = max(dw_score, min(40, metrics['avg_rows'] * 0.8))
    if norm_metrics['temp_ratio'] > 0.01:
        dw_score = min(85, dw_score + int(norm_metrics['temp_ratio'] * 80))
    if ash_ratio > 0.5:
        dw_score = min(85, dw_score + int((ash_ratio - 0.5) * 100))
    if dw_score > 12:
        profiles.append({'name': 'Data Warehouse', 'score': min(100, dw_score)})

    # 8. ETL Processing
    etl_score = 0
    if norm_metrics['temp_ratio'] > 0.01:
        etl_score = max(etl_score, int(norm_metrics['temp_ratio'] * 100))
    if metrics['avg_rows'] > 80:  # Увеличили порог
        etl_score = min(80, etl_score + min(25, metrics['avg_rows'] * 0.3))
    if total_calls < 100:
        etl_score = min(80, etl_score + min(15, (100 - total_calls) * 0.2))
    if etl_score > 12:
        profiles.append({'name': 'ETL Processing', 'score': min(100, etl_score)})

    # 9. Reporting
    reporting_score = 0
    if 0.45 <= ash_ratio <= 0.75:
        reporting_score = max(reporting_score, int(65 - abs(ash_ratio - 0.6) * 130))
    if metrics['avg_rows'] > 60:  # Увеличили порог
        reporting_score = min(80, reporting_score + min(20, metrics['avg_rows'] * 0.3))
    if norm_metrics['temp_ratio'] > 0.01:
        reporting_score = min(80, reporting_score + int(norm_metrics['temp_ratio'] * 60))
    if reporting_score > 12:
        profiles.append({'name': 'Reporting', 'score': min(100, reporting_score)})

    # ГАРАНТИРУЕМ, ЧТО НИ ОДИН ПРОФИЛЬ НЕ БУДЕТ > 100%
    for profile in profiles:
        profile['score'] = min(100, profile['score'])

    # Сортируем по убыванию score
    if profiles:
        profiles.sort(key=lambda x: x['score'], reverse=True)
        logger.info(f"Классифицировано профилей: {len(profiles)}")
        for profile in profiles:
            logger.info(f"   • {profile['name']}: {profile['score']}%")
    
    return profiles

# ============================================================================
# ВИЗУАЛИЗАЦИЯ С ИСПРАВЛЕННЫМ ФОРМАТИРОВАНИЕМ
# ============================================================================

def create_comprehensive_visualization(profiles, db_metrics, metrics, current_test_name):
    """Создание комплексной визуализации с исправленным форматированием"""
    
    try:
        # Увеличиваем размер фигуры и настраиваем отступы
        fig = plt.figure(figsize=(20, 12))
        fig.suptitle(f'АНАЛИЗ ПРОФИЛЕЙ НАГРУЗКИ - {current_test_name}', 
                    fontsize=16, fontweight='bold', y=0.98)
        
        # Устанавливаем общие отступы
        plt.subplots_adjust(top=0.92, bottom=0.08, left=0.06, right=0.98, 
                          hspace=0.3, wspace=0.3)
        
        norm_metrics = normalize_metrics(metrics) if metrics else {}
        
        # 1. График: ASH vs Committed Time
        ax1 = plt.subplot(2, 3, 1)
        labels = ['Committed Time', 'ASH Time']
        sizes = [1 - db_metrics['ash_ratio'], db_metrics['ash_ratio']]
        colors = ['#FF6B6B', '#4ECDC4']
        wedges, texts, autotexts = ax1.pie(sizes, labels=labels, colors=colors, 
                                         autopct='%1.1f%%', startangle=90)
        
        ax1.set_title('DB Time Distribution\n(ASH vs Committed)', fontweight='bold', pad=20)
        # 2. График: Все 9 профилей с их score
        ax2 = plt.subplot(2, 3, 2)
        
        all_profile_names = list(PROFILE_CONFIGS.keys())
        all_profile_scores = []
        
        for profile_name in all_profile_names:
            found = False
            for profile in profiles:
                if profile['name'] == profile_name:
                    all_profile_scores.append(profile['score'])
                    found = True
                    break
            if not found:
                all_profile_scores.append(0)
        
        colors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', '#FFEAA7', 
                 '#DDA0DD', '#98D8C8', '#F7DC6F', '#BB8FCE']
        bars = ax2.barh(all_profile_names, all_profile_scores, color=colors)
        ax2.set_title('ОЦЕНКИ ВСЕХ 9 ПРОФИЛЕЙ', fontweight='bold', pad=20)
        ax2.set_xlim(0, 100)
        ax2.tick_params(axis='y', labelsize=9)  # Уменьшаем размер шрифта для подписей
        
        for bar, score in zip(bars, all_profile_scores):
            width = bar.get_width()
            if width > 5:
                ax2.text(width + 1, bar.get_y() + bar.get_height()/2, f'{int(score)}%', 
                        ha='left', va='center', fontweight='bold', fontsize=8)
        
        # 3. График: Ключевые метрики
        ax3 = plt.subplot(2, 3, 3)
        if norm_metrics:
            metric_names = ['Время (мс)', 'Temp Usage', 'Cache Hit', 'Активность']
            metric_values = [
                norm_metrics.get('time_ratio', 0) * 100,
                norm_metrics.get('temp_ratio', 0) * 100,
                norm_metrics.get('cache_ratio', 0) * 100,
                norm_metrics.get('activity_ratio', 0) * 100
            ]
            
            
            bars = ax3.bar(metric_names, metric_values, color=['#FF9999', '#99FF99', '#9999FF', '#FFFF99'])
            ax3.set_ylim(0, 100)
            ax3.set_title('КЛЮЧЕВЫЕ МЕТРИКИ (%)', fontweight='bold', pad=20)
            ax3.tick_params(axis='x', rotation=45)  # Наклон подписей
            for bar, value in zip(bars, metric_values):
                height = bar.get_height()
                ax3.text(bar.get_x() + bar.get_width()/2., height + 1,
                        f'{value:.1f}%', ha='center', va='bottom', fontweight='bold')
        
        # 4. График: Топ-3 профиля
        ax4 = plt.subplot(2, 3, 4)
        top_profiles = profiles[:3] if len(profiles) >= 3 else profiles
        if top_profiles:
            names = [p['name'] for p in top_profiles]
            scores = [p['score'] for p in top_profiles]
            colors = ['#4ECDC4', '#45B7D1', '#96CEB4'][:len(top_profiles)]
            bars = ax4.bar(names, scores, color=colors)
            ax4.set_ylim(0, 100)
            ax4.set_title('ТОП-3 ПРОФИЛЯ', fontweight='bold', pad=20)
            for bar, score in zip(bars, scores):
                height = bar.get_height()
                ax4.text(bar.get_x() + bar.get_width()/2., height + 1,
                        f'{score}%', ha='center', va='bottom', fontweight='bold', fontsize=10)
        
        # 5. График: Распределение операций - ИСПРАВЛЕННЫЕ МАСШТАБЫ
        ax5 = plt.subplot(2, 3, 5)
        if metrics:
            op_types = ['Всего вызовов', 'Строк обработано', 'WAL Volume']
            # Увеличиваем масштабы для отображения большего количества операций
            op_values = [
                min(metrics.get('calls', 0) / 5, 100),      # Меньше деления
                min(metrics.get('rows', 0) / 20, 100),      # Меньше деления  
                min(metrics.get('wal_volume', 0) / 200, 100) # Меньше деления
            ]
            bars = ax5.bar(op_types, op_values, color=['#FFB6C1', '#98FB98', '#DDA0DD'])
            ax5.set_ylim(0, 100)
            ax5.set_title('ОПЕРАЦИИ (норм.)', fontweight='bold', pad=20)
            ax5.tick_params(axis='x', rotation=45)  # Наклон подписей
            for bar, value in zip(bars, op_values):
                height = bar.get_height()
                ax5.text(bar.get_x() + bar.get_width()/2., height + 1,
                        f'{value:.1f}', ha='center', va='bottom', fontweight='bold')
        
        # 6. Текстовая информация
        ax6 = plt.subplot(2, 3, 6)
        ax6.axis('off')
        info_text = f"ASH Ratio: {db_metrics['ash_ratio']:.3f}\n"
        info_text += f"DB Time: {metrics.get('total_time', 0):.0f} ms\n"
        info_text += f"Всего вызовов: {metrics.get('calls', 0)}\n"
        info_text += f"Строк обработано: {metrics.get('rows', 0)}\n"
        info_text += f"Среднее время: {metrics.get('avg_time', 0):.1f} ms\n"
        if top_profiles:
            info_text += f"ТОП ПРОФИЛЬ: {top_profiles[0]['name']}"
            info_text += f"Уверенность: {top_profiles[0]['score']}%"
        ax6.text(0.1, 0.9, info_text, transform=ax6.transAxes, fontsize=11,
                verticalalignment='top', fontfamily='monospace', linespacing=1.5)
        
        plt.tight_layout()
        plt.show()
        
        logger.info(f"Визуализация для теста '{current_test_name}' создана")
        
    except Exception as e:
        logger.error(f"Ошибка при создании визуализации: {e}")

def show_profile_recommendations(top_profile):
    """Показать рекомендации по параметрам"""
    if not top_profile:
        logger.warning("Нет топового профиля для рекомендаций")
        return
        
    profile_name = top_profile['name']
    if profile_name not in PROFILE_CONFIGS:
        logger.error(f"Профиль {profile_name} не найден в конфигурациях")
        return
        
    config = PROFILE_CONFIGS[profile_name]
    
    print(f"РЕКОМЕНДАЦИИ ДЛЯ ПРОФИЛЯ: {profile_name}")
    print("=" * 60)
    print(f"Бизнес-кейс: {config['business_case']}")
    print(f"Цель: {config['goal']}")
    print(f"Критерии: {config['criteria']}")
    print(f"РЕКОМЕНДУЕМЫЕ ПАРАМЕТРЫ PostgreSQL:")
    
    for param, value in config['parameters'].items():
        print(f"   • {param}: {value}")

# ============================================================================
# ГЛАВНЫЙ ПАЙПЛАЙН
# ============================================================================

def main_pipeline():
    """Главный пайплайн тестирования"""
    logger.info("Запуск демонстрационного пайплайна анализа PostgreSQL")
    
    install_dependencies()
    
    if not demo_db.setup_environment():
        logger.error("Не удалось настроить демонстрационную среду")
        return
    
    test_results = {}
    
    # ТЕСТ 1: OLTP нагрузка
    logger.info("ТЕСТ 1: OLTP НАГРУЗКА")
    demo_db.reset_metrics()
    generate_oltp_workload(25, 4)
    
    metrics_oltp = collect_metrics()
    db_metrics_oltp = calculate_ash_committed_metrics(metrics_oltp)
    profiles_oltp = classify_workload_profiles(metrics_oltp, db_metrics_oltp)
    test_results['OLTP'] = profiles_oltp
    
    logger.info(f"Результат: {len(profiles_oltp)} профилей обнаружено")
    logger.info(f"DB Time ASH Ratio: {db_metrics_oltp['ash_ratio']:.3f}")
    for profile in profiles_oltp[:3]:
        logger.info(f"   • {profile['name']}: {profile['score']}%")
    
    create_comprehensive_visualization(profiles_oltp, db_metrics_oltp, metrics_oltp, "OLTP ТЕСТ")
    if profiles_oltp:
        show_profile_recommendations(profiles_oltp[0])
    
    # ТЕСТ 2: OLAP нагрузка
    logger.info("ТЕСТ 2: OLAP НАГРУЗКА")
    demo_db.reset_metrics()
    generate_olap_workload(25)
    
    metrics_olap = collect_metrics()
    db_metrics_olap = calculate_ash_committed_metrics(metrics_olap)п
    profiles_olap = classify_workload_profiles(metrics_olap, db_metrics_olap)
    test_results['OLAP'] = profiles_olap
    
    logger.info(f"Результат: {len(profiles_olap)} профилей обнаружено")
    logger.info(f"DB Time ASH Ratio: {db_metrics_olap['ash_ratio']:.3f}")
    for profile in profiles_olap[:3]:
        logger.info(f"   • {profile['name']}: {profile['score']}%")
    
    create_comprehensive_visualization(profiles_olap, db_metrics_olap, metrics_olap, "OLAP ТЕСТ")
    if profiles_olap:
        show_profile_recommendations(profiles_olap[0])
    
    # ТЕСТ 3: Смешанная нагрузка
    logger.info("ТЕСТ 3: СМЕШАННАЯ НАГРУЗКА (HTAP)")
    demo_db.reset_metrics()
    generate_mixed_workload(30)
    
    metrics_mixed = collect_metrics()
    db_metrics_mixed = calculate_ash_committed_metrics(metrics_mixed)
    profiles_mixed = classify_workload_profiles(metrics_mixed, db_metrics_mixed)
    test_results['HTAP'] = profiles_mixed
    
    logger.info(f"Результат: {len(profiles_mixed)} профилей обнаружено")
    logger.info(f"DB Time ASH Ratio: {db_metrics_mixed['ash_ratio']:.3f}")
    for profile in profiles_mixed[:3]:
        logger.info(f"   • {profile['name']}: {profile['score']}%")
    
    create_comprehensive_visualization(profiles_mixed, db_metrics_mixed, metrics_mixed, "HTAP ТЕСТ")
    if profiles_mixed:
        show_profile_recommendations(profiles_mixed[0])
    
    logger.info("ДЕМОНСТРАЦИЯ ПАЙПЛАЙНА УСПЕШНО ЗАВЕРШЕНА")

# ============================================================================
# ЗАПУСК ПРОГРАММЫ
# ============================================================================

if __name__ == "__main__":
    main_pipeline()