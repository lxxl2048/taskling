"""Taskling: a small always-on-top to-do widget for Windows that understands plain sentences.

Collapsed, it is a draggable tile showing the open-task count; click it to expand the list.
It can hide to the system tray. Run with --expanded to start open.
"""
import ctypes
import datetime
import os
import sys
import threading
import time
import traceback

import pystray
import win32api
import win32con
import win32event
import win32gui
import webview

import i18n
import settings as config
from ai import PRESETS, PRESETS_BY_ID, ModelUnavailable, check_model, make_model
from i18n import t
from icon import draw_icon
from parser import looks_like_reschedule, plan_reschedule, understand
from store import GoogleTasksStore, make_store

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "Taskling"
MUTEX_NAME = "Taskling-SingleInstance"
ERROR_ALREADY_EXISTS = 183

BACKGROUND = "#0A0A0A"
COLLAPSED_SIZE = (88, 30)
EXPANDED_SIZE = (372, 620)
TOP_OFFSET = 44  # leave room for the minimize/close buttons of a maximized window underneath
PLACE_INTERVAL_S = 5
DRAG_THRESHOLD_PX = 4
DRAG_POLL_S = 0.012
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWCP_DONOTROUND = 1
PLACE_FLAGS = win32con.SWP_NOACTIVATE


