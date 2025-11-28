import matplotlib.pyplot as plt
import logging
from config.profiles import PROFILE_CONFIGS
from analysis.normalizer import normalize_metrics

logger = logging.getLogger(__name__)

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
        ax2.tick_params(axis='y', labelsize=9)
        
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
            ax3.tick_params(axis='x', rotation=45)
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
        
        # 5. График: Распределение операций
        ax5 = plt.subplot(2, 3, 5)
        if metrics:
            op_types = ['Всего вызовов', 'Строк обработано', 'WAL Volume']
            op_values = [
                min(metrics.get('calls', 0) / 5, 100),
                min(metrics.get('rows', 0) / 20, 100),  
                min(metrics.get('wal_volume', 0) / 200, 100)
            ]
            bars = ax5.bar(op_types, op_values, color=['#FFB6C1', '#98FB98', '#DDA0DD'])
            ax5.set_ylim(0, 100)
            ax5.set_title('ОПЕРАЦИИ (норм.)', fontweight='bold', pad=20)
            ax5.tick_params(axis='x', rotation=45)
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
            info_text += f"ТОП ПРОФИЛЬ: {top_profiles[0]['name']}\n"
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
    
    print(f"\nРЕКОМЕНДАЦИИ ДЛЯ ПРОФИЛЯ: {profile_name}")
    print("=" * 60)
    print(f"Бизнес-кейс: {config['business_case']}")
    print(f"Цель: {config['goal']}")
    print(f"Критерии: {config['criteria']}")
    print(f"РЕКОМЕНДУЕМЫЕ ПАРАМЕТРЫ PostgreSQL:")
    
    for param, value in config['parameters'].items():
        print(f"   • {param}: {value}")