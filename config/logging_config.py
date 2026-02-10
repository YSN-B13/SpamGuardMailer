import logging
from logging.handlers import RotatingFileHandler
import os

def setup_logging(app):
    logs_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
    
    if not os.path.exists(logs_dir):
        os.makedirs(logs_dir)
    
    # File handler - rotating logs at 10MB, keep 5 backups
    file_handler = RotatingFileHandler(
        os.path.join(logs_dir, 'app.log'),
        maxBytes= 10 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8'
    )

    # Console handler - output to terminal
    console_handler = logging.StreamHandler()

    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    file_handler.setLevel(logging.INFO)
    console_handler.setLevel(logging.INFO)
    
    app.logger.addHandler(file_handler)
    app.logger.addHandler(console_handler)
    app.logger.setLevel(logging.DEBUG)
    
    app.logger.info('Logging setup complete')
