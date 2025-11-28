import time
import random
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from utils.graceful_killer import GracefulKiller
from database.demo_db import demo_db

logger = logging.getLogger(__name__)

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