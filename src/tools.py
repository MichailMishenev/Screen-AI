#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Инструменты агента (скриншоты, OCR и т.д.)
"""

from mss import mss
from mss.tools import to_png


_ocr_engine = None


def take_screenshot(save_path="temp_screenshot.png"):
    """Делает снимок всего экрана (монитор 1) и сохраняет его по указанному пути.

    Возвращает путь к сохраненному изображению.
    """
    try:
        with mss() as sct:
            monitor = sct.monitors[1]
            screenshot = sct.grab(monitor)
            to_png(screenshot.rgb, screenshot.size, output=save_path)
        return save_path
    except Exception as e:
        raise RuntimeError(f"Не удалось сделать скриншот: {e}") from e


def run_ocr(image_path):
    """Распознает текст на изображении и возвращает его строкой."""
    global _ocr_engine

    try:
        if _ocr_engine is None:
            from rapidocr_onnxruntime import RapidOCR

            _ocr_engine = RapidOCR()

        result, _ = _ocr_engine(image_path)
        if not result:
            return ""

        return "\n".join(item[1] for item in result)
    except Exception as e:
        raise RuntimeError(f"Не удалось распознать текст: {e}") from e
