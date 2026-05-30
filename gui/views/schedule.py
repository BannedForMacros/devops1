"""Gestion de la Scheduled Task de Windows."""
from __future__ import annotations

import sys
from pathlib import Path

import customtkinter as ctk

from gui import theme
from gui.widgets.dialogs import Toast, confirm, error, info
from gui.workers import run_in_thread
from lib import scheduled_task as st


class ScheduleView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app

        self.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(self, text="Programador (Scheduled Task)", font=theme.title_font()).grid(
            row=0, column=0, sticky="w", padx=20, pady=(20, 6)
        )
        ctk.CTkLabel(
            self,
            text="La tarea programada ejecuta el backup automaticamente a la hora indicada. "
                 "Usa el CLI 'backup.py run' por debajo (no requiere que la GUI este abierta).",
            font=theme.font(11), text_color=theme.MUTED_DARK,
            anchor="w", justify="left", wraplength=900,
        ).grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 12))

        # Status panel
        self.status_frame = ctk.CTkFrame(self, corner_radius=10, border_width=1)
        self.status_frame.grid(row=2, column=0, sticky="ew", padx=16, pady=8)
        self.status_frame.grid_columnconfigure(0, weight=1)

        self.lbl_state = ctk.CTkLabel(
            self.status_frame, text="...", font=theme.subtitle_font(), anchor="w",
        )
        self.lbl_state.grid(row=0, column=0, sticky="w", padx=14, pady=(12, 6))

        self.lbl_info = ctk.CTkLabel(
            self.status_frame, text="", font=theme.font(11),
            text_color=theme.MUTED_DARK, anchor="w", justify="left",
        )
        self.lbl_info.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 14))

        # Register form
        reg = ctk.CTkFrame(self, corner_radius=10, border_width=1)
        reg.grid(row=3, column=0, sticky="ew", padx=16, pady=8)
        reg.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(reg, text="Registrar / Re-registrar tarea diaria", font=theme.subtitle_font(),
                     anchor="w").grid(row=0, column=0, sticky="w", padx=14, pady=(12, 4), columnspan=4)

        ctk.CTkLabel(reg, text="Hora", anchor="w").grid(row=1, column=0, sticky="w", padx=14)
        ctk.CTkLabel(reg, text="Minuto", anchor="w").grid(row=1, column=1, sticky="w", padx=14)

        self.e_hour = ctk.CTkEntry(reg, width=70)
        self.e_hour.insert(0, "2")
        self.e_hour.grid(row=2, column=0, sticky="w", padx=14)

        self.e_minute = ctk.CTkEntry(reg, width=70)
        self.e_minute.insert(0, "0")
        self.e_minute.grid(row=2, column=1, sticky="w", padx=14)

        ctk.CTkButton(
            reg, text="Registrar tarea", width=180,
            fg_color=theme.PRIMARY, hover_color=theme.PRIMARY_HOVER,
            command=self.register,
        ).grid(row=2, column=2, padx=14, pady=14, sticky="w")

        # Action buttons
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="w", padx=16, pady=10)
        ctk.CTkButton(actions, text="Ejecutar ahora", width=140,
                      fg_color=theme.SUCCESS, hover_color="#15803d",
                      command=self.start_now).grid(row=0, column=0, padx=4)
        ctk.CTkButton(actions, text="Habilitar", width=120,
                      command=self.enable).grid(row=0, column=1, padx=4)
        ctk.CTkButton(actions, text="Deshabilitar", width=120,
                      command=self.disable).grid(row=0, column=2, padx=4)
        ctk.CTkButton(actions, text="Eliminar", width=120,
                      fg_color=theme.ERROR, hover_color="#991b1b",
                      command=self.unregister).grid(row=0, column=3, padx=4)
        ctk.CTkButton(actions, text="Refrescar", width=120,
                      command=self.refresh).grid(row=0, column=4, padx=4)

    def on_show(self):
        self.refresh()

    def refresh(self):
        def task():
            return st.task_exists(), st.task_info()

        run_in_thread(
            self.app, task,
            on_done=lambda r: self._update_status(*r),
            on_error=lambda e: self._update_status(False, None, str(e)),
        )

    def _update_status(self, exists: bool, info_dict, err: str | None = None):
        if err:
            self.lbl_state.configure(text=f"Error: {err}", text_color=theme.ERROR)
            self.lbl_info.configure(text="")
            return
        if not exists:
            self.lbl_state.configure(text="No registrada", text_color=theme.WARN)
            self.lbl_info.configure(text="Aun no has registrado la tarea. Configura hora y pulsa 'Registrar tarea'.")
            return
        state = info_dict.get("State", "?") if info_dict else "?"
        last_run = info_dict.get("LastRunTime", "") if info_dict else ""
        next_run = info_dict.get("NextRunTime", "") if info_dict else ""
        last_result = info_dict.get("LastTaskResult", "?") if info_dict else "?"
        missed = info_dict.get("NumberOfMissedRuns", 0) if info_dict else 0

        color = theme.SUCCESS if state == "Ready" else theme.WARN
        self.lbl_state.configure(text=f"Estado: {state}", text_color=color)
        self.lbl_info.configure(
            text=f"Ultima ejecucion: {last_run}\n"
                 f"Proxima ejecucion: {next_run}\n"
                 f"Codigo de salida ultima vez: {last_result}\n"
                 f"Ejecuciones perdidas: {missed}"
        )

    # --- Actions ---
    def register(self):
        try:
            hour = int(self.e_hour.get().strip() or 2)
            minute = int(self.e_minute.get().strip() or 0)
            if not (0 <= hour <= 23 and 0 <= minute <= 59):
                raise ValueError()
        except ValueError:
            error("Hora invalida", "Hora 0-23 y minuto 0-59")
            return

        python_exe = sys.executable
        backup_script = self.app.app_dir / "backup.py"
        if not backup_script.exists():
            error("Falta backup.py", f"No encuentro {backup_script}")
            return

        if not confirm(
            "Registrar tarea",
            f"Se registrara la tarea para correr {hour:02d}:{minute:02d} diariamente.\n"
            "Requiere PowerShell con permisos de admin si tu cuenta no los tiene.",
        ):
            return

        def task():
            return st.register_task(python_exe, backup_script, self.app.app_dir, hour, minute)

        run_in_thread(
            self.app, task,
            on_done=lambda r: self._after_action(r, "Tarea registrada"),
            on_error=lambda e: error("Error registrando", str(e)),
        )

    def start_now(self):
        def task():
            return st.start_task()
        run_in_thread(self.app, task, on_done=lambda r: self._after_action(r, "Tarea lanzada"))

    def enable(self):
        run_in_thread(self.app, st.enable_task,
                      on_done=lambda r: self._after_action(r, "Habilitada"))

    def disable(self):
        run_in_thread(self.app, st.disable_task,
                      on_done=lambda r: self._after_action(r, "Deshabilitada"))

    def unregister(self):
        if not confirm("Eliminar tarea", "Borrar la tarea programada?", danger=True):
            return
        run_in_thread(self.app, st.unregister_task,
                      on_done=lambda r: self._after_action(r, "Eliminada"))

    def _after_action(self, result, ok_msg: str):
        ok, err = result
        if ok:
            Toast(self.app, ok_msg, color=theme.SUCCESS)
        else:
            error("Fallo", err or "Operacion fallida")
        self.refresh()
