# -*- coding: utf-8 -*-
"""Hosting ke liye ASGI entry point.

    uvicorn main:app --host 0.0.0.0 --port 8000
    gunicorn -k uvicorn.workers.UvicornWorker main:app
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.server import app          # noqa: E402,F401
