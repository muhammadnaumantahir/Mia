from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_windows_setup_scripts_target_python_31410_and_keep_environment_project_local():
    installer = (ROOT / "Install Mia.bat").read_text(encoding="utf-8")
    assert "3,14,10" in installer
    assert 'py -3.14 -m venv .venv' in installer
    assert 'pip install -e ".[gateway,credentials,monitoring]"' in installer
    assert "from mia.observatory.api import app" in installer
    assert "create_shortcut.ps1" in installer


def test_windows_start_and_stop_use_loopback_and_validate_the_tracked_process():
    start = (ROOT / "scripts" / "windows" / "start_mia.ps1").read_text(encoding="utf-8")
    stop = (ROOT / "scripts" / "windows" / "stop_mia.ps1").read_text(encoding="utf-8")
    assert "127.0.0.1:8765/assistant" in start
    assert "127.0.0.1:8765/health" in start
    assert "Get-NetTCPConnection" in start
    assert "mia-errors.log" in start
    assert 'ArgumentList @("-m", "mia")' in start
    assert "Get-CimInstance Win32_Process" in stop
    assert "refusing to stop an unrelated process" in stop


def test_windows_desktop_shortcut_targets_the_mia_launcher():
    shortcut = (ROOT / "scripts" / "windows" / "create_shortcut.ps1").read_text(encoding="utf-8")
    assert 'CreateShortcut($shortcutPath)' in shortcut
    assert 'Start Mia.bat' in shortcut
