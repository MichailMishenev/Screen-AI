#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Точка входа приложения
"""

import sys
import os
import ctypes
import logging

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
    
    # Импорт tkinter после настройки DPI
    import tkinter as tk
    from tkinter import ttk
    
    # Создание главного окна (панель)
    root = tk.Tk()
    root.title("Screen AI")
    root.geometry("280x400+50+100")
    root.resizable(False, False)
    
    # Убираем рамку окна для компактной панели
    root.overrideredirect(False)  # Пока оставляем с рамкой для разработки
    
    # Делаем окно всегда поверх других окон
    root.attributes('-topmost', True)
    
    # Базовый интерфейс панели
    main_frame = ttk.Frame(root, padding="10")
    main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    
    # Заголовок
    title_label = ttk.Label(main_frame, text="Screen AI", font=("Segoe UI", 12, "bold"))
    title_label.grid(row=0, column=0, columnspan=2, pady=(0, 10))
    
    # Селектор режима
    mode_label = ttk.Label(main_frame, text="Режим:")
    mode_label.grid(row=1, column=0, sticky=tk.W)
    
    mode_var = tk.StringVar(value="Общий")
    mode_combo = ttk.Combobox(main_frame, textvariable=mode_var, 
                              values=["Общий", "Тест", "Код", "Перевод", "Конспект", "Свой"],
                              state="readonly", width=15)
    mode_combo.grid(row=1, column=1, pady=2)
    
    # Кнопки
    ttk.Button(main_frame, text="Анализ", command=lambda: print("Анализ")).grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    ttk.Button(main_frame, text="Область", command=lambda: print("Выделить область")).grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    
    auto_var = tk.BooleanVar()
    ttk.Checkbutton(main_frame, text="Авто", variable=auto_var).grid(row=4, column=0, sticky=tk.W, pady=2)
    
    ttk.Button(main_frame, text="Пауза", command=lambda: print("Пауза")).grid(row=4, column=1, sticky=(tk.W, tk.E), pady=2)
    
    ttk.Button(main_frame, text="Настройки", command=lambda: print("Настройки")).grid(row=5, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    ttk.Button(main_frame, text="Выход", command=root.quit).grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    
    # Статус
    status_label = ttk.Label(main_frame, text="Статус: Готов", font=("Segoe UI", 8))
    status_label.grid(row=7, column=0, columnspan=2, pady=(10, 0))
    
    # Обработка закрытия окна
    def on_closing():
        root.quit()
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    try:
        root.mainloop()
    finally:
        # Очистка mutex при выходе
        if mutex:
            try:
                ctypes.windll.kernel32.CloseHandle(mutex)
            except:
                pass


if __name__ == "__main__":
    main()
