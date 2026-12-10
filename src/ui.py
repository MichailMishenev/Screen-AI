#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Screen AI - Пользовательский интерфейс (tkinter)
"""

import json
import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import messagebox, ttk

from src.ai import (
    ask_gigachat,
    available_modes,
    get_balance,
    model_label,
    set_mode,
    set_model,
)
from src.tools import capture_image, copy_image_to_clipboard, run_ocr


THEMES = {
    "Тёмная": {
        "bg": "#1E1E1E",
        "panel": "#252525",
        "button": "#2D2D2D",
        "button_hover": "#3C3C3C",
        "accent": "#8B1A1A",
        "accent_hover": "#C0392B",
        "text": "#FFFFFF",
        "muted": "#9A9A9A",
        "output_bg": "#161616",
    },
    "Светлая": {
        "bg": "#F0F0F0",
        "panel": "#E4E4E4",
        "button": "#D9D9D9",
        "button_hover": "#C8C8C8",
        "accent": "#B03A3A",
        "accent_hover": "#C94F4F",
        "text": "#000000",
        "muted": "#555555",
        "output_bg": "#FFFFFF",
    },
    "Синяя": {
        "bg": "#1A2A3A",
        "panel": "#22384D",
        "button": "#2C4761",
        "button_hover": "#3A5A78",
        "accent": "#B03A3A",
        "accent_hover": "#E74C3C",
        "text": "#E0E0E0",
        "muted": "#8FA6BA",
        "output_bg": "#14212E",
    },
}

DEFAULT_THEME = "Тёмная"
DARK = dict(THEMES["Тёмная"])
COLORS = dict(THEMES[DEFAULT_THEME])

BASE_WIDTH = 250
BASE_HEIGHT = 760
MIN_SCALE = 80
MAX_SCALE = 120
DEFAULT_SCALE = 100
DEFAULT_HISTORY_LIMIT = 5
HISTORY_STEPS = (0, 1, 3, 5, 8, 10)

MODE_ICONS = {
    "Умный анализ": "✦",
    "Решение задачи": "✓",
    "Перевод": "⇄",
    "Краткий пересказ": "≡",
}

MODE_TOOLTIPS = {
    "Умный анализ": "Умный анализ",
    "Решение задачи": "Задача",
    "Перевод": "Перевод",
    "Краткий пересказ": "Пересказ",
}


class Tooltip:
    """Простая всплывающая подсказка для кнопок tkinter."""

    def __init__(self, widget, text, font=None, delay=450):
        self.widget = widget
        self.text = text
        self.font = font
        self.delay = delay
        self._job = None
        self._tip = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _cancel(self):
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None

    def _schedule(self, _event=None):
        self._cancel()
        try:
            self._job = self.widget.after(self.delay, self._show)
        except tk.TclError:
            self._job = None

    def _show(self):
        self._job = None
        try:
            if not self.widget.winfo_exists():
                return
            if self._tip is not None and self._tip.winfo_exists():
                return
        except tk.TclError:
            return

        try:
            x = self.widget.winfo_rootx() + self.widget.winfo_width() // 2
            y = (
                self.widget.winfo_rooty()
                + self.widget.winfo_height()
                + 6
            )
        except tk.TclError:
            return

        tip = tk.Toplevel(self.widget)
        tip.overrideredirect(True)
        tip.attributes("-topmost", True)
        tip.configure(bg=DARK["accent"])

        label = tk.Label(
            tip,
            text=self.text,
            font=self.font or ("Segoe UI", 8),
            bg=DARK["panel"],
            fg=DARK["text"],
            padx=8,
            pady=4,
        )
        label.pack(padx=1, pady=1)

        tip.update_idletasks()
        width = tip.winfo_width()
        screen_width = tip.winfo_screenwidth()
        x = max(0, min(x - width // 2, screen_width - width))
        tip.geometry(f"+{x}+{y}")
        self._tip = tip

    def _hide(self, _event=None):
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except tk.TclError:
                pass
            self._tip = None


def _ui_config_path():
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home()
    return base / "ScreenAI" / "ui_config.json"


def load_ui_config():
    try:
        with open(_ui_config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}

    return data if isinstance(data, dict) else {}


def save_ui_config(updates):
    path = _ui_config_path()
    data = load_ui_config()
    data.update(updates)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as e:
        print(f"Не удалось сохранить настройки интерфейса: {e}")


def load_theme():
    name = load_ui_config().get("theme")
    return name if name in THEMES else DEFAULT_THEME


def save_theme(name):
    if name in THEMES:
        save_ui_config({"theme": name})


class ScreenAIApp:
    VISIBLE_STRIP = 10
    STEALTH_HOVER_EDGE = 14
    STEALTH_ARM_DISTANCE = 90

    def __init__(self, root):
        self.root = root
        self.config = load_ui_config()

        self.current_theme = self.config.get("theme", DEFAULT_THEME)
        if self.current_theme not in THEMES:
            self.current_theme = DEFAULT_THEME
        COLORS.update(THEMES[self.current_theme])

        self.scale = self._config_int(
            "scale", DEFAULT_SCALE, MIN_SCALE, MAX_SCALE
        )
        self.auto_hide = bool(self.config.get("auto_hide", True))
        self.stealth_mode = bool(self.config.get("stealth_mode", False))

        saved_mode = self.config.get("mode", "Умный анализ")
        if saved_mode not in available_modes():
            saved_mode = "Умный анализ"
        self.mode = saved_mode
        set_mode(saved_mode)

        saved_history_limit = self._config_int(
            "chat_history_limit", DEFAULT_HISTORY_LIMIT, 0, 10
        )
        self.chat_history_limit = min(
            HISTORY_STEPS,
            key=lambda step: abs(step - saved_history_limit),
        )
        self.chat_history = []

        self.settings_window = None
        self.chat_window = None
        self.chat_canvas = None
        self.chat_messages_frame = None
        self.chat_entry = None
        self.chat_send_button = None
        self.chat_history_buttons = {}
        self.chat_history_label = None
        self.chat_sending = False

        self.mode_buttons = {}
        self.mode_tooltips = []
        self.main_history_buttons = {}
        self.main_history_label = None

        self.panel_hidden = False
        self.interaction_lock = False
        self.animation_job = None
        self.hide_check_job = None
        self._stealth_hover_job = None
        self._stealth_hover_armed = False
        self.last_answer = ""

        self._pending_config = {}
        self._save_job = None

        self._hotkey_backend = None
        self._hotkey_handle = None
        self._hotkey_listener = None
        self._hotkey_thread_id = None

        self.theme_widgets = []

        self.screen_width = root.winfo_screenwidth()
        self.screen_height = root.winfo_screenheight()

        self.window_width = self._scaled(BASE_WIDTH)
        self.window_height = self._max_window_height()
        self.current_x = self.screen_width - self.window_width
        self.current_y = max(0, (self.screen_height - self.window_height) // 2)

        self._create_fonts()

        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=COLORS["bg"])

        self._configure_styles()
        self._apply_geometry()
        self._build_panel()
        self._bind_window_events()
        self._setup_hotkey()

        root.protocol("WM_DELETE_WINDOW", self.on_closing)

    # ------------------------------------------------------------------
    # Вспомогательные методы
    # ------------------------------------------------------------------

    @staticmethod
    def _clamp(value, minimum, maximum):
        return max(minimum, min(maximum, value))

    def _config_int(self, key, default, minimum, maximum):
        try:
            value = int(self.config.get(key, default))
        except (TypeError, ValueError):
            value = default
        return self._clamp(value, minimum, maximum)

    def _scaled(self, value):
        return int(round(value * self.scale / 100))

    def _max_window_height(self):
        return min(
            self._scaled(BASE_HEIGHT),
            max(420, self.screen_height - 60),
        )

    def _hidden_x(self):
        if self.stealth_mode:
            return self.screen_width
        return self.screen_width - self.VISIBLE_STRIP

    def _font_size(self, base):
        return max(7, int(round(base * self.scale / 100)))

    def _create_fonts(self):
        self.font_title = tkfont.Font(
            root=self.root,
            family="Segoe UI",
            size=self._font_size(11),
            weight="bold",
        )
        self.font_heading = tkfont.Font(
            root=self.root,
            family="Segoe UI",
            size=self._font_size(12),
            weight="bold",
        )
        self.font_button = tkfont.Font(
            root=self.root,
            family="Segoe UI",
            size=self._font_size(10),
        )
        self.font_body = tkfont.Font(
            root=self.root,
            family="Segoe UI",
            size=self._font_size(9),
        )
        self.font_small = tkfont.Font(
            root=self.root,
            family="Segoe UI",
            size=self._font_size(8),
        )

        self._font_specs = [
            (self.font_title, 11),
            (self.font_heading, 12),
            (self.font_button, 10),
            (self.font_body, 9),
            (self.font_small, 8),
        ]

    def _update_fonts(self):
        for font, base in self._font_specs:
            font.configure(size=self._font_size(base))

    def _schedule_config_save(self, updates, delay=350):
        self._pending_config.update(updates)

        if self._save_job is not None:
            try:
                self.root.after_cancel(self._save_job)
            except tk.TclError:
                pass

        self._save_job = self.root.after(delay, self._flush_config)

    def _flush_config(self):
        self._save_job = None
        if not self._pending_config:
            return

        data = self._pending_config
        self._pending_config = {}
        save_ui_config(data)

    def _theme(self, widget, role):
        self.theme_widgets.append((widget, role))
        return widget

    def _configure_combobox_style(self, style_name, palette):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            style_name,
            fieldbackground=palette["button"],
            background=palette["button"],
            foreground=palette["text"],
            arrowcolor=palette["text"],
            bordercolor=palette["button_hover"],
            lightcolor=palette["button"],
            darkcolor=palette["button"],
            selectbackground=palette["accent"],
            selectforeground="#FFFFFF",
            padding=4,
        )

    def _configure_styles(self):
        self._configure_combobox_style("ScreenAI.TCombobox", COLORS)
        self._configure_combobox_style("Dark.TCombobox", DARK)

        self.root.option_add("*TCombobox*Listbox.background", DARK["button"])
        self.root.option_add("*TCombobox*Listbox.foreground", DARK["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", DARK["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

    def _apply_widget_theme(self, widget, role):
        if role == "bg":
            widget.configure(bg=COLORS["bg"])
        elif role == "accent_bar":
            widget.configure(bg=COLORS["accent"])
        elif role == "title":
            widget.configure(bg=COLORS["bg"], fg=COLORS["accent_hover"])
        elif role == "text":
            widget.configure(bg=COLORS["bg"], fg=COLORS["text"])
        elif role == "muted":
            widget.configure(bg=COLORS["bg"], fg=COLORS["muted"])
        elif role == "button":
            widget.configure(
                bg=COLORS["button"],
                fg=COLORS["text"],
                activebackground=COLORS["button_hover"],
                activeforeground=COLORS["text"],
            )
        elif role == "accent_button":
            widget.configure(
                bg=COLORS["accent"],
                fg="#FFFFFF",
                activebackground=COLORS["accent_hover"],
                activeforeground="#FFFFFF",
            )
        elif role == "danger_button":
            widget.configure(
                bg=COLORS["button"],
                fg=COLORS["accent_hover"],
                activebackground=COLORS["button_hover"],
                activeforeground=COLORS["accent_hover"],
            )
        elif role == "hide_button":
            widget.configure(
                bg=COLORS["bg"],
                fg=COLORS["text"],
                activebackground=COLORS["button_hover"],
                activeforeground=COLORS["accent_hover"],
            )
        elif role == "output_text":
            widget.configure(
                bg=COLORS["output_bg"],
                fg=COLORS["text"],
                insertbackground=COLORS["text"],
                selectbackground=COLORS["accent"],
            )
        elif role == "scrollbar":
            widget.configure(
                bg=COLORS["button"],
                troughcolor=COLORS["output_bg"],
                activebackground=COLORS["accent"],
            )
        elif role == "toplevel":
            widget.configure(bg=COLORS["bg"])

    def apply_theme(self, name):
        if name not in THEMES:
            name = DEFAULT_THEME

        self.current_theme = name
        COLORS.update(THEMES[name])

        for widget, role in list(self.theme_widgets):
            try:
                if widget.winfo_exists():
                    self._apply_widget_theme(widget, role)
            except tk.TclError:
                pass

        self._configure_styles()
        if self.mode_buttons:
            self._refresh_mode_buttons()
        self._refresh_history_buttons()
        self._schedule_config_save({"theme": name})

    def apply_scale(self, value):
        old_width = self.window_width
        self.scale = self._clamp(int(round(float(value))), MIN_SCALE, MAX_SCALE)
        self._update_fonts()

        self.window_width = self._scaled(BASE_WIDTH)
        self.window_height = self._max_window_height()

        docked_right = (
            self.current_x + old_width >= self.screen_width - self.VISIBLE_STRIP - 1
        )

        if self.panel_hidden:
            self.current_x = self._hidden_x()
        elif docked_right:
            self.current_x = self.screen_width - self.window_width

        self.current_x = max(
            self.VISIBLE_STRIP - self.window_width,
            min(self.current_x, self.screen_width - self.VISIBLE_STRIP),
        )
        self.current_y = max(
            0, min(self.current_y, self.screen_height - self.window_height)
        )

        self._apply_geometry()
        self._schedule_config_save({"scale": int(self.scale)})

    def _apply_geometry(self):
        self.root.geometry(
            f"{self.window_width}x{self.window_height}+{self.current_x}+{self.current_y}"
        )

    def _make_button(self, parent, text, command, accent=False, danger=False):
        role = "accent_button" if accent else ("danger_button" if danger else "button")
        background = COLORS["accent"] if accent else COLORS["button"]
        hover = COLORS["accent_hover"] if accent else COLORS["button_hover"]
        foreground = (
            "#FFFFFF"
            if accent
            else (COLORS["accent_hover"] if danger else COLORS["text"])
        )
        active_foreground = "#FFFFFF" if accent else foreground

        button = tk.Button(
            parent,
            text=text,
            command=command,
            font=self.font_button,
            bg=background,
            fg=foreground,
            activebackground=hover,
            activeforeground=active_foreground,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            anchor="w",
            padx=14,
            pady=7,
            cursor="hand2",
        )
        button.pack(fill=tk.X, pady=2)
        self._theme(button, role)

        def on_enter(_event):
            button.config(
                bg=COLORS["accent_hover"] if accent else COLORS["button_hover"]
            )

        def on_leave(_event):
            button.config(bg=COLORS["accent"] if accent else COLORS["button"])

        button.bind("<Enter>", on_enter)
        button.bind("<Leave>", on_leave)
        return button

    def _make_dark_button(self, parent, text, command, accent=False, font=None):
        background = DARK["accent"] if accent else DARK["button"]
        hover = DARK["accent_hover"] if accent else DARK["button_hover"]
        foreground = "#FFFFFF" if accent else DARK["text"]

        button = tk.Button(
            parent,
            text=text,
            command=command,
            font=font or self.font_button,
            bg=background,
            fg=foreground,
            activebackground=hover,
            activeforeground=foreground,
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=7,
            cursor="hand2",
        )
        button.bind("<Enter>", lambda _e: button.config(bg=hover))
        button.bind("<Leave>", lambda _e: button.config(bg=background))
        return button

    def _make_dark_label(self, parent, text, font=None, color=None, **kwargs):
        return tk.Label(
            parent,
            text=text,
            font=font or self.font_body,
            bg=DARK["bg"],
            fg=color or DARK["text"],
            anchor=kwargs.pop("anchor", "w"),
            justify=kwargs.pop("justify", "left"),
            **kwargs,
        )

    def _make_history_button(self, parent, value, dark=False):
        palette = DARK if dark else COLORS
        return tk.Button(
            parent,
            text=str(value),
            command=lambda v=value: self._set_history_limit(v),
            font=self.font_small,
            bg=palette["button"],
            fg=palette["text"],
            activebackground=palette["button_hover"],
            activeforeground=palette["text"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            width=2,
            padx=2,
            pady=2,
            cursor="hand2",
        )

    def _build_history_row(self, parent, dark=False):
        palette = DARK if dark else COLORS
        frame = tk.Frame(parent, bg=palette["bg"])
        label = tk.Label(
            frame,
            text="История:",
            font=self.font_small,
            bg=palette["bg"],
            fg=palette["muted"],
            anchor="w",
        )
        label.pack(side=tk.LEFT)

        buttons = {}
        for value in HISTORY_STEPS:
            button = self._make_history_button(frame, value, dark)
            button.pack(side=tk.LEFT, padx=(2, 0))
            buttons[value] = button

        if not dark:
            self._theme(frame, "bg")
            self._theme(label, "muted")

        return frame, buttons, label

    def _refresh_history_buttons(self):
        targets = (
            (self.main_history_buttons, False),
            (self.chat_history_buttons, True),
        )
        for buttons, dark in targets:
            palette = DARK if dark else COLORS
            for value, button in buttons.items():
                selected = value == self.chat_history_limit
                background = (
                    palette["accent"] if selected else palette["button"]
                )
                active_background = (
                    palette["accent_hover"]
                    if selected
                    else palette["button_hover"]
                )
                foreground = "#FFFFFF" if selected else palette["text"]
                try:
                    button.config(
                        bg=background,
                        fg=foreground,
                        activebackground=active_background,
                        activeforeground=foreground,
                    )
                except tk.TclError:
                    pass

        if self.main_history_label is not None:
            try:
                self.main_history_label.config(
                    text=f"История ({self.chat_history_limit}):"
                )
            except tk.TclError:
                pass
        if self.chat_history_label is not None:
            try:
                self.chat_history_label.config(
                    text=f"История ({self.chat_history_limit} сообщ.):"
                )
            except tk.TclError:
                pass

    def _set_history_limit(self, limit):
        try:
            limit = int(limit)
        except (TypeError, ValueError):
            return

        limit = min(HISTORY_STEPS, key=lambda step: abs(step - limit))
        self.chat_history_limit = self._clamp(limit, 0, 10)
        self._refresh_history_buttons()
        self._schedule_config_save(
            {"chat_history_limit": self.chat_history_limit}
        )

    def _make_draggable(self, window, *handles):
        offset = {"x": 0, "y": 0}

        def start(event):
            offset["x"] = event.x_root - window.winfo_x()
            offset["y"] = event.y_root - window.winfo_y()

        def move(event):
            x = event.x_root - offset["x"]
            y = event.y_root - offset["y"]
            x = max(-window.winfo_width() + 40, min(x, self.screen_width - 40))
            y = max(0, min(y, self.screen_height - 40))
            window.geometry(f"+{x}+{y}")

        for handle in handles:
            handle.bind("<Button-1>", start)
            handle.bind("<B1-Motion>", move)

    def _dialog_position(self, width, height):
        x = self.current_x - width - 16
        if x < 0:
            x = self.current_x + self.window_width + 16
            x = min(x, self.screen_width - width)
        x = max(0, x)
        y = max(0, min(self.current_y, self.screen_height - height - 20))
        return x, y

    def _dialogs_open(self):
        for window in (self.settings_window, self.chat_window):
            try:
                if window is not None and window.winfo_exists():
                    return True
            except tk.TclError:
                continue
        return False

    def _copy_text(self, text, button=None):
        if not text:
            return

        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
        except tk.TclError:
            return

        if button is not None:
            try:
                original = button.cget("text")
                button.config(text="Готово")

                def restore():
                    try:
                        if button.winfo_exists():
                            button.config(text=original)
                    except tk.TclError:
                        pass

                self.root.after(1200, restore)
            except tk.TclError:
                pass

    # ------------------------------------------------------------------
    # Главная панель
    # ------------------------------------------------------------------

    def _build_panel(self):
        root = self.root

        self._theme(root, "bg")

        accent_bar = self._theme(
            tk.Frame(root, bg=COLORS["accent"], width=4), "accent_bar"
        )
        accent_bar.pack(side=tk.LEFT, fill=tk.Y)

        panel = self._theme(tk.Frame(root, bg=COLORS["bg"]), "bg")
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        header = self._theme(tk.Frame(panel, bg=COLORS["bg"], height=42), "bg")
        header.pack(fill=tk.X)
        header.pack_propagate(False)

        title_label = self._theme(
            tk.Label(
                header,
                text="Screen AI",
                font=self.font_title,
                bg=COLORS["bg"],
                fg=COLORS["accent_hover"],
            ),
            "title",
        )
        title_label.pack(side=tk.LEFT, padx=14)

        drag_handle = self._theme(
            tk.Label(
                header,
                text="⋮⋮",
                font=self.font_small,
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                cursor="fleur",
            ),
            "muted",
        )
        drag_handle.pack(side=tk.LEFT)

        hide_button = self._theme(
            tk.Button(
                header,
                text="—",
                command=self.hide_panel,
                font=self.font_heading,
                bg=COLORS["bg"],
                fg=COLORS["text"],
                activebackground=COLORS["button_hover"],
                activeforeground=COLORS["accent_hover"],
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                width=3,
                cursor="hand2",
            ),
            "hide_button",
        )
        hide_button.pack(side=tk.RIGHT, padx=(0, 6))

        header_separator = self._theme(
            tk.Frame(panel, bg=COLORS["accent"], height=2), "accent_bar"
        )
        header_separator.pack(fill=tk.X, padx=10)

        mode_bar = self._theme(tk.Frame(panel, bg=COLORS["bg"]), "bg")
        mode_bar.pack(fill=tk.X, padx=10, pady=(9, 2))

        for column, mode_name in enumerate(available_modes()):
            mode_bar.grid_columnconfigure(column, weight=1, uniform="mode")
            button = tk.Button(
                mode_bar,
                text=MODE_ICONS.get(mode_name, mode_name[:1]),
                command=lambda name=mode_name: self._select_mode(name),
                font=self.font_button,
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                padx=2,
                pady=5,
                cursor="hand2",
            )
            button.grid(
                row=0,
                column=column,
                sticky="ew",
                padx=(0 if column == 0 else 4, 0),
            )
            self.mode_buttons[mode_name] = button
            self.mode_tooltips.append(
                Tooltip(
                    button,
                    MODE_TOOLTIPS.get(mode_name, mode_name),
                    font=self.font_small,
                )
            )

        self._refresh_mode_buttons()

        actions = self._theme(tk.Frame(panel, bg=COLORS["bg"]), "bg")
        actions.pack(fill=tk.X, padx=10, pady=(6, 2))

        self.status_label = self._theme(
            tk.Label(
                panel,
                text="Готов",
                font=self.font_small,
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                anchor=tk.W,
            ),
            "muted",
        )
        self.status_label.pack(fill=tk.X, padx=14, pady=(2, 0))

        answer_header = self._theme(tk.Frame(panel, bg=COLORS["bg"]), "bg")
        answer_header.pack(fill=tk.X, padx=10, pady=(6, 0))

        answer_title = self._theme(
            tk.Label(
                answer_header,
                text="Ответ",
                font=self.font_small,
                bg=COLORS["bg"],
                fg=COLORS["muted"],
                anchor=tk.W,
            ),
            "muted",
        )
        answer_title.pack(side=tk.LEFT)

        self.copy_answer_button = tk.Button(
            answer_header,
            text="Копировать",
            command=self._copy_answer,
            font=self.font_small,
            bg=COLORS["button"],
            fg=COLORS["muted"],
            activebackground=COLORS["button_hover"],
            activeforeground=COLORS["text"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=8,
            pady=2,
            cursor="hand2",
        )
        self.copy_answer_button.pack(side=tk.RIGHT)
        self._theme(self.copy_answer_button, "button")

        output_frame = self._theme(tk.Frame(panel, bg=COLORS["bg"]), "bg")
        output_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 6))
        output_frame.grid_rowconfigure(0, weight=1)
        output_frame.grid_columnconfigure(0, weight=1)

        self.answer_text = self._theme(
            tk.Text(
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
                font=self.font_body,
            ),
            "output_text",
        )
        self.answer_text.grid(row=0, column=0, sticky="nsew")

        answer_scrollbar = self._theme(
            tk.Scrollbar(
                output_frame,
                orient=tk.VERTICAL,
                command=self.answer_text.yview,
                width=10,
                bg=COLORS["button"],
                troughcolor=COLORS["output_bg"],
                activebackground=COLORS["accent"],
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
            ),
            "scrollbar",
        )
        answer_scrollbar.grid(row=0, column=1, sticky="ns")
        self.answer_text.config(yscrollcommand=answer_scrollbar.set)

        history_row, self.main_history_buttons, self.main_history_label = (
            self._build_history_row(panel)
        )
        history_row.pack(fill=tk.X, padx=10, pady=(0, 2))
        self._refresh_history_buttons()

        exit_button = self._make_button(
            panel, "Выход", self.on_closing, danger=True
        )
        exit_button.pack_forget()
        exit_button.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=(4, 10))

        self._make_button(actions, "Анализ всего экрана", self.on_analyze, accent=True)
        self._make_button(actions, "Анализ области", self.on_area)
        self._make_button(actions, "Быстрый скрин", self.on_quick_screenshot)
        self._make_button(actions, "Чат", self.open_chat)
        self._make_button(actions, "Настройки", self.open_settings)

        self.header = header
        self.title_label = title_label
        self.drag_handle = drag_handle

    def _bind_window_events(self):
        self.header.bind("<Button-1>", self._start_drag)
        self.header.bind("<B1-Motion>", self._do_drag)
        self.title_label.bind("<Button-1>", self._start_drag)
        self.title_label.bind("<B1-Motion>", self._do_drag)
        self.drag_handle.bind("<Button-1>", self._start_drag)
        self.drag_handle.bind("<B1-Motion>", self._do_drag)

        self.root.bind("<Enter>", self.on_enter, add="+")
        self.root.bind("<Leave>", self.on_leave, add="+")

    # ------------------------------------------------------------------
    # Режимы и ответ
    # ------------------------------------------------------------------

    def _select_mode(self, name):
        if name not in available_modes():
            return

        self.mode = name
        set_mode(name)
        self.status_label.config(text=f"Режим: {name}")
        self._refresh_mode_buttons()
        self._schedule_config_save({"mode": name})

    def _refresh_mode_buttons(self):
        for mode_name, button in self.mode_buttons.items():
            try:
                if mode_name == self.mode:
                    background = COLORS["accent"]
                    hover = COLORS["accent_hover"]
                    foreground = "#FFFFFF"
                else:
                    background = COLORS["button"]
                    hover = COLORS["button_hover"]
                    foreground = COLORS["text"]

                button.config(
                    bg=background,
                    fg=foreground,
                    activebackground=hover,
                    activeforeground=foreground,
                )
            except tk.TclError:
                pass

    def _set_answer(self, text):
        self.last_answer = text
        self.answer_text.config(state=tk.NORMAL)
        self.answer_text.delete("1.0", tk.END)
        self.answer_text.insert("1.0", text)
        self.answer_text.config(state=tk.DISABLED)
        self.answer_text.see("1.0")

    def _copy_answer(self):
        self._copy_text(self.last_answer, button=self.copy_answer_button)
        if self.last_answer:
            self.status_label.config(text="Ответ скопирован")

    def run_analysis(self, image=None):
        self._set_answer("Думаю...")
        self.status_label.config(text="Анализ...")

        mode = self.mode
        source_label = "Анализ области" if image is not None else "Анализ экрана"

        def show_result(answer, status, ocr_text=None, origin=source_label):
            self._set_answer(answer)
            self.status_label.config(text=status)

            if ocr_text is not None and not answer.startswith("Ошибка"):
                self._add_history_message(
                    "user",
                    f"{origin}\n\nРаспознанный текст:\n{ocr_text}",
                )
                self._add_history_message("assistant", answer)

        def worker():
            try:
                source = image if image is not None else capture_image()
                text = run_ocr(source)
                if not text.strip():
                    self.root.after(
                        0,
                        lambda: show_result(
                            "Текст на экране не распознан.", "Готово"
                        ),
                    )
                    return

                answer = ask_gigachat(text, mode=mode)
                print(answer)
                status = "Ошибка" if answer.startswith("Ошибка") else "Готово"
                self.root.after(
                    0,
                    lambda a=answer, s=status, t=text: show_result(a, s, t),
                )
            except Exception as e:
                print(f"Ошибка анализа: {e}")
                error_message = f"Ошибка: {e}"
                self.root.after(
                    0, lambda m=error_message: show_result(m, "Ошибка")
                )

        threading.Thread(target=worker, daemon=True).start()

    def on_analyze(self):
        self.run_analysis()

    def on_area(self):
        self.select_region(self.run_analysis)

    def on_quick_screenshot(self):
        def copy_image(image):
            try:
                copy_image_to_clipboard(image)
            except Exception as e:
                print(f"Ошибка копирования в буфер: {e}")
                self.status_label.config(text="Ошибка копирования")
                messagebox.showerror(
                    "Screen AI",
                    f"Не удалось скопировать изображение:\n{e}",
                    parent=self.root,
                )
                return

            self.status_label.config(text="Скриншот скопирован в буфер!")

        self.select_region(copy_image)

    # ------------------------------------------------------------------
    # Выделение области
    # ------------------------------------------------------------------

    def select_region(self, on_selected):
        if self.interaction_lock:
            return

        if self.hide_check_job is not None:
            self.root.after_cancel(self.hide_check_job)
            self.hide_check_job = None

        self.interaction_lock = True
        self.root.withdraw()

        overlay = tk.Toplevel(self.root)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.attributes("-alpha", 0.3)
        overlay.configure(bg="black")
        overlay.geometry(f"{self.screen_width}x{self.screen_height}+0+0")

        canvas = tk.Canvas(
            overlay, bg="black", highlightthickness=0, cursor="cross"
        )
        canvas.pack(fill=tk.BOTH, expand=True)
        canvas.create_text(
            self.screen_width // 2,
            40,
            text="Выделите область мышкой. Esc — отмена",
            fill="#FFFFFF",
            font=(self.font_heading.actual("family"), 14, "bold"),
        )

        start = {"x": 0, "y": 0}
        rect = {"id": None}
        finished = {"value": False}

        def release_lock():
            self.interaction_lock = False

        def restore_window():
            self.root.deiconify()
            self.root.after(800, release_lock)

        def finish(capture_region=None):
            if finished["value"]:
                return
            finished["value"] = True

            try:
                overlay.destroy()
            except tk.TclError:
                pass

            if capture_region is None:
                restore_window()
                return

            def capture_and_process():
                try:
                    image = capture_image(monitor=capture_region)
                except Exception as e:
                    print(f"Ошибка скриншота области: {e}")
                    restore_window()
                    self.status_label.config(text="Ошибка")
                    messagebox.showerror(
                        "Screen AI",
                        f"Не удалось сделать скриншот:\n{e}",
                        parent=self.root,
                    )
                    return

                restore_window()
                on_selected(image)

            self.root.after(60, capture_and_process)

        def on_press(event):
            start["x"], start["y"] = event.x, event.y
            if rect["id"] is not None:
                canvas.delete(rect["id"])
            rect["id"] = canvas.create_rectangle(
                event.x,
                event.y,
                event.x,
                event.y,
                outline="#FF4D4D",
                width=2,
                fill="#8B1A1A",
            )

        def on_drag(event):
            if rect["id"] is not None:
                canvas.coords(
                    rect["id"], start["x"], start["y"], event.x, event.y
                )

        def on_release(event):
            x1, y1 = start["x"], start["y"]
            x2, y2 = event.x, event.y

            left = min(x1, x2)
            top = min(y1, y2)
            width = abs(x2 - x1)
            height = abs(y2 - y1)

            if width < 5 or height < 5:
                finish()
                return

            region = {
                "left": left,
                "top": top,
                "width": width,
                "height": height,
            }
            finish(capture_region=region)

        def on_escape(_event=None):
            finish()

        canvas.bind("<ButtonPress-1>", on_press)
        canvas.bind("<B1-Motion>", on_drag)
        canvas.bind("<ButtonRelease-1>", on_release)
        overlay.bind("<Escape>", on_escape)
        overlay.focus_force()

    # ------------------------------------------------------------------
    # Авто-скрытие и перетаскивание
    # ------------------------------------------------------------------

    def _start_drag(self, event):
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None
        self._drag_offset_x = event.x_root - self.current_x
        self._drag_offset_y = event.y_root - self.current_y

    def _do_drag(self, event):
        self.current_x = event.x_root - self._drag_offset_x
        self.current_y = event.y_root - self._drag_offset_y
        self.current_x = max(
            self.VISIBLE_STRIP - self.window_width,
            min(self.current_x, self.screen_width - self.VISIBLE_STRIP),
        )
        self.current_y = max(
            0, min(self.current_y, self.screen_height - 60)
        )
        self._apply_geometry()

    def _animate_to(self, target_x):
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None

        def step():
            distance = target_x - self.current_x
            if abs(distance) <= 10:
                self.current_x = target_x
                self._apply_geometry()
                self.animation_job = None
                return

            self.current_x += 10 if distance > 0 else -10
            self._apply_geometry()
            self.animation_job = self.root.after(8, step)

        step()

    def hide_panel(self, _event=None):
        if self.panel_hidden:
            return
        if self.animation_job is not None:
            self.root.after_cancel(self.animation_job)
            self.animation_job = None
        self.panel_hidden = True
        self._animate_to(self._hidden_x())
        if self.stealth_mode:
            self._start_stealth_hover_watch()

    def show_panel(self, _event=None):
        if not self.panel_hidden:
            return
        self._stop_stealth_hover_watch()
        self.panel_hidden = False
        self._animate_to(self.screen_width - self.window_width)

    def _start_stealth_hover_watch(self):
        if not self.stealth_mode:
            return
        self._stealth_hover_armed = False
        if self._stealth_hover_job is None:
            self._stealth_hover_job = self.root.after(
                120, self._check_stealth_hover
            )

    def _stop_stealth_hover_watch(self):
        if self._stealth_hover_job is not None:
            try:
                self.root.after_cancel(self._stealth_hover_job)
            except tk.TclError:
                pass
            self._stealth_hover_job = None
        self._stealth_hover_armed = False

    def _check_stealth_hover(self):
        self._stealth_hover_job = None
        if not self.panel_hidden or not self.stealth_mode:
            return
        if self.interaction_lock or self._dialogs_open():
            self._stealth_hover_job = self.root.after(
                200, self._check_stealth_hover
            )
            return

        try:
            pointer_x, pointer_y = self.root.winfo_pointerxy()
        except tk.TclError:
            return

        if not self._stealth_hover_armed:
            if pointer_x < self.screen_width - self.STEALTH_ARM_DISTANCE:
                self._stealth_hover_armed = True

        in_edge_zone = pointer_x >= self.screen_width - self.STEALTH_HOVER_EDGE
        in_vertical_zone = (
            self.current_y
            <= pointer_y
            <= self.current_y + self.window_height
        )

        if self._stealth_hover_armed and in_edge_zone and in_vertical_zone:
            self.show_panel()
            return

        self._stealth_hover_job = self.root.after(
            120, self._check_stealth_hover
        )

    def hide_if_outside(self):
        self.hide_check_job = None
        if self.panel_hidden or self.interaction_lock or self._dialogs_open():
            return
        if not self.auto_hide:
            return

        pointer_x, pointer_y = self.root.winfo_pointerxy()
        x = self.root.winfo_x()
        y = self.root.winfo_y()
        if (
            x <= pointer_x <= x + self.window_width
            and y <= pointer_y <= y + self.window_height
        ):
            return

        self.hide_panel()

    def on_enter(self, _event=None):
        if self.hide_check_job is not None:
            self.root.after_cancel(self.hide_check_job)
            self.hide_check_job = None
        if self.interaction_lock:
            return
        self.show_panel()

    def on_leave(self, _event=None):
        if (
            self.panel_hidden
            or self.interaction_lock
            or self._dialogs_open()
            or not self.auto_hide
        ):
            return
        if self.hide_check_job is not None:
            self.root.after_cancel(self.hide_check_job)
        self.hide_check_job = self.root.after(150, self.hide_if_outside)

    # ------------------------------------------------------------------
    # Настройки
    # ------------------------------------------------------------------

    def _close_settings(self):
        if self.settings_window is not None:
            try:
                self.settings_window.destroy()
            except tk.TclError:
                pass
        self.settings_window = None
        self.interaction_lock = False

    def open_settings(self):
        if self.settings_window is not None:
            try:
                if self.settings_window.winfo_exists():
                    self._close_settings()
                    return
            except tk.TclError:
                pass
            self.settings_window = None

        if self.hide_check_job is not None:
            self.root.after_cancel(self.hide_check_job)
            self.hide_check_job = None

        self.interaction_lock = True

        window = tk.Toplevel(self.root)
        self.settings_window = window
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.configure(bg=DARK["bg"])
        window.resizable(False, False)

        width, height = 390, 665
        x, y = self._dialog_position(width, height)
        window.geometry(f"{width}x{height}+{x}+{y}")

        titlebar = tk.Frame(window, bg=DARK["bg"], height=40)
        titlebar.pack(fill=tk.X)
        titlebar.pack_propagate(False)

        title = tk.Label(
            titlebar,
            text="Настройки",
            font=self.font_heading,
            bg=DARK["bg"],
            fg=DARK["accent_hover"],
            anchor="w",
        )
        title.pack(side=tk.LEFT, padx=14)

        close_button = tk.Button(
            titlebar,
            text="✕",
            command=self._close_settings,
            font=self.font_body,
            bg=DARK["bg"],
            fg=DARK["muted"],
            activebackground=DARK["button_hover"],
            activeforeground=DARK["text"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            width=3,
            cursor="hand2",
        )
        close_button.pack(side=tk.RIGHT, padx=6)

        tk.Frame(window, bg=DARK["accent"], height=2).pack(fill=tk.X)

        content = tk.Frame(window, bg=DARK["bg"])
        content.pack(fill=tk.BOTH, expand=True, padx=16, pady=(10, 14))

        self._make_dark_label(content, "Тема оформления").pack(fill=tk.X)
        theme_var = tk.StringVar(value=self.current_theme)
        theme_combo = ttk.Combobox(
            content,
            textvariable=theme_var,
            values=list(THEMES.keys()),
            state="readonly",
            style="Dark.TCombobox",
            font=self.font_body,
        )
        theme_combo.pack(fill=tk.X, pady=(4, 12))

        def on_theme_selected(_event=None):
            name = theme_var.get()
            if name in THEMES:
                self.apply_theme(name)

        theme_combo.bind("<<ComboboxSelected>>", on_theme_selected)

        self._make_dark_label(content, "Модель GigaChat").pack(fill=tk.X)
        model_var = tk.StringVar(value=model_label())
        model_combo = ttk.Combobox(
            content,
            textvariable=model_var,
            values=["GigaChat-2", "GigaChat-Pro", "GigaChat-Max"],
            state="readonly",
            style="Dark.TCombobox",
            font=self.font_body,
        )
        model_combo.pack(fill=tk.X, pady=(4, 12))

        def on_model_selected(_event=None):
            set_model(model_var.get())

        model_combo.bind("<<ComboboxSelected>>", on_model_selected)

        auto_var = tk.BooleanVar(value=self.auto_hide)

        def on_auto_hide():
            self.auto_hide = bool(auto_var.get())
            if not self.auto_hide and self.panel_hidden:
                self.show_panel()
            self._schedule_config_save({"auto_hide": self.auto_hide})

        check = tk.Checkbutton(
            content,
            text="Авто-скрытие виджета",
            variable=auto_var,
            command=on_auto_hide,
            font=self.font_body,
            bg=DARK["bg"],
            fg=DARK["text"],
            selectcolor=DARK["output_bg"],
            activebackground=DARK["bg"],
            activeforeground=DARK["text"],
            highlightthickness=0,
            bd=0,
            anchor="w",
            cursor="hand2",
        )
        check.pack(fill=tk.X)
        self._make_dark_label(
            content,
            "Виджет уезжает за край экрана и появляется при наведении мыши.",
            font=self.font_small,
            color=DARK["muted"],
            wraplength=340,
        ).pack(fill=tk.X, pady=(0, 12))

        stealth_var = tk.BooleanVar(value=self.stealth_mode)

        def on_stealth_mode():
            self.stealth_mode = bool(stealth_var.get())
            if self.panel_hidden:
                self.current_x = self._hidden_x()
                self._apply_geometry()
                if self.stealth_mode:
                    self._start_stealth_hover_watch()
                else:
                    self._stop_stealth_hover_watch()
            self._schedule_config_save(
                {"stealth_mode": self.stealth_mode}
            )

        stealth_check = tk.Checkbutton(
            content,
            text="Невидимый виджет (Стелс-режим)",
            variable=stealth_var,
            command=on_stealth_mode,
            font=self.font_body,
            bg=DARK["bg"],
            fg=DARK["text"],
            selectcolor=DARK["output_bg"],
            activebackground=DARK["bg"],
            activeforeground=DARK["text"],
            highlightthickness=0,
            bd=0,
            anchor="w",
            cursor="hand2",
        )
        stealth_check.pack(fill=tk.X)
        self._make_dark_label(
            content,
            "Виджет полностью уходит за экран. Наведите мышь на правый край "
            "на уровне виджета или нажмите Ctrl+Shift+S.",
            font=self.font_small,
            color=DARK["muted"],
            wraplength=340,
        ).pack(fill=tk.X, pady=(0, 12))

        scale_header = tk.Frame(content, bg=DARK["bg"])
        scale_header.pack(fill=tk.X)

        self._make_dark_label(scale_header, "Размер виджета").pack(side=tk.LEFT)
        scale_value = tk.StringVar(value=f"{int(self.scale)}%")
        scale_value_label = tk.Label(
            scale_header,
            textvariable=scale_value,
            font=self.font_small,
            bg=DARK["bg"],
            fg=DARK["accent_hover"],
        )
        scale_value_label.pack(side=tk.RIGHT)

        def on_scale_changed(value):
            percent = self._clamp(int(round(float(value))), MIN_SCALE, MAX_SCALE)
            scale_value.set(f"{percent}%")
            self.apply_scale(percent)

        scale = tk.Scale(
            content,
            from_=MIN_SCALE,
            to=MAX_SCALE,
            orient=tk.HORIZONTAL,
            showvalue=False,
            command=on_scale_changed,
            bg=DARK["bg"],
            fg=DARK["text"],
            troughcolor=DARK["output_bg"],
            activebackground=DARK["accent"],
            highlightthickness=0,
            bd=0,
            sliderrelief=tk.FLAT,
            font=self.font_small,
        )
        scale.set(int(self.scale))
        scale.pack(fill=tk.X, pady=(2, 2))

        self._make_dark_label(
            content,
            "Панель перерисовывается под выбранный масштаб.",
            font=self.font_small,
            color=DARK["muted"],
        ).pack(fill=tk.X, pady=(0, 10))

        tk.Frame(content, bg=DARK["button_hover"], height=1).pack(
            fill=tk.X, pady=(0, 10)
        )

        balance_frame = tk.Frame(content, bg=DARK["bg"])
        balance_frame.pack(fill=tk.BOTH, expand=True)

        def set_balance_text(text):
            balance_text.config(state=tk.NORMAL)
            balance_text.delete("1.0", tk.END)
            balance_text.insert("1.0", text)
            balance_text.config(state=tk.DISABLED)

        def on_check_balance():
            set_balance_text("Проверяю баланс...")
            balance_button.config(state=tk.DISABLED, text="Проверяю...")

            def worker():
                result = get_balance()

                def done():
                    if not window.winfo_exists():
                        return
                    set_balance_text(result)
                    balance_button.config(
                        state=tk.NORMAL, text="Проверить баланс токенов"
                    )

                try:
                    window.after(0, done)
                except tk.TclError:
                    pass

            threading.Thread(target=worker, daemon=True).start()

        balance_button = self._make_dark_button(
            balance_frame,
            "Проверить баланс токенов",
            on_check_balance,
        )
        balance_button.pack(fill=tk.X, pady=(0, 8))

        balance_text = tk.Text(
            balance_frame,
            height=6,
            wrap=tk.WORD,
            state=tk.DISABLED,
            bg=DARK["output_bg"],
            fg=DARK["text"],
            insertbackground=DARK["text"],
            selectbackground=DARK["accent"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=8,
            pady=8,
            font=self.font_small,
        )
        balance_text.pack(fill=tk.BOTH, expand=True)

        set_balance_text("Нажмите «Проверить баланс токенов».")

        self._make_draggable(window, titlebar, title)
        window.bind("<Escape>", lambda _e: self._close_settings())

        try:
            window.focus_force()
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Мини-чат
    # ------------------------------------------------------------------

    def _close_chat(self):
        if self.chat_window is not None:
            try:
                self.chat_window.destroy()
            except tk.TclError:
                pass
        self.chat_window = None
        self.chat_canvas = None
        self.chat_messages_frame = None
        self.chat_entry = None
        self.chat_send_button = None
        self.chat_history_buttons = {}
        self.chat_history_label = None
        self.chat_sending = False

    def open_chat(self):
        if self.chat_window is not None:
            try:
                if self.chat_window.winfo_exists():
                    self._close_chat()
                    return
            except tk.TclError:
                pass
            self.chat_window = None

        window = tk.Toplevel(self.root)
        self.chat_window = window
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        window.configure(bg=DARK["bg"])
        window.resizable(False, False)

        width, height = 380, 540
        x, y = self._dialog_position(width, height)
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.protocol("WM_DELETE_WINDOW", self._close_chat)

        titlebar = tk.Frame(window, bg=DARK["bg"], height=40)
        titlebar.pack(fill=tk.X)
        titlebar.pack_propagate(False)

        title = tk.Label(
            titlebar,
            text="Чат с GigaChat",
            font=self.font_heading,
            bg=DARK["bg"],
            fg=DARK["accent_hover"],
            anchor="w",
        )
        title.pack(side=tk.LEFT, padx=14)

        close_button = tk.Button(
            titlebar,
            text="✕",
            command=self._close_chat,
            font=self.font_body,
            bg=DARK["bg"],
            fg=DARK["muted"],
            activebackground=DARK["button_hover"],
            activeforeground=DARK["text"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            width=3,
            cursor="hand2",
        )
        close_button.pack(side=tk.RIGHT, padx=6)

        tk.Frame(window, bg=DARK["accent"], height=2).pack(fill=tk.X)

        body = tk.Frame(window, bg=DARK["output_bg"])
        body.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(
            body,
            bg=DARK["output_bg"],
            highlightthickness=0,
            bd=0,
        )
        scrollbar = tk.Scrollbar(
            body,
            orient=tk.VERTICAL,
            command=canvas.yview,
            width=10,
            bg=DARK["button"],
            troughcolor=DARK["output_bg"],
            activebackground=DARK["accent"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
        )
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.configure(yscrollcommand=scrollbar.set)

        messages_frame = tk.Frame(canvas, bg=DARK["output_bg"])
        messages_window = canvas.create_window(
            (0, 0), window=messages_frame, anchor="nw"
        )

        def on_messages_configure(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def on_canvas_configure(event):
            canvas.itemconfigure(messages_window, width=event.width)

        messages_frame.bind("<Configure>", on_messages_configure)
        canvas.bind("<Configure>", on_canvas_configure)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")

        window.bind("<MouseWheel>", on_mousewheel)

        history_row, self.chat_history_buttons, self.chat_history_label = (
            self._build_history_row(window, dark=True)
        )
        history_row.pack(fill=tk.X, padx=10, pady=(0, 4))
        self._refresh_history_buttons()

        input_frame = tk.Frame(window, bg=DARK["bg"])
        input_frame.pack(fill=tk.X, padx=10, pady=(8, 4))

        entry = tk.Entry(
            input_frame,
            bg=DARK["output_bg"],
            fg=DARK["text"],
            insertbackground=DARK["text"],
            selectbackground=DARK["accent"],
            selectforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            highlightthickness=1,
            highlightbackground=DARK["button_hover"],
            highlightcolor=DARK["accent"],
            font=self.font_body,
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 6))

        send_button = self._make_dark_button(
            input_frame, "Отправить", self.send_chat, accent=True
        )
        send_button.pack(side=tk.RIGHT)

        entry.bind("<Return>", self.send_chat)

        self.chat_canvas = canvas
        self.chat_messages_frame = messages_frame
        self.chat_entry = entry
        self.chat_send_button = send_button

        for role, text in list(self.chat_history):
            self._append_chat_message(role, text)
        self._scroll_chat_bottom()

        self._make_draggable(window, titlebar, title)
        window.bind("<Escape>", lambda _e: self._close_chat())

        try:
            entry.focus_force()
        except tk.TclError:
            pass

    def _add_history_message(self, role, text):
        self.chat_history.append((role, text))

        if self.chat_window is None or self.chat_messages_frame is None:
            return

        try:
            if (
                self.chat_window.winfo_exists()
                and self.chat_messages_frame.winfo_exists()
            ):
                self._append_chat_message(role, text)
        except tk.TclError:
            pass

    def _append_chat_message(self, role, text):
        if self.chat_messages_frame is None:
            return None
        if not self.chat_messages_frame.winfo_exists():
            return None

        is_user = role == "user"
        is_analysis = is_user and text.startswith(("Анализ экрана", "Анализ области"))
        block = tk.Frame(self.chat_messages_frame, bg=DARK["output_bg"])
        block.pack(fill=tk.X, padx=8, pady=5)

        role_label = tk.Label(
            block,
            text=("Анализ" if is_analysis else "Вы") if is_user else "GigaChat",
            font=self.font_small,
            bg=DARK["output_bg"],
            fg=DARK["muted"],
            anchor="e" if is_user else "w",
        )
        role_label.pack(fill=tk.X, pady=(0, 2))

        row = tk.Frame(block, bg=DARK["output_bg"])
        row.pack(fill=tk.X)

        bubble_bg = DARK["accent"] if is_user else DARK["button"]
        bubble_fg = "#FFFFFF" if is_user else DARK["text"]

        bubble = tk.Frame(row, bg=bubble_bg)
        label = tk.Label(
            bubble,
            text=text,
            wraplength=240,
            justify=tk.LEFT,
            bg=bubble_bg,
            fg=bubble_fg,
            font=self.font_body,
            padx=10,
            pady=8,
        )
        label.pack()

        copy_button = tk.Button(
            row,
            text="Копировать",
            font=self.font_small,
            bg=DARK["button"],
            fg=DARK["muted"],
            activebackground=DARK["button_hover"],
            activeforeground=DARK["text"],
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=6,
            pady=2,
            cursor="hand2",
        )

        if is_user:
            bubble.pack(side=tk.RIGHT)
            copy_button.pack(side=tk.RIGHT, padx=(0, 6), anchor="n")
        else:
            bubble.pack(side=tk.LEFT)
            copy_button.pack(side=tk.LEFT, padx=(6, 0), anchor="n")

        copy_button.config(
            command=lambda: self._copy_text(
                label.cget("text"), button=copy_button
            )
        )

        self._scroll_chat_bottom()

        return {"block": block, "label": label, "copy_button": copy_button}

    def _update_chat_message(self, message, text):
        if not message:
            return False
        try:
            label = message["label"]
            if not label.winfo_exists():
                return False
            if text.startswith("Ошибка"):
                label.config(fg="#FF6B6B")
            label.config(text=text)
            return True
        except (tk.TclError, KeyError):
            return False

    def _scroll_chat_bottom(self):
        if self.chat_canvas is None:
            return
        try:
            if self.chat_canvas.winfo_exists():
                self.chat_canvas.update_idletasks()
                self.chat_canvas.yview_moveto(1.0)
        except tk.TclError:
            pass

    def send_chat(self, _event=None):
        if self.chat_sending:
            return "break"
        if self.chat_entry is None or self.chat_window is None:
            return "break"

        try:
            if not self.chat_entry.winfo_exists():
                return "break"
            question = self.chat_entry.get().strip()
        except tk.TclError:
            return "break"

        if not question:
            return "break"

        self.chat_entry.delete(0, tk.END)
        self.chat_sending = True
        try:
            self.chat_send_button.config(state=tk.DISABLED, text="...")
        except tk.TclError:
            pass

        limit = self.chat_history_limit
        past = list(self.chat_history[-limit:]) if limit > 0 else []

        self._add_history_message("user", question)
        placeholder = self._append_chat_message("assistant", "Думаю...")

        mode = self.mode

        def worker():
            try:
                answer = ask_gigachat(question, mode=mode, history=past)
            except Exception as e:
                answer = f"Ошибка: {e}"

            def done():
                rendered = self._update_chat_message(placeholder, answer)

                if not answer.startswith("Ошибка"):
                    self.chat_history.append(("assistant", answer))

                if not rendered:
                    try:
                        if (
                            self.chat_window is not None
                            and self.chat_window.winfo_exists()
                            and self.chat_messages_frame is not None
                            and self.chat_messages_frame.winfo_exists()
                        ):
                            self._append_chat_message("assistant", answer)
                    except tk.TclError:
                        pass

                self._set_answer(answer)
                self.status_label.config(
                    text="Ошибка" if answer.startswith("Ошибка") else "Готово"
                )

                self.chat_sending = False
                try:
                    self.chat_send_button.config(
                        state=tk.NORMAL, text="Отправить"
                    )
                except tk.TclError:
                    pass
                self._scroll_chat_bottom()

            try:
                self.root.after(0, done)
            except tk.TclError:
                pass

        threading.Thread(target=worker, daemon=True).start()
        return "break"

    # ------------------------------------------------------------------
    # Горячая клавиша возврата виджета
    # ------------------------------------------------------------------

    def _setup_hotkey(self):
        try:
            import keyboard
        except Exception:
            keyboard = None

        if keyboard is not None:
            try:
                self._hotkey_handle = keyboard.add_hotkey(
                    "ctrl+shift+s", self._hotkey_callback
                )
                self._hotkey_backend = "keyboard"
                return
            except Exception as e:
                print(f"Не удалось зарегистрировать клавишу через keyboard: {e}")

        try:
            from pynput import keyboard as pynput_keyboard
        except Exception:
            pynput_keyboard = None

        if pynput_keyboard is not None:
            try:
                listener = pynput_keyboard.GlobalHotKeys(
                    {"<ctrl>+<shift>+s": self._hotkey_callback}
                )
                listener.start()
                self._hotkey_listener = listener
                self._hotkey_backend = "pynput"
                return
            except Exception as e:
                print(f"Не удалось зарегистрировать клавишу через pynput: {e}")

        self._setup_winapi_hotkey()

    def _setup_winapi_hotkey(self):
        try:
            import ctypes
            from ctypes import wintypes
        except Exception as e:
            print(f"Не удалось подключить WinAPI для горячей клавиши: {e}")
            return

        def run():
            try:
                user32 = ctypes.windll.user32
                hotkey_id = 1
                mod_control = 0x0002
                mod_shift = 0x0004
                vk_s = 0x53

                if not user32.RegisterHotKey(
                    None, hotkey_id, mod_control | mod_shift, vk_s
                ):
                    print(
                        "Не удалось зарегистрировать горячую клавишу Ctrl+Shift+S"
                    )
                    return

                self._hotkey_thread_id = (
                    ctypes.windll.kernel32.GetCurrentThreadId()
                )
                msg = wintypes.MSG()

                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    if msg.message == 0x0312:
                        self._hotkey_callback()

                user32.UnregisterHotKey(None, hotkey_id)
            except Exception as e:
                print(f"Ошибка горячей клавиши: {e}")

        threading.Thread(target=run, daemon=True).start()
        self._hotkey_backend = "winapi"

    def _hotkey_callback(self):
        try:
            self.root.after(0, self._restore_from_hotkey)
        except (tk.TclError, RuntimeError):
            pass

    def _restore_from_hotkey(self):
        if self.panel_hidden:
            self.show_panel()
            return

        try:
            self.root.lift()
            self.root.attributes("-topmost", True)
        except tk.TclError:
            pass

    def _cleanup_hotkey(self):
        backend = self._hotkey_backend
        if backend == "keyboard":
            try:
                import keyboard

                keyboard.remove_hotkey(self._hotkey_handle)
            except Exception:
                pass
        elif backend == "pynput":
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
        elif backend == "winapi":
            try:
                import ctypes

                if self._hotkey_thread_id:
                    ctypes.windll.user32.PostThreadMessageW(
                        self._hotkey_thread_id, 0x0012, 0, 0
                    )
            except Exception:
                pass

        self._hotkey_backend = None

    # ------------------------------------------------------------------
    # Завершение работы
    # ------------------------------------------------------------------

    def on_closing(self):
        self._cleanup_hotkey()
        self._stop_stealth_hover_watch()

        if self._save_job is not None:
            try:
                self.root.after_cancel(self._save_job)
            except tk.TclError:
                pass
            self._save_job = None
        if self._pending_config:
            save_ui_config(self._pending_config)
            self._pending_config = {}

        try:
            self.root.quit()
        except tk.TclError:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass


def run_app():
    """Создает парящий виджет-панель и запускает цикл событий."""
    root = tk.Tk()
    ScreenAIApp(root)
    root.mainloop()
