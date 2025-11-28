#!/usr/bin/env python3
"""
Главный запускающий файл PostgreSQL Workload Analyzer
"""

import logging
from database.demo_db import demo_db
from utils.dependencies import install_dependencies
from workloads.oltp_generator import generate_oltp_workload
from workloads.olap_generator import generate_olap_workload
from workloads.mixed_generator import generate_mixed_workload
from analysis.metrics_calculator import collect_metrics, calculate_ash_committed_metrics
from analysis.classifier import classify_workload_profiles
from visualization.plotter import create_comprehensive_visualization, show_profile_recommendations




# Добавьте в начало main.py после импортов
test_results = {}  # Глобальная переменная для хранения результатов

def show_comparative_analysis(test_results):
    """Показать сравнительный анализ всех тестов"""
    if not test_results:
        print("Сначала запустите тесты (опция 4)")
        return
    
    print("\n" + "="*70)
    print("СРАВНИТЕЛЬНЫЙ АНАЛИЗ ВСЕХ ТЕСТОВ")
    print("="*70)
    
    for test_name, profiles in test_results.items():
        print(f"\n{test_name}:")
        if profiles:
            top_profile = profiles[0]
            print(f"   Основной профиль: {top_profile['name']} ({top_profile['score']}%)")
            if len(profiles) > 1:
                others = ", ".join([f"{p['name']} ({p['score']}%)" for p in profiles[1:3]])
                print(f"   Другие кандидаты: {others}")
        else:
            print("   Профили не обнаружены")
    
    print("\nВЫВОДЫ:")
    print("   • OLTP: Много коротких транзакций, низкий ASH ratio")
    print("   • OLAP: Мало тяжелых запросов, высокий ASH ratio") 
    print("   • HTAP: Сбалансированная нагрузка")
    print("="*70)

def run_all_tests():
    """Запуск всех тестов последовательно"""
    global test_results  # Используем глобальную переменную
    test_results = {}  # Сбрасываем результаты
    
    tests = [
        ("OLTP", 20),
        ("OLAP", 20), 
        ("HTAP", 25)
    ]
    
    for test_type, duration in tests:
        profiles, metrics = run_single_test(test_type, duration)
        test_results[test_type] = profiles
    
    show_comparative_analysis(test_results)
    return test_results

def main():
    """Главная функция"""
    global test_results  # Добавляем глобальную переменную
    
    logger.info("Запуск PostgreSQL Workload Analyzer")
    
    install_dependencies()
    
    if not demo_db.setup_environment():
        logger.error("Не удалось настроить демонстрационную среду")
        return
    
    while True:
        show_interactive_menu()
        choice = input("\nВыберите опцию (1-6): ").strip()
        
        if choice == "1":
            profiles, metrics = run_single_test("OLTP", 20)
            test_results['OLTP'] = profiles  # Сохраняем результат
        elif choice == "2":
            profiles, metrics = run_single_test("OLAP", 20)
            test_results['OLAP'] = profiles  # Сохраняем результат
        elif choice == "3":
            profiles, metrics = run_single_test("HTAP", 25)
            test_results['HTAP'] = profiles  # Сохраняем результат
        elif choice == "4":
            run_all_tests()  # Здесь результаты уже сохраняются
        elif choice == "5":
            show_comparative_analysis(test_results)  # Теперь работает!
        elif choice == "6":
            print("Выход из программы...")
            break
        else:
            print("Неверный выбор. Попробуйте снова.")

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler()]
)

logger = logging.getLogger(__name__)

def show_interactive_menu():
    """Показать интерактивное меню"""
    print("\n" + "="*60)
    print("POSTGRESQL WORKLOAD ANALYZER - ИНТЕРАКТИВНОЕ МЕНЮ")
    print("="*60)
    print("1. Запустить OLTP тест")
    print("2. Запустить OLAP тест") 
    print("3. Запустить смешанный тест (HTAP)")
    print("4. Запустить все тесты последовательно")
    print("5. Показать сравнительный анализ")
    print("6. Выход")
    print("="*60)

