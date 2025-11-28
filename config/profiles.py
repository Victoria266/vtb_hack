"""
Конфигурации 9 профилей нагрузки PostgreSQL с параметрами
"""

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