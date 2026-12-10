#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Инструменты агента (скриншоты, OCR и т.д.)
"""

import base64
import os
import subprocess
import tempfile
from io import BytesIO

from mss import mss
from mss.tools import to_png
from PIL import Image

_WIN_OCR_SCRIPT = r'''
param([string]$Path)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime]
$asTaskGeneric=([System.WindowsRuntimeSystemExtensions].GetMethods()|Where-Object{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Await($t,$r){ $m=$asTaskGeneric.MakeGenericMethod($r); $n=$m.Invoke($null,@($t)); $n.Wait(-1)|Out-Null; $n.Result }
$file=Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($Path)) ([Windows.Storage.StorageFile])
$stream=Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$dec=Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bmp=Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$lang=New-Object Windows.Globalization.Language('ru')
$eng=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if(-not $eng){$eng=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()}
$res=Await ($eng.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
$text = ($res.Lines | ForEach-Object { $_.Text }) -join "`n"
[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
'''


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
    Использует встроенный Windows OCR (Windows.Media.Ocr) с поддержкой русского.
    """
    tmp_image = None
    tmp_script = None
    try:
        if isinstance(image, str):
            image_path = os.path.abspath(image)
        elif isinstance(image, os.PathLike):
            image_path = os.path.abspath(os.fspath(image))
        else:
            if isinstance(image, Image.Image):
                pil_image = image
            elif isinstance(image, bytes):
                pil_image = Image.open(BytesIO(image))
            else:
                import numpy as np

                pil_image = Image.fromarray(np.asarray(image))
            fd, tmp_image = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            pil_image.save(tmp_image)
            image_path = tmp_image

        with tempfile.NamedTemporaryFile(
            "w", suffix=".ps1", delete=False, encoding="utf-8-sig"
        ) as script_file:
            script_file.write(_WIN_OCR_SCRIPT)
            tmp_script = script_file.name

        result = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                tmp_script,
                image_path,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
        )
        if result.returncode != 0:
            message = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(message or "ошибка Windows OCR")

        output = result.stdout.strip()
        if not output:
            return ""
        return base64.b64decode(output).decode("utf-8").strip()
    except Exception as e:
        raise RuntimeError(f"Не удалось распознать текст: {e}") from e
    finally:
        for path in (tmp_image, tmp_script):
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass
