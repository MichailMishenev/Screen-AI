#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Взаимодействие с LLM (GigaChat)
"""

import json
import os
from pathlib import Path

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole


def _config_path():
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "ScreenAI" / "config.json"


def _load_config():
    try:
        with open(_config_path(), encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, ValueError):
        return {}

    return config if isinstance(config, dict) else {}


def _load_credentials():
    for variable in ("GIGACHAT_API_KEY", "SCREENAI_API_KEY"):
        value = os.environ.get(variable)
        if value and value.strip():
            return value.strip()

    config = _load_config()
    for key in ("gigachat_api_key", "api_key"):
        value = config.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    return ""


def _load_model():
    for variable in ("GIGACHAT_MODEL", "SCREENAI_MODEL"):
        value = os.environ.get(variable)
        if value and value.strip():
            return value.strip()

    value = _load_config().get("model")
    if isinstance(value, str) and value.strip():
        return value.strip()

    return "GigaChat-2"


GIGACHAT_API_KEY = _load_credentials()

GIGACHAT_MODEL = _load_model()
GIGACHAT_SCOPE = "GIGACHAT_API_PERS"


def ask_gigachat(text: str) -> str:
    """Отправляет текст в GigaChat и возвращает ответ модели.

    При любой ошибке возвращает строку с описанием проблемы,
    чтобы приложение не падало.
    """
    if not text or not text.strip():
        return "Ошибка: пустой текст запроса."

    if not GIGACHAT_API_KEY:
        return (
            "Ошибка: не задан API-ключ GigaChat. "
            "Укажите его в %APPDATA%\\ScreenAI\\config.json "
            "или в переменной окружения GIGACHAT_API_KEY."
        )

    try:
        with GigaChat(
            credentials=GIGACHAT_API_KEY,
            scope=GIGACHAT_SCOPE,
            model=GIGACHAT_MODEL,
            verify_ssl_certs=False,
            timeout=60,
        ) as client:
            response = client.chat(
                Chat(messages=[Messages(role=MessagesRole.USER, content=text)])
            )

        return response.choices[0].message.content
    except Exception as e:
        return f"Ошибка GigaChat: {e}"
