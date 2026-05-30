"""Dashboard: tarjetas de proyectos con estado y boton Ejecutar ahora."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Optional

import customtkinter as ctk

from gui import theme
from gui.widgets.dialogs import Toast, error
from gui.widgets.project_card import ProjectCard
from gui.workers import run_in_thread
from lib.notifier import TelegramNotifier
from lib.rotator import rotate
from lib.runner import backup_project


def _find_last_backup(local_root: Path, vps_name: str, project_name: str) -> Optional[dict]:
    if not local_root.exists():
        return None
    folders = sorted(
        [p for p in local_root.iterdir() if p.is_dir() and len(p.name) == 10],
        reverse=True,
    )
    for f in folders:
        pd = f / f"{vps_name}__{project_name}"
        if pd.exists():
            db = pd / "db.dump"
            up = pd / "uploads.tar.gz"
            return {
                "date": f.name,
                "db_size": db.stat().st_size if db.exists() else 0,
                "uploads_size": up.stat().st_size if up.exists() else 0,
            }
    return None


class DashboardView(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self.cards: dict[tuple[str, str], ProjectCard] = {}
        self._busy = False

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 6))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(header, text="Dashboard", font=theme.title_font()).grid(
            row=0, column=0, sticky="w"
        )

        self.btn_run_all = ctk.CTkButton(
            header, text="Ejecutar TODOS", height=36, width=160,
            fg_color=theme.SUCCESS, hover_color="#15803d",
            font=theme.font(13, "bold"),
            command=self.run_all,
        )
        self.btn_run_all.grid(row=0, column=1, padx=6)

        self.btn_refresh = ctk.CTkButton(
            header, text="Refrescar", height=36, width=110, command=self.refresh,
        )
        self.btn_refresh.grid(row=0, column=2)

        self.subtitle = ctk.CTkLabel(
            self, text="", font=theme.font(12), text_color=theme.MUTED_DARK, anchor="w",
        )
        self.subtitle.grid(row=1, column=0, sticky="ew", padx=22, pady=(0, 10))

        # Scrollable cards area
        self.cards_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.cards_frame.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 10))
        for col in range(3):
            self.cards_frame.grid_columnconfigure(col, weight=1)

        # Footer status
        self.status_lbl = ctk.CTkLabel(
            self, text="", font=theme.font(11), text_color=theme.MUTED_DARK, anchor="w",
        )
        self.status_lbl.grid(row=3, column=0, sticky="ew", padx=22, pady=(0, 14))

    def on_show(self):
        self.refresh()

    def refresh(self):
        for w in self.cards_frame.winfo_children():
            w.destroy()
        self.cards.clear()

        cfg = self.app.cfg
        if not cfg:
            ctk.CTkLabel(
                self.cards_frame,
                text="No hay config cargada. Ve a Settings para crear/corregir el config.yaml.",
                font=theme.font(13), text_color=theme.WARN,
            ).grid(row=0, column=0, padx=20, pady=20, sticky="w")
            self.subtitle.configure(text="")
            return

        total_projects = sum(len(v.projects) for v in cfg.vps)
        self.subtitle.configure(
            text=f"{len(cfg.vps)} VPS  ·  {total_projects} proyecto(s)  ·  "
                 f"local: {cfg.global_.local_root}"
        )

        row = 0
        col = 0
        for vps in cfg.vps:
            for project in vps.projects:
                last = _find_last_backup(cfg.global_.local_root, vps.name, project.name)
                card = ProjectCard(
                    self.cards_frame,
                    vps_name=vps.name,
                    project_name=project.name,
                    db=project.db,
                    uploads_path=project.uploads_path,
                    last_date=last["date"] if last else None,
                    db_size=last["db_size"] if last else None,
                    uploads_size=last["uploads_size"] if last else None,
                    on_run=self.run_one,
                )
                card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
                self.cards[(vps.name, project.name)] = card
                col += 1
                if col >= 3:
                    col = 0
                    row += 1

    def _find(self, vps_name: str, project_name: str):
        for v in self.app.cfg.vps:
            if v.name == vps_name:
                for p in v.projects:
                    if p.name == project_name:
                        return v, p
        return None, None

    def run_one(self, vps_name: str, project_name: str):
        if self._busy:
            Toast(self.app, "Ya hay un backup ejecutandose", color=theme.WARN)
            return
        vps, project = self._find(vps_name, project_name)
        if not vps:
            return
        self._busy = True
        card = self.cards.get((vps_name, project_name))
        if card:
            card.set_busy(True)
        self.btn_run_all.configure(state="disabled")
        self.status_lbl.configure(text=f"Ejecutando backup: {vps_name}/{project_name}...")

        date_str = date.today().strftime("%Y-%m-%d")
        run_in_thread(
            self.app,
            backup_project,
            self.app.cfg.global_, vps, project, date_str,
            on_done=lambda r: self._finish_one(r),
            on_error=lambda e: self._finish_one({"status": "error", "error": str(e),
                                                  "vps": vps_name, "project": project_name}),
        )

    def _finish_one(self, result: dict):
        self._busy = False
        self.btn_run_all.configure(state="normal")
        for card in self.cards.values():
            card.set_busy(False)
        ok = result.get("status") == "ok"
        msg = (f"OK {result.get('vps')}/{result.get('project')}"
               if ok else f"FALLO: {result.get('error', '')[:80]}")
        Toast(self.app, msg, color=theme.SUCCESS if ok else theme.ERROR, duration_ms=3500)
        self.status_lbl.configure(text=msg)
        self.refresh()

    def run_all(self):
        if self._busy:
            Toast(self.app, "Ya hay un backup ejecutandose", color=theme.WARN)
            return
        cfg = self.app.cfg
        if not cfg:
            return
        self._busy = True
        for card in self.cards.values():
            card.set_busy(True, "En cola...")
        self.btn_run_all.configure(state="disabled")
        self.status_lbl.configure(text="Ejecutando TODOS los backups...")

        date_str = date.today().strftime("%Y-%m-%d")
        run_in_thread(
            self.app,
            self._run_all_sync,
            cfg, date_str,
            on_done=lambda results: self._finish_all(results),
            on_error=lambda e: self._finish_all([{"status": "error", "error": str(e),
                                                   "vps": "?", "project": "?"}]),
        )

    def _run_all_sync(self, cfg, date_str) -> list[dict]:
        results = []
        for vps in cfg.vps:
            for project in vps.projects:
                self.app.after(0, lambda v=vps.name, p=project.name:
                    self.status_lbl.configure(text=f"Ejecutando: {v}/{p}..."))
                r = backup_project(cfg.global_, vps, project, date_str)
                results.append(r)
        rotate(cfg.global_.local_root, cfg.global_.retention_days)
        notifier = TelegramNotifier(
            cfg.telegram.enabled, cfg.telegram.bot_token, cfg.telegram.chat_id,
        )
        notifier.send_summary(results, 0)
        return results

    def _finish_all(self, results: list[dict]):
        self._busy = False
        self.btn_run_all.configure(state="normal")
        for card in self.cards.values():
            card.set_busy(False)
        ok = sum(1 for r in results if r.get("status") == "ok")
        ko = len(results) - ok
        msg = f"Backup terminado: {ok} OK, {ko} errores"
        Toast(self.app, msg, color=theme.SUCCESS if ko == 0 else theme.WARN, duration_ms=4500)
        self.status_lbl.configure(text=msg)
        self.refresh()
