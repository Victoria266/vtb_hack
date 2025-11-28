from analysis.normalizer import normalize_metrics
from database.demo_db import demo_db

def collect_metrics():
    """Сбор метрик из демонстрационной БД"""
    return demo_db.get_metrics()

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