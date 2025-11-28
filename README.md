# АЛГОРИТМ ОПРЕДЕЛЕНИЯ ПРОФИЛЯ НАГРУЗКИ

## О проекте

Умный анализатор профилей нагрузки PostgreSQL - интеллектуальная система для автоматического определения профилей нагрузки PostgreSQL и генерации рекомендаций по оптимизации конфигурации.

### Что определяет система:
- **9 профилей нагрузки:** OLTP, OLAP, HTAP, IoT/Telemetry, Queue/Message, Cache/Lookup, Data Warehouse, ETL Processing, Reporting
- **Метрики в реальном времени:** ASH Ratio, DB Time, cache hit ratio, temp usage, WAL volume
- **Автоматическую классификацию** нагрузки с оценкой уверенности
- **Визуализацию метрик** (ASH Ratio, DB Time, операции)
- **Конкретные рекомендации** по настройке PostgreSQL
- **Сравнительный анализ** между разными тестами
- **Готовые конфиги** для postgresql.conf

### Анализирует паттерны нагрузки базы данных и автоматически определяет один из 9 профилей:

| Профиль | Бизнес-кейсы | Характеристики |
|---------|--------------|----------------|
| **OLTP** | Банки, e-commerce | Много коротких транзакций |
| **OLAP** | BI-системы, отчетность | Тяжелые аналитические запросы |
| **HTAP** | Смешанные системы | Баланс OLTP/OLAP |
| **IoT/Telemetry** | IoT устройства | Потоковые вставки |
| **Queue/Message** | Очереди, чаты | Высокая параллельность |
| **Cache/Lookup** | Кэши, справочники | 100% чтение |
| **Data Warehouse** | Хранилища данных | Большие объемы |
| **ETL Processing** | ETL задания | Пакетная обработка |
| **Reporting** | Дашборды, отчеты | Регулярные тяжелые запросы |


### Зпуск проекта вариант 1: Запуск в Docker


Клонируйте репозиторий

git clone <your-repo>
cd postgres_analyzer

Запустите контейнер

docker-compose up --build

В новом терминале подключитесь к контейнеру

docker exec -it postgres-workload-analyzer bash

Запустите программу

python main.py

### Вариант 2: Локальный запуск (с графиками)


Клонируйте репозиторий

git clone <your-repo>
cd postgres_analyzer

Установите зависимости

pip install matplotlib numpy

Запустите программу

python main.py

### Вариант 3: Прямой запуск тестов


Автоматический запуск всех тестов

python main.py

Затем выберите опцию 4 в меню

## Требования

Минимальные требования:
- Python 3.9+
- Docker (опционально, для контейнеризации)
- 4GB RAM
- 2 CPU cores

Зависимости Python:
- matplotlib>=3.5.0
- numpy>=1.21.0


## Архитектура проекта

   postgres_analyzer/
├── main.py                 # Главный запускающий файл
├── database/              # Модуль работы с БД
│   ├── demo_db.py        # Демонстрационная БД
│   └── models.py         # Модели данных
├── workloads/            # Генераторы нагрузки
│   ├── oltp_generator.py
│   ├── olap_generator.py
│   └── mixed_generator.py
├── analysis/             # Аналитика и классификация
│   ├── classifier.py     # Классификатор профилей
│   ├── metrics_calculator.py
│   └── normalizer.py
├── visualization/        # Визуализация результатов
│   └── plotter.py
├── config/              # Конфигурации
│   └── profiles.py      # 9 профилей нагрузки
└── utils/               # Вспомогательные утилиты
    ├── dependencies.py
    └── graceful_killer.py
