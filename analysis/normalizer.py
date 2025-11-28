# Реалистичные диапазоны метрик
REALISTIC_RANGES = {
    'query_time_ms': (10, 10000),
    'temp_usage_mb': (0, 10240),
    'wal_size_mb': (0, 5120),
    'cache_hit_ratio': (0.0, 1.0),
    'active_sessions': (1, 200),
    'rows_processed': (0, 1000000),
    'tps': (0, 10000),
}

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