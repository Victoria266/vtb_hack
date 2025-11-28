import logging
from analysis.normalizer import normalize_metrics

logger = logging.getLogger(__name__)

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