def log(message):
    """Append a line to taskling.log in the data folder."""
    with open(config.LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%m-%d %H:%M:%S')} {message}\n")


def today():
    return datetime.date.today().isoformat()


def model_from(ai_settings, api_key):
    """Build the ask() function for saved or submitted AI settings."""
    return make_model(ai_settings["preset"], ai_settings["base_url"], ai_settings["model"], api_key)


class Api:
    """Methods the web UI calls through pywebview. Attributes starting with "_" are hidden from JavaScript
    (exposing the window object makes pywebview walk into the .NET form and overflow the stack)."""

    def __init__(self, is_expanded):
        self._settings = config.load()
        i18n.set_language(self._settings["language"])
        self._window = None
        self._hwnd = None
        self._tray = None
        self._is_expanded = is_expanded or not self._settings["configured"]
        self._is_dragging = False
        self._anchor = tuple(self._settings["anchor"]) if self._settings["anchor"] else None
        self._store = make_store(self._settings)
        self._ask = None
        self._ask_error = ""
        self._build_model()
        self._pending_changes = []

    # ---------- setup ----------

    def _saved_key(self, preset_id):
        """Decrypt the saved key for a preset; "" if none, or if it was saved under another Windows account."""
        try:
            return config.decrypt_key(self._settings["ai"]["keys"].get(preset_id, ""))
        except Exception as err:
            log(f"key for {preset_id} could not be decrypted: {err!r}")
            return ""

    def _build_model(self):
        """Create the model from saved settings. A setup error is remembered and shown when AI is needed."""
        ai_settings = self._settings["ai"]
        try:
            self._ask = model_from(ai_settings, self._saved_key(ai_settings["preset"]))
            self._ask_error = ""
        except ModelUnavailable as err:
            self._ask, self._ask_error = None, str(err)

    def _attempt(self, action):
        """Run an action for the UI: {"ok": True, ...result} or {"ok": False, "error": message}."""
        try:
            return {"ok": True, **action()}
        except Exception as err:
            log(f"{err!r}\n{traceback.format_exc()}")
            return {"ok": False, "error": str(err) or repr(err)}

    # ---------- tasks ----------

    def list_tasks(self):
        return self._attempt(lambda: {"tasks": self._store.list_tasks(), "today": today(), "time": time.strftime("%H:%M")})

    def set_status(self, task_id, status):
        """Mark a task done ("completed") or reopen it ("needsAction")."""
        return self._attempt(lambda: {"task": self._store.update(task_id, status=status)})

    def add(self, text):
        """Handle the input box: either preview a reschedule or create a task."""

        def run():
            self._pending_changes = []
            if self._ask and looks_like_reschedule(text):
                open_tasks = [task for task in self._store.list_tasks() if task["status"] == "needsAction"]
                self._pending_changes = plan_reschedule(text, today(), open_tasks, self._ask)
                if self._pending_changes:
                    return {"preview": self._pending_changes}
            task, is_understood = understand(text, today(), self._ask)
            if task is None:
                return {"added": ""}
            self._store.create(task)
            parts = [task["title"], task.get("due", "")[5:], t("has_notes") if task.get("notes") else ""]
            if not is_understood:
                parts.append(t("not_understood"))
            return {"added": " · ".join(part for part in parts if part)}

        return self._attempt(run)

    def confirm_reschedule(self):
        """Apply the previewed date changes. On failure, earlier changes stay and the error says how far it got."""

        def run():
            changes, self._pending_changes = self._pending_changes, []
            for done, change in enumerate(changes):
                try:
                    self._store.update(change["id"], due=change["due"])
                except Exception as err:
                    raise RuntimeError(t("reschedule_partial", title=change["title"], done=done, error=err)) from err
            return {"done": len(changes)}

        return self._attempt(run)

    def cancel_reschedule(self):
        self._pending_changes = []

    # ---------- settings page ----------

    def get_settings(self):
        """Settings for the UI. Keys are never returned, only whether one is saved and its last 4 characters."""
        ai_settings = self._settings["ai"]
        keys = {}
        for preset_id in ai_settings["keys"]:
            key = self._saved_key(preset_id)
            if key:
                keys[preset_id] = key[-4:]
        return {
            "language": self._settings["language"],
            "backend": self._settings["backend"],
            "googleClientSecret": self._settings["google_client_secret"],
            "googleConnected": os.path.exists(config.GOOGLE_TOKEN_PATH),
            "preset": ai_settings["preset"],
            "baseUrl": ai_settings["base_url"],
            "model": ai_settings["model"],
            "keyHints": keys,
            "presets": PRESETS,
            "configured": self._settings["configured"],
            "aiError": self._ask_error,
        }

    def _form_ai(self, form):
        """Read AI fields from the settings form. A blank key means "keep the saved key for this preset"."""
        preset_id = form.get("preset") if form.get("preset") in PRESETS_BY_ID else "none"
        ai_settings = {"preset": preset_id, "base_url": (form.get("baseUrl") or "").strip(), "model": (form.get("model") or "").strip()}
        typed_key = (form.get("apiKey") or "").strip()
        return ai_settings, typed_key or self._saved_key(preset_id), typed_key

    def test_ai(self, form):
        """Send a tiny prompt with the settings currently in the form (not yet saved)."""

        def run():
            ai_settings, key, _ = self._form_ai(form)
            ask = model_from(ai_settings, key)
            if ask is None:
                return {"reply": "", "seconds": 0}
            reply, seconds = check_model(ask)
            return {"reply": reply, "seconds": seconds}

        return self._attempt(run)

    def save_settings(self, form):
        """Save the settings page and rebuild the store and model to match."""

        def run():
            ai_settings, _, typed_key = self._form_ai(form)
            keys = dict(self._settings["ai"]["keys"])
            if typed_key:
                keys[ai_settings["preset"]] = config.encrypt_key(typed_key)
            if form.get("clearKey"):
                keys.pop(ai_settings["preset"], None)
            backend = "google" if form.get("backend") == "google" else "local"
            language = form.get("language") if form.get("language") in ("zh", "en") else self._settings["language"]
            self._settings = config.update(
                language=language,
                backend=backend,
                google_client_secret=(form.get("googleClientSecret") or "").strip(),
                ai={**ai_settings, "keys": keys},
                configured=True,
            )
            i18n.set_language(language)
            self._store.close()
            self._store = make_store(self._settings)
            self._build_model()
            self._refresh_tray()
            return {"settings": self.get_settings()}

        return self._attempt(run)

    def pick_client_secret(self):
        """Let the user choose the Google OAuth client JSON file."""
        paths = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=("JSON (*.json)",))
        return paths[0] if paths else ""

    def connect_google(self, client_secret_path):
        """Open the browser for Google sign-in with the chosen client file."""
        def run():
            GoogleTasksStore(client_secret_path).connect()
            return {}

        return self._attempt(run)

    # ---------- window ----------

    def set_expanded(self, is_expanded):
        self._is_expanded = bool(is_expanded)
        self._place()
        return self._is_expanded

    def start_expanded(self):
        return self._is_expanded

    def set_count(self, count):
        """Show the open-task count on the tray icon's tooltip."""
        if self._tray:
            self._tray.title = t("tray_title", count=count)

    def start_drag(self):
        """Move the window with the mouse while the left button is held. Returns {"moved"}; no movement means a click."""
        start_x, start_y = win32api.GetCursorPos()
        left, top, _, _ = win32gui.GetWindowRect(self._hwnd)
        moved = False
        self._is_dragging = True
        try:
            while win32api.GetAsyncKeyState(win32con.VK_LBUTTON) & 0x8000:
                x, y = win32api.GetCursorPos()
                dx, dy = x - start_x, y - start_y
                moved = moved or abs(dx) >= DRAG_THRESHOLD_PX or abs(dy) >= DRAG_THRESHOLD_PX
                if moved:
                    win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, left + dx, top + dy, 0, 0,
                                          win32con.SWP_NOSIZE | PLACE_FLAGS)
                time.sleep(DRAG_POLL_S)
        finally:
            self._is_dragging = False
        if moved:
            self._keep_position()
        return {"moved": moved}

    def move_by(self, dx, dy):
        """Catch-up move for a drag released before start_drag began polling; JS measured the distance."""
        left, top, _, _ = win32gui.GetWindowRect(self._hwnd)
        win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, left + int(dx), top + int(dy), 0, 0,
                              win32con.SWP_NOSIZE | PLACE_FLAGS)
        self._keep_position()

    def _keep_position(self):
        """Remember the window's top-right corner; both sizes are anchored there."""
        _, top, right, _ = win32gui.GetWindowRect(self._hwnd)
        self._anchor = (right, top)
        config.update(anchor=list(self._anchor))
        self._place()

    def hide_to_tray(self):
        win32gui.ShowWindow(self._hwnd, win32con.SW_HIDE)

    def show_from_tray(self):
        win32gui.ShowWindow(self._hwnd, win32con.SW_SHOWNOACTIVATE)
        self._place()

    def toggle_tray(self):
        # Check the window itself: a second launch may have shown it already.
        if win32gui.IsWindowVisible(self._hwnd):
            self.hide_to_tray()
        else:
            self.show_from_tray()

    def quit(self):
        if self._tray:
            self._tray.stop()
        self._store.close()
        self._window.destroy()

    def _refresh_tray(self):
        """Rebuild the tray menu after a language change."""
        if self._tray:
            self._tray.menu = tray_menu(self)
            self._tray.update_menu()

    def _place(self):
        """Size the window and keep it on screen, top-right corner at the anchor (or the screen's top-right)."""
        if not self._hwnd or not win32gui.IsWindow(self._hwnd) or self._is_dragging:
            return
        scale = ctypes.windll.user32.GetDpiForWindow(self._hwnd) / 96
        width, height = EXPANDED_SIZE if self._is_expanded else COLLAPSED_SIZE
        width, height = int(width * scale), int(height * scale)
        if self._anchor:
            monitor = win32api.MonitorFromPoint(self._anchor, win32con.MONITOR_DEFAULTTONEAREST)
        else:
            monitor = win32api.MonitorFromPoint((0, 0), win32con.MONITOR_DEFAULTTOPRIMARY)
        work_left, work_top, work_right, work_bottom = win32api.GetMonitorInfo(monitor)["Work"]
        right, top = self._anchor or (work_right, work_top + int(TOP_OFFSET * scale))
        # Pull the window back on screen after a monitor is unplugged or it is expanded near an edge.
        height = min(height, work_bottom - work_top)
        x = max(work_left, min(right, work_right) - width)
        y = max(work_top, min(top, work_bottom - height))
        win32gui.SetWindowPos(self._hwnd, win32con.HWND_TOPMOST, x, y, width, height, PLACE_FLAGS)