def run_single_test(test_type, duration=20):
    """Запуск одного теста с улучшенным выводом"""
    print(f"\nЗАПУСК ТЕСТА: {test_type}")
    print("Подготовка среды...")
    
    demo_db.reset_metrics()
    
    if test_type == "OLTP":
        generate_oltp_workload(duration, num_workers=3)
    elif test_type == "OLAP":
        generate_olap_workload(duration)
    elif test_type == "HTAP":
        generate_mixed_workload(duration)
    
    # Анализ и визуализация
    metrics = collect_metrics()
    db_metrics = calculate_ash_committed_metrics(metrics)
    profiles = classify_workload_profiles(metrics, db_metrics)
    
    # Улучшенный вывод
    print(f"\nРЕЗУЛЬТАТЫ ТЕСТА {test_type}:")
    print(f"   • Всего операций: {metrics.get('calls', 0)}")
    print(f"   • ASH Ratio: {db_metrics['ash_ratio']:.3f}")
    print(f"   • Общее время: {metrics.get('total_time', 0):.0f} мс")
    
    if profiles:
        print(f"   • Топ-3 профиля:")
        for i, profile in enumerate(profiles[:3], 1):
            print(f"     {i}. {profile['name']}: {profile['score']}%")
    
    create_comprehensive_visualization(profiles, db_metrics, metrics, f"{test_type} ТЕСТ")
    
    if profiles:
        show_profile_recommendations(profiles[0])
    
    return profiles, metrics

def run_all_tests():
    """Запуск всех тестов последовательно"""
    test_results = {}
    
    tests = [
        ("OLTP", 20),
        ("OLAP", 20), 
        ("HTAP", 25)
    ]
    
    for test_type, duration in tests:
        profiles, metrics = run_single_test(test_type, duration)
        test_results[test_type] = profiles
    
    show_comparative_analysis(test_results)
    return test_results

def show_comparative_analysis(test_results):
    """Показать сравнительный анализ всех тестов"""
    print("\n" + "="*70)
    print("СРАВНИТЕЛЬНЫЙ АНАЛИЗ ВСЕХ ТЕСТОВ")
    print("="*70)
    
    for test_name, profiles in test_results.items():
        print(f"\n{test_name}:")
        if profiles:
            top_profile = profiles[0]
            print(f"   Основной профиль: {top_profile['name']} ({top_profile['score']}%)")
            if len(profiles) > 1:
                others = ", ".join([f"{p['name']} ({p['score']}%)" for p in profiles[1:3]])
                print(f"   Другие кандидаты: {others}")
        else:
            print("   Профили не обнаружены")
    
    print("\nВЫВОДЫ:")
    print("   • OLTP: Много коротких транзакций, низкий ASH ratio")
    print("   • OLAP: Мало тяжелых запросов, высокий ASH ratio") 
    print("   • HTAP: Сбалансированная нагрузка")
    print("="*70)

def main():
    """Главная функция"""
    logger.info("Запуск PostgreSQL Workload Analyzer")
    
    install_dependencies()
    
    if not demo_db.setup_environment():
        logger.error("Не удалось настроить демонстрационную среду")
        return
    
    while True:
        show_interactive_menu()
        choice = input("\nВыберите опцию (1-6): ").strip()
        
        if choice == "1":
            run_single_test("OLTP", 20)
        elif choice == "2":
            run_single_test("OLAP", 20)
        elif choice == "3":
            run_single_test("HTAP", 25)
        elif choice == "4":
            run_all_tests()
        elif choice == "5":
            # Для показа сравнительного анализа нужно сначала запустить тесты
            print("Сначала запустите тесты (опция 4)")
        elif choice == "6":
            print("Выход из программы...")
            break
        else:
            print("Неверный выбор. Попробуйте снова.")

if __name__ == "__main__":
    main()