"""Gunicorn configuration: single worker required for local persistent ChromaDB."""

bind = "0.0.0.0:5000"
workers = 1
threads = 4
timeout = 120
accesslog = "-"
errorlog = "-"