def square_corners(hwnd):
    """Turn off Windows 11's rounded window corners."""
    preference = ctypes.c_int(DWMWCP_DONOTROUND)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(preference),
                                               ctypes.sizeof(preference))


def hide_from_taskbar(hwnd):
    """Make it a tool window so it has no taskbar button."""
    style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
    win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, (style | win32con.WS_EX_TOOLWINDOW) & ~win32con.WS_EX_APPWINDOW)
    # Hiding and showing again makes the taskbar drop the button.
    win32gui.ShowWindow(hwnd, win32con.SW_HIDE)
    win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)


def keeper(api):
    """Background loop: style the window once, then keep re-placing it on top every few seconds."""
    # Right after "shown" the UI thread is busy; a cross-thread SetWindowLong at that moment can hang.
    time.sleep(1.5)
    try:
        square_corners(api._hwnd)
        hide_from_taskbar(api._hwnd)
    except (OSError, win32gui.error) as err:
        log(f"window style failed: {err!r}")
    # Monitors get plugged in and out, resolutions change, other topmost windows cover it.
    while win32gui.IsWindow(api._hwnd):
        try:
            api._place()
        except win32gui.error as err:
            log(f"place failed: {err!r}")
        time.sleep(PLACE_INTERVAL_S)


def tray_menu(api):
    return pystray.Menu(
        pystray.MenuItem(t("tray_toggle"), lambda: api.toggle_tray(), default=True),
        pystray.MenuItem(t("tray_quit"), lambda: api.quit()),
    )


def start_tray(api):
    api._tray = pystray.Icon("taskling", draw_icon(64), TITLE, tray_menu(api))
    api._tray.run_detached()


def show_running_instance():
    """A second launch just brings the existing window back."""
    hwnd = win32gui.FindWindow(None, TITLE)
    if hwnd:
        win32gui.ShowWindow(hwnd, win32con.SW_SHOWNOACTIVATE)


def main():
    os.makedirs(config.DATA_DIR, exist_ok=True)
    mutex = win32event.CreateMutex(None, False, MUTEX_NAME)
    if win32api.GetLastError() == ERROR_ALREADY_EXISTS:
        show_running_instance()
        return

    api = Api(is_expanded="--expanded" in sys.argv)
    with open(os.path.join(HERE, "ui.html"), encoding="utf-8") as f:
        html = f.read()
    width, height = COLLAPSED_SIZE
    window = webview.create_window(
        TITLE,
        html=html,
        js_api=api,
        width=width,
        height=height,
        min_size=(width, height),  # pywebview's default minimum (200x100) is bigger than the tile
        x=0,
        y=0,
        frameless=True,
        easy_drag=False,
        on_top=True,
        resizable=False,
        background_color=BACKGROUND,
    )
    api._window = window

    def on_shown():
        api._hwnd = int(window.native.Handle.ToInt64())
        threading.Thread(target=keeper, args=(api,), daemon=True).start()
        start_tray(api)

    window.events.shown += on_shown
    # Keep the WebView2 profile in the local data folder, not in a synced folder.
    webview.start(private_mode=False, storage_path=os.path.join(config.DATA_DIR, "webview"))
    del mutex


if __name__ == "__main__":
    try:
        main()
    except Exception:
        os.makedirs(config.DATA_DIR, exist_ok=True)
        log(traceback.format_exc())
        raise
