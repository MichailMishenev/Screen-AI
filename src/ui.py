#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Пользовательский интерфейс (tkinter)
"""

import threading
import tkinter as tk
from tkinter import messagebox

from src.ai import ask_gigachat
from src.tools import run_ocr, take_screenshot


COLORS = {
    "bg": "#1E1E1E",
    "panel": "#252525",
    "button": "#2D2D2D",
    "button_hover": "#3C3C3C",
    "accent": "#8B1A1A",
    "accent_hover": "#C0392B",
    "text": "#E8E8E8",
    "muted": "#9A9A9A",
    "output_bg": "#161616",
}


def run_app():
    """Создает парящий виджет-панель и запускает цикл событий."""
    window_width = 250
    window_height = 600
    visible_strip = 10

    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=COLORS["bg"])

    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()

    panel_x = screen_width - window_width
    panel_y = max(0, (screen_height - window_height) // 2)

    current_x = panel_x
    current_y = panel_y
    animation_job = None
    hide_check_job = None
    panel_hidden = False

    def apply_geometry():
        root.geometry(f"{window_width}x{window_height}+{current_x}+{current_y}")

    apply_geometry()

    accent_bar = tk.Frame(root, bg=COLORS["accent"], width=4)
    accent_bar.pack(side=tk.LEFT, fill=tk.Y)

    panel = tk.Frame(root, bg=COLORS["bg"])
    panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # Заголовок и область перетаскивания
    header = tk.Frame(panel, bg=COLORS["bg"], height=42)
    header.pack(fill=tk.X)
    header.pack_propagate(False)

    title_label = tk.Label(
        header,
        text="Screen AI",
        font=("Segoe UI", 11, "bold"),
        bg=COLORS["bg"],
        fg="#D9534F",
    )
    title_label.pack(side=tk.LEFT, padx=14)

    drag_handle = tk.Label(
        header,
        text="⋮⋮",
        font=("Segoe UI", 10),
        bg=COLORS["bg"],
        fg=COLORS["muted"],
        cursor="fleur",
    )
    drag_handle.pack(side=tk.LEFT, padx=(0, 6))

    header_separator = tk.Frame(panel, bg=COLORS["accent"], height=2)
    header_separator.pack(fill=tk.X, padx=10)

    # Кнопки действий
    actions = tk.Frame(panel, bg=COLORS["bg"])
    actions.pack(fill=tk.X, padx=10, pady=(10, 4))

    def make_button(parent, text, command, accent=False, danger=False):
        background = COLORS["accent"] if accent else COLORS["button"]
        hover = COLORS["accent_hover"] if accent else COLORS["button_hover"]
        foreground = "#FFFFFF" if not danger else "#E74C3C"

        button = tk.Button(
            parent,
            text=text,
            command=command,
            font=("Segoe UI", 10),
            bg=background,
            fg=foreground,
            activebackground=hover,
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            anchor="w",
            padx=14,
            pady=8,
            cursor="hand2",
        )
        button.pack(fill=tk.X, pady=2)
        button.bind("<Enter>", lambda _e: button.config(bg=hover))
        button.bind("<Leave>", lambda _e: button.config(bg=background))
        return button

    auto_var = tk.BooleanVar(value=False)

    status_label = tk.Label(
        panel,
        text="Готов",
        font=("Segoe UI", 8),
        bg=COLORS["bg"],
        fg=COLORS["muted"],
        anchor=tk.W,
    )
    status_label.pack(fill=tk.X, padx=14, pady=(2, 0))

    # Область вывода ответа
    output_frame = tk.Frame(panel, bg=COLORS["bg"])
    output_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(6, 6))
    output_frame.grid_rowconfigure(0, weight=1)
    output_frame.grid_columnconfigure(0, weight=1)

    answer_text = tk.Text(
        output_frame,
        width=1,
        height=1,
        wrap=tk.WORD,
        state=tk.DISABLED,
        bg=COLORS["output_bg"],
        fg=COLORS["text"],
        insertbackground=COLORS["text"],
        selectbackground=COLORS["accent"],
        relief=tk.FLAT,
        bd=0,
        highlightthickness=0,
        padx=8,
        pady=8,
        font=("Segoe UI", 9),
    )
    answer_text.grid(row=0, column=0, sticky="nsew")

    answer_scrollbar = tk.Scrollbar(
        output_frame,
        orient=tk.VERTICAL,
        command=answer_text.yview,
        width=10,
        bg=COLORS["button"],
        troughcolor=COLORS["output_bg"],
        activebackground=COLORS["accent"],
        relief=tk.FLAT,
        bd=0,
        highlightthickness=0,
    )
    answer_scrollbar.grid(row=0, column=1, sticky="ns")
    answer_text.config(yscrollcommand=answer_scrollbar.set)

    def set_answer(text):
        answer_text.config(state=tk.NORMAL)
        answer_text.delete("1.0", tk.END)
        answer_text.insert("1.0", text)
        answer_text.config(state=tk.DISABLED)
        answer_text.see("1.0")

    def on_screenshot():
        try:
            path = take_screenshot()
            print(f"Скриншот сохранен: {path}")
            messagebox.showinfo("Screen AI", f"Скриншот сохранен:\n{path}", parent=root)
        except Exception as e:
            print(f"Ошибка скриншота: {e}")
            messagebox.showerror("Screen AI", f"Не удалось сделать скриншот:\n{e}", parent=root)

    def on_analyze():
        set_answer("Думаю...")
        status_label.config(text="Анализ...")

        def show_result(answer, status):
            set_answer(answer)
            status_label.config(text=status)

        def worker():
            try:
                path = take_screenshot()
                text = run_ocr(path)
                if not text.strip():
                    root.after(0, lambda: show_result("Текст на экране не распознан.", "Готово"))
                    return

                answer = ask_gigachat(text)
                print(answer)
                status = "Ошибка" if answer.startswith("Ошибка") else "Готово"
                root.after(0, lambda a=answer, s=status: show_result(a, s))
            except Exception as e:
                print(f"Ошибка анализа: {e}")
                error_message = f"Ошибка: {e}"
                root.after(0, lambda m=error_message: show_result(m, "Ошибка"))

        threading.Thread(target=worker, daemon=True).start()

    def on_area():
        messagebox.showinfo("Screen AI", "Выделение области пока в разработке.", parent=root)

    def on_settings():
        messagebox.showinfo("Screen AI", "Настройки пока в разработке.", parent=root)

    def on_closing():
        root.quit()
        root.destroy()

    # Перетаскивание окна за верхнюю область
    drag_offset_x = 0
    drag_offset_y = 0

    def start_drag(event):
        nonlocal drag_offset_x, drag_offset_y, animation_job
        if animation_job is not None:
            root.after_cancel(animation_job)
            animation_job = None
        drag_offset_x = event.x_root - current_x
        drag_offset_y = event.y_root - current_y

    def do_drag(event):
        nonlocal current_x, current_y
        current_x = event.x_root - drag_offset_x
        current_y = event.y_root - drag_offset_y
        current_x = max(40 - window_width, min(current_x, screen_width - 40))
        current_y = max(0, min(current_y, screen_height - 60))
        apply_geometry()

    header.bind("<Button-1>", start_drag)
    header.bind("<B1-Motion>", do_drag)
    title_label.bind("<Button-1>", start_drag)
    title_label.bind("<B1-Motion>", do_drag)
    drag_handle.bind("<Button-1>", start_drag)
    drag_handle.bind("<B1-Motion>", do_drag)

    # Плавное скрытие и появление
    def animate_to(target_x):
        nonlocal animation_job, current_x

        if animation_job is not None:
            root.after_cancel(animation_job)
            animation_job = None

        def step():
            nonlocal animation_job, current_x
            distance = target_x - current_x
            if abs(distance) <= 10:
                current_x = target_x
                apply_geometry()
                animation_job = None
                return

            current_x += 10 if distance > 0 else -10
            apply_geometry()
            animation_job = root.after(8, step)

        step()

    def hide_panel(_event=None):
        nonlocal panel_hidden, animation_job
        if panel_hidden:
            return
        if animation_job is not None:
            root.after_cancel(animation_job)
            animation_job = None
        panel_hidden = True
        animate_to(screen_width - visible_strip)

    def show_panel(_event=None):
        nonlocal panel_hidden
        if not panel_hidden:
            return
        panel_hidden = False
        animate_to(screen_width - window_width)

    def hide_if_outside():
        nonlocal hide_check_job
        hide_check_job = None
        if panel_hidden:
            return

        pointer_x, pointer_y = root.winfo_pointerxy()
        x = root.winfo_x()
        y = root.winfo_y()
        if x <= pointer_x <= x + window_width and y <= pointer_y <= y + window_height:
            return

        hide_panel()

    def on_enter(_event=None):
        nonlocal hide_check_job
        if hide_check_job is not None:
            root.after_cancel(hide_check_job)
            hide_check_job = None
        show_panel()

    def on_leave(_event=None):
        nonlocal hide_check_job
        if panel_hidden:
            return
        if hide_check_job is not None:
            root.after_cancel(hide_check_job)
        hide_check_job = root.after(150, hide_if_outside)

    root.bind("<Enter>", on_enter, add="+")
    root.bind("<Leave>", on_leave, add="+")

    hide_button = tk.Button(
        header,
        text="—",
        command=hide_panel,
        font=("Segoe UI", 12, "bold"),
        bg=COLORS["bg"],
        fg=COLORS["text"],
        activebackground=COLORS["button_hover"],
        activeforeground=COLORS["accent_hover"],
        relief=tk.FLAT,
        bd=0,
        highlightthickness=0,
        width=3,
        cursor="hand2",
    )
    hide_button.pack(side=tk.RIGHT, padx=(0, 6))

    exit_button = make_button(panel, "Выход", on_closing, danger=True)
    exit_button.pack_forget()
    exit_button.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(4, 10))

    make_button(actions, "Анализ", on_analyze, accent=True)
    make_button(actions, "Выделить область", on_area)
    make_button(actions, "Сделать скриншот", on_screenshot)
    make_button(actions, "Настройки", on_settings)

    auto_check = tk.Checkbutton(
        actions,
        text="Авто-режим",
        variable=auto_var,
        font=("Segoe UI", 9),
        bg=COLORS["bg"],
        fg=COLORS["text"],
        activebackground=COLORS["bg"],
        activeforeground=COLORS["text"],
        selectcolor=COLORS["accent"],
        bd=0,
        highlightthickness=0,
        cursor="hand2",
    )
    auto_check.pack(anchor=tk.W, pady=(8, 2))

    root.protocol("WM_DELETE_WINDOW", on_closing)

    root.mainloop()
