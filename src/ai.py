#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Взаимодействие с LLM (GigaChat)
"""

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

# Вставьте сюда свои авторизационные данные GigaChat (API-ключ)
GIGACHAT_API_KEY = "ВАШ_API_КЛЮЧ_ЗДЕСЬ"

GIGACHAT_MODEL = "GigaChat"
GIGACHAT_SCOPE = "GIGACHAT_API_PERS"


def ask_gigachat(text: str) -> str:
    """Отправляет текст в GigaChat и возвращает ответ модели.

    При любой ошибке возвращает строку с описанием проблемы,
    чтобы приложение не падало.
    """
    if not text or not text.strip():
        return "Ошибка: пустой текст запроса."

    if not GIGACHAT_API_KEY or GIGACHAT_API_KEY == "ВАШ_API_КЛЮЧ_ЗДЕСЬ":
        return "Ошибка: не задан API-ключ GigaChat. Впишите его в src/ai.py."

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
