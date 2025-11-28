import time
import random
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from utils.graceful_killer import GracefulKiller
from database.demo_db import demo_db

logger = logging.getLogger(__name__)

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