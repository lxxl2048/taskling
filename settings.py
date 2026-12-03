"""Load and save Taskling's settings.

Everything lives in one JSON file under %LOCALAPPDATA%\\Taskling (or the folder
named by the TASKLING_HOME environment variable). API keys are encrypted with
Windows DPAPI: the stored blob only decrypts under the same Windows account on
the same machine, and the plain key is never sent to the web UI.
"""
import base64
import copy
import ctypes
import json
import os
import tempfile
import threading

import win32crypt

APP_NAME = "Taskling"
DATA_DIR = os.environ.get("TASKLING_HOME") or os.path.join(os.environ["LOCALAPPDATA"], APP_NAME)
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")
TASKS_PATH = os.path.join(DATA_DIR, "tasks.json")
GOOGLE_TOKEN_PATH = os.path.join(DATA_DIR, "google_token.json")
LOG_PATH = os.path.join(DATA_DIR, "taskling.log")

# Windows primary language ID for Chinese (LANG_CHINESE).
LANG_CHINESE = 0x04
KEY_DESCRIPTION = "Taskling API key"


def default_language():
    """Chinese if Windows' display language is Chinese, English otherwise."""
    try:
        language_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    except (AttributeError, OSError):
        return "en"
    return "zh" if language_id & 0x3FF == LANG_CHINESE else "en"


DEFAULTS = {
    "language": None,  # filled by default_language() on first load
    "backend": "local",  # "local" or "google"
    "google_client_secret": "",  # path to the OAuth client JSON downloaded from Google Cloud
    "ai": {
        "preset": "none",  # id from ai.PRESETS
        "base_url": "",
        "model": "",
        "keys": {},  # preset id -> DPAPI-encrypted key (base64), so switching presets never sends one provider's key to another
    },
    "anchor": None,  # [right, top] of the window in physical pixels, set after the first drag
    "configured": False,  # False until the user saves the settings page once
}

_lock = threading.Lock()


def _merged(saved):
    """Fill keys missing from an older or hand-edited settings file with defaults."""
    settings = copy.deepcopy(DEFAULTS)
    for key, value in saved.items():
        if key == "ai" and isinstance(value, dict):
            settings["ai"].update(value)
        elif key in settings:
            settings[key] = value
    if settings["language"] not in ("zh", "en"):
        settings["language"] = default_language()
    return settings


def load():
    """Return the current settings. A missing file gives the defaults; a broken one raises instead of being overwritten."""
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            saved = json.load(f)
    except FileNotFoundError:
        saved = {}
    if not isinstance(saved, dict):
        raise ValueError(f"{SETTINGS_PATH} is not a JSON object")
    return _merged(saved)


def write_atomically(path, data):
    """Write to a temporary file in the same folder, then swap it in, so a crash never leaves half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temp_path = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
        os.replace(temp_path, path)
    except BaseException:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise


def save(settings):
    """Persist the whole settings dict."""
    with _lock:
        write_atomically(SETTINGS_PATH, json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8"))


def update(**changes):
    """Re-read the file, apply top-level changes and save, so two writers (drag vs. settings page) don't undo each other."""
    with _lock:
        settings = load()
        settings.update(changes)
        write_atomically(SETTINGS_PATH, json.dumps(settings, ensure_ascii=False, indent=2).encode("utf-8"))
    return settings


def encrypt_key(plain):
    """Encrypt an API key for the current Windows user; returns base64 text that is safe to store."""
    blob = win32crypt.CryptProtectData(plain.encode("utf-8"), KEY_DESCRIPTION, None, None, None, 0)
    return base64.b64encode(blob).decode("ascii")


def decrypt_key(stored):
    """Reverse encrypt_key. Returns "" when nothing is stored."""
    if not stored:
        return ""
    _, plain = win32crypt.CryptUnprotectData(base64.b64decode(stored), None, None, None, 0)
    return plain.decode("utf-8")
