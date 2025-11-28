import subprocess
import sys
import logging

logger = logging.getLogger(__name__)

def install_dependencies():
    """Автоматическая установка необходимых библиотек"""
    logger.info("Автоматическая установка библиотек...")
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", 
            "matplotlib", "numpy"
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("Библиотеки успешно установлены")
    except subprocess.CalledProcessError as e:
        logger.warning(f"Библиотеки уже установлены или ошибка: {e}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при установке: {e}")