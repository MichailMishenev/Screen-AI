#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Точка входа приложения
"""

import sys
import ctypes


# Настройка DPI-awareness для Windows
def setup_dpi_awareness():
    """Настройка DPI-awareness для корректной работы на разных мониторах с масштабированием"""
    try:
        # Windows 10 1703+ и Windows 11 - PER_MONITOR_AWARE_V2
        ctypes.windll.shcore.SetProcessDpiAwarenessContext(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        try:
            # Windows 8.1+
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
        except (AttributeError, OSError):
            try:
                # Windows Vista+
                ctypes.windll.user32.SetProcessDPIAware()
            except (AttributeError, OSError):
                pass


def check_single_instance():
    """Проверка единственного экземпляра приложения через named mutex"""
    try:
        kernel32 = ctypes.windll.kernel32
        mutex_name = "Global\\ScreenAI_SingleInstance_Mutex"
        mutex = kernel32.CreateMutexW(None, False, mutex_name)
        last_error = kernel32.GetLastError()
        if last_error == 183:  # ERROR_ALREADY_EXISTS
            # Приложение уже запущено - пытаемся активировать существующее окно
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, "Screen AI")
            if hwnd:
                # Восстанавливаем и активируем окно
                if user32.IsIconic(hwnd):
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
            sys.exit(0)
        return mutex
    except Exception:
        return None


def main():
    """Главная функция приложения"""
    # Инициализация
    setup_dpi_awareness()
    mutex = check_single_instance()

    # Импорт UI после настройки DPI, чтобы tkinter стартовал с нужным масштабом
    from src.ui import run_app

    try:
        run_app()
    finally:
        # Очистка mutex при выходе
        if mutex:
            try:
                ctypes.windll.kernel32.CloseHandle(mutex)
            except Exception:
                pass


if __name__ == "__main__":
    main()
