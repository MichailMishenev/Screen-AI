#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Пользовательский интерфейс (tkinter)
"""

import threading
import tkinter as tk
from tkinter import messagebox, ttk

from src.ai import ask_gigachat
from src.tools import run_ocr, take_screenshot


def run_app():
    """Создает главное окно приложения и запускает цикл событий."""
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

    def on_screenshot():
        try:
            path = take_screenshot()
            print(f"Скриншот сохранен: {path}")
            messagebox.showinfo("Screen AI", f"Скриншот сохранен:\n{path}")
        except Exception as e:
            print(f"Ошибка скриншота: {e}")
            messagebox.showerror("Screen AI", f"Не удалось сделать скриншот:\n{e}")

    def on_analyze():
        status_label.config(text="Статус: Анализ...")

        def worker():
            try:
                path = take_screenshot()
                text = run_ocr(path)
                if not text.strip():
                    print("OCR не распознал текст на экране.")
                    root.after(0, lambda: status_label.config(text="Статус: Готово"))
                    return

                answer = ask_gigachat(text)
                print(answer)
                if answer.startswith("Ошибка"):
                    root.after(0, lambda: status_label.config(text="Статус: Ошибка"))
                else:
                    root.after(0, lambda: status_label.config(text="Статус: Готово"))
            except Exception as e:
                print(f"Ошибка анализа: {e}")
                root.after(0, lambda: status_label.config(text="Статус: Ошибка"))

        threading.Thread(target=worker, daemon=True).start()

    # Кнопки
    ttk.Button(main_frame, text="Анализ", command=on_analyze).grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    ttk.Button(main_frame, text="Область", command=lambda: print("Выделить область")).grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    ttk.Button(main_frame, text="Сделать скриншот", command=on_screenshot).grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)

    auto_var = tk.BooleanVar()
    ttk.Checkbutton(main_frame, text="Авто", variable=auto_var).grid(row=5, column=0, sticky=tk.W, pady=2)

    ttk.Button(main_frame, text="Пауза", command=lambda: print("Пауза")).grid(row=5, column=1, sticky=(tk.W, tk.E), pady=2)

    ttk.Button(main_frame, text="Настройки", command=lambda: print("Настройки")).grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)
    ttk.Button(main_frame, text="Выход", command=root.quit).grid(row=7, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=2)

    # Статус
    status_label = ttk.Label(main_frame, text="Статус: Готов", font=("Segoe UI", 8))
    status_label.grid(row=8, column=0, columnspan=2, pady=(10, 0))

    # Обработка закрытия окна
    def on_closing():
        root.quit()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)

    root.mainloop()
