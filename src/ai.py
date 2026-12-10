#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Взаимодействие с LLM (GigaChat)
"""

import json
import os
from pathlib import Path

from gigachat import GigaChat
from gigachat.exceptions import ForbiddenError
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

MODEL_ALIASES = {
    "GigaChat-Pro": "GigaChat-2-Pro",
    "GigaChat-Max": "GigaChat-2-Max",
}


def set_model(model):
    """Переключает модель для последующих запросов."""
    global GIGACHAT_MODEL

    model = (model or "").strip()
    if model:
        GIGACHAT_MODEL = MODEL_ALIASES.get(model, model)


def model_label():
    """Возвращает отображаемое имя текущей модели."""
    for label, actual in MODEL_ALIASES.items():
        if actual == GIGACHAT_MODEL:
            return label
    return GIGACHAT_MODEL

MODE_PROMPTS = {
    "Умный анализ": (
        "Ты — Screen AI, ассистент, который анализирует содержимое экрана "
        "по тексту, распознанному OCR. Не пересказывай текст и не рассуждай "
        "о качестве распознавания. Сначала определи, что это за экран: задача "
        "или тест, код, документ, таблица, переписка, сообщение об ошибке, "
        "интерфейс программы. Затем извлеки ключевые условия, числа, имена, "
        "ошибки и требования. Дай пользователю конкретный результат: для задачи "
        "или теста — готовый ответ с коротким объяснением; для кода — что он "
        "делает и что именно исправить; для документа — главную мысль и выводы; "
        "для ошибки или интерфейса — причину и следующие действия. Если OCR "
        "исказил отдельные слова, восстанови смысл по контексту; не упоминай "
        "кодировку, байты или запуск скриптов, если об этом не спрашивают. Если "
        "текст нечитаем полностью, скажи об этом и попроси выделить область с "
        "текстом. Не пиши, что окончательный ответ дать нельзя: всегда давай "
        "лучший возможный ответ по имеющимся данным. Структура ответа: короткий "
        "вывод, затем 2–4 конкретных пункта. Отвечай на русском языке, без воды"
    ),
    "Решение задачи": (
        "Ты — Screen AI, ассистент по решению задач и тестов. "
        "Внимательно изучи текст с экрана, определи условие задачи "
        "и дай правильный ответ. Если это тест с вариантами — укажи верный вариант "
        "и кратко объясни почему. Покажи ход решения, если он нужен. "
        "Отвечай на русском языке, чётко и по делу"
    ),
    "Перевод": (
        "Ты — профессиональный переводчик. Переведи текст, полученный с экрана, "
        "на русский язык. Если текст уже на русском языке, переведи его на английский. "
        "Сохраняй смысл и стиль оригинала, не добавляй собственных комментариев. "
        "В ответе выведи только перевод"
    ),
    "Краткий пересказ": (
        "Ты — Screen AI, ассистент по краткому изложению текста. "
        "Прочитай текст с экрана и сделай его краткий пересказ. "
        "Выдели ключевые мысли, факты и выводы. Не пересказывай дословно. "
        "Ответ должен быть коротким, структурированным и на русском языке"
    ),
}

DEFAULT_MODE = "Умный анализ"
SYSTEM_PROMPT = MODE_PROMPTS[DEFAULT_MODE]

_current_mode = DEFAULT_MODE


def available_modes():
    """Возвращает список доступных режимов работы."""
    return list(MODE_PROMPTS.keys())


def set_mode(mode):
    """Переключает режим работы для последующих запросов."""
    global _current_mode

    if mode in MODE_PROMPTS:
        _current_mode = mode


def get_mode():
    """Возвращает текущий режим работы."""
    return _current_mode


def _system_prompt(mode=None):
    return MODE_PROMPTS.get(mode or _current_mode, SYSTEM_PROMPT)


def _role(role):
    value = str(role or "").strip().lower()
    if value in ("assistant", "ai", "model", "gigachat"):
        return MessagesRole.ASSISTANT
    return MessagesRole.USER


def _history_messages(history):
    result = []
    for item in history or []:
        if isinstance(item, dict):
            role = item.get("role")
            content = item.get("content", "")
        else:
            try:
                role, content = item
            except (TypeError, ValueError):
                continue

        if content and str(content).strip():
            result.append(Messages(role=_role(role), content=str(content)))

    return result


def _request(messages):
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
            response = client.chat(Chat(messages=messages))

        return response.choices[0].message.content
    except Exception as e:
        return f"Ошибка GigaChat: {e}"


def ask_gigachat(text: str, mode: str = None, history=None) -> str:
    """Отправляет текст в GigaChat и возвращает ответ модели.

    mode — режим работы (меняет системный промпт).
    history — список предыдущих сообщений в виде пар (role, content)
    или словарей {"role": ..., "content": ...}.
    При любой ошибке возвращает строку с описанием проблемы.
    """
    if not text or not text.strip():
        return "Ошибка: пустой текст запроса."

    messages = [
        Messages(role=MessagesRole.SYSTEM, content=_system_prompt(mode)),
    ]
    messages.extend(_history_messages(history))
    messages.append(Messages(role=MessagesRole.USER, content=text))

    return _request(messages)


def ask_chat(question: str, history=None, mode: str = None) -> str:
    """Запрос для мини-чата с поддержкой истории сообщений."""
    return ask_gigachat(question, mode=mode, history=history)


def get_balance() -> str:
    """Возвращает остатки токенов по моделям или понятный текст ошибки."""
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
            verify_ssl_certs=False,
            timeout=60,
        ) as client:
            response = client.get_balance()
    except ForbiddenError:
        return (
            "Баланс доступен только при покупке пакетов токенов. "
            "Текущий режим оплаты не поддерживает запрос баланса."
        )
    except Exception as e:
        if getattr(e, "status_code", None) == 403:
            return (
                "Баланс доступен только при покупке пакетов токенов. "
                "Текущий режим оплаты не поддерживает запрос баланса."
            )
        return f"Ошибка проверки баланса: {e}"

    if not response.balance:
        return "Не удалось получить данные о балансе."

    parts = []
    for item in response.balance:
        value = item.value
        if isinstance(value, float) and value.is_integer():
            value_text = f"{int(value):,}".replace(",", " ")
        else:
            value_text = f"{value:,.2f}".replace(",", " ")
        parts.append(f"{item.usage}: {value_text}")

    return ", ".join(parts)
