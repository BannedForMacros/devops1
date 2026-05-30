"""Helpers para ejecutar tareas pesadas sin bloquear la UI."""
from __future__ import annotations

import threading
from typing import Callable, Optional


def run_in_thread(
    app,
    task: Callable,
    *args,
    on_done: Optional[Callable] = None,
    on_error: Optional[Callable] = None,
    **kwargs,
) -> threading.Thread:
    """Corre `task(*args, **kwargs)` en un hilo daemon.
    Cuando termina, programa on_done / on_error en el hilo de UI via app.after(0).
    """
    def worker():
        try:
            result = task(*args, **kwargs)
            if on_done:
                app.after(0, lambda: on_done(result))
        except Exception as e:
            if on_error:
                app.after(0, lambda exc=e: on_error(exc))

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return t
