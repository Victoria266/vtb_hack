import time
import logging
from database.demo_db import demo_db

logger = logging.getLogger(__name__)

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