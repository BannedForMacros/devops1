"""Helpers para gestionar la Scheduled Task de Windows."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Optional

TASK_NAME = "VPS-Backup-Tool"


def _run_ps(script: str) -> tuple[int, str, str]:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, text=True, timeout=30,
    )
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def task_exists() -> bool:
    rc, out, _ = _run_ps(
        f"$t = Get-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue; "
        f"if ($t) {{ Write-Host YES }} else {{ Write-Host NO }}"
    )
    return rc == 0 and out.endswith("YES")


def task_info() -> Optional[dict]:
    if not task_exists():
        return None
    rc, out, _ = _run_ps(
        f"$i = Get-ScheduledTaskInfo -TaskName '{TASK_NAME}'; "
        f"$t = Get-ScheduledTask -TaskName '{TASK_NAME}'; "
        f"@{{"
        f"  LastRunTime=$i.LastRunTime;"
        f"  NextRunTime=$i.NextRunTime;"
        f"  LastTaskResult=$i.LastTaskResult;"
        f"  NumberOfMissedRuns=$i.NumberOfMissedRuns;"
        f"  State=[string]$t.State"
        f"}} | ConvertTo-Json -Compress"
    )
    if rc != 0 or not out:
        return None
    try:
        data = json.loads(out)
        return data
    except json.JSONDecodeError:
        return None


def start_task() -> tuple[bool, str]:
    rc, _, err = _run_ps(f"Start-ScheduledTask -TaskName '{TASK_NAME}'")
    return rc == 0, err


def enable_task() -> tuple[bool, str]:
    rc, _, err = _run_ps(f"Enable-ScheduledTask -TaskName '{TASK_NAME}'")
    return rc == 0, err


def disable_task() -> tuple[bool, str]:
    rc, _, err = _run_ps(f"Disable-ScheduledTask -TaskName '{TASK_NAME}'")
    return rc == 0, err


def unregister_task() -> tuple[bool, str]:
    rc, _, err = _run_ps(
        f"Unregister-ScheduledTask -TaskName '{TASK_NAME}' -Confirm:$false"
    )
    return rc == 0, err


def register_task(
    python_exe: str,
    script_path: Path,
    work_dir: Path,
    hour: int = 2,
    minute: int = 0,
) -> tuple[bool, str]:
    """Registra (o re-registra) la tarea programada diaria."""
    if task_exists():
        unregister_task()

    time_str = f"{hour:02d}:{minute:02d}"
    script = f'''
$action = New-ScheduledTaskAction -Execute "{python_exe}" -Argument '"{script_path}" run' -WorkingDirectory "{work_dir}"
$trigger = New-ScheduledTaskTrigger -Daily -At {time_str}
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4)
Register-ScheduledTask -TaskName '{TASK_NAME}' -Action $action -Trigger $trigger -Settings $settings -Description 'Backup diario VPS' -User $env:USERNAME -RunLevel Limited | Out-Null
'''
    rc, _, err = _run_ps(script)
    return rc == 0, err
