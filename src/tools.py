#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Инструменты агента (скриншоты, OCR и т.д.)
"""

from io import BytesIO

from mss import mss
from mss.tools import to_png
from PIL import Image


_ocr_engine = None


def capture_image(monitor=None):
    """Делает снимок экрана или области и возвращает PIL Image в памяти.

    monitor - словарь с ключами top, left, width, height.
    Если не указан, снимается весь первый монитор.
    """
    try:
        with mss() as sct:
            region = monitor or sct.monitors[1]
            screenshot = sct.grab(region)
            return Image.frombytes("RGB", screenshot.size, screenshot.rgb)
    except Exception as e:
        raise RuntimeError(f"Не удалось сделать скриншот: {e}") from e


def copy_image_to_clipboard(image):
    """Копирует PIL Image в буфер обмена Windows."""
    try:
        import win32clipboard

        output = BytesIO()
        image.convert("RGB").save(output, "BMP")
        data = output.getvalue()[14:]
        output.close()

        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
        finally:
            win32clipboard.CloseClipboard()
    except Exception as e:
        raise RuntimeError(f"Не удалось скопировать изображение в буфер: {e}") from e


def take_screenshot(save_path="temp_screenshot.png", monitor=None):
    """Делает снимок экрана или выбранной области и сохраняет его.

    monitor - словарь с ключами top, left, width, height.
    Если не указан, снимается весь первый монитор.

    Возвращает путь к сохраненному изображению.
    """
    try:
        with mss() as sct:
            region = monitor or sct.monitors[1]
            screenshot = sct.grab(region)
            to_png(screenshot.rgb, screenshot.size, output=save_path)
        return save_path
    except Exception as e:
        raise RuntimeError(f"Не удалось сделать скриншот: {e}") from e


def run_ocr(image):
    """Распознает текст на изображении и возвращает его строкой.

    Принимает путь к файлу, bytes, numpy-массив или PIL Image.
    """
    global _ocr_engine

    try:
        if _ocr_engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR()

        if isinstance(image, Image.Image):
            import numpy as np

            image = np.array(image.convert("RGB"))

        result, _ = _ocr_engine(image)
        if not result:
            return ""

        return "\n".join(item[1] for item in result)
    except Exception as e:
        raise RuntimeError(f"Не удалось распознать текст: {e}") from e
