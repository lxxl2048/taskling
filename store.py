"""Where tasks are kept: a local JSON file (default) or Google Tasks (optional).

Both stores expose the same three methods and the same task shape:
    {"id", "title", "notes", "due" (YYYY-MM-DD or ""), "status" ("needsAction" | "completed"), "completedAt"}
"""
import datetime
import json
import os
import threading
import uuid

from i18n import t
from settings import GOOGLE_TOKEN_PATH, TASKS_PATH, write_atomically

GOOGLE_SCOPES = ["https://www.googleapis.com/auth/tasks"]
GOOGLE_LIST = "@default"  # the user's default task list
GOOGLE_PAGE_SIZE = 100


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


class LocalStore:
    """Tasks in one JSON file. Writes are atomic; a file that can't be parsed is never overwritten."""

    def __init__(self, path=TASKS_PATH):
        self._path = path
        self._lock = threading.Lock()

    def _read(self):
        try:
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return []
        except ValueError as err:
            raise RuntimeError(t("store_corrupt", path=self._path)) from err
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
            raise RuntimeError(t("store_corrupt", path=self._path))
        return data["tasks"]

    def _write(self, tasks):
        payload = json.dumps({"version": 1, "tasks": tasks}, ensure_ascii=False, indent=2)
        write_atomically(self._path, payload.encode("utf-8"))

    def list_tasks(self):
        with self._lock:
            return [dict(task) for task in self._read()]

    def create(self, task):
        """Add a task from {"title", "due"?, "notes"?}; returns the stored task."""
        with self._lock:
            tasks = self._read()
            stored = {
                "id": uuid.uuid4().hex,
                "title": task["title"],
                "notes": task.get("notes", ""),
                "due": task.get("due", ""),
                "status": "needsAction",
                "completedAt": "",
                "created": now_iso(),
            }
            tasks.append(stored)
            self._write(tasks)
            return dict(stored)

    def update(self, task_id, status=None, due=None):
        """Change a task's status and/or due date. Completing stamps completedAt; un-completing clears it."""
        with self._lock:
            tasks = self._read()
            task = next((task for task in tasks if task["id"] == task_id), None)
            if task is None:
                raise RuntimeError(t("task_missing"))
            if status is not None:
                task["status"] = status
                task["completedAt"] = now_iso() if status == "completed" else ""
            if due is not None:
                task["due"] = due
            self._write(tasks)
            return dict(task)

    def close(self):
        pass


def from_google(item):
    """Convert a Google Tasks API task resource to Taskling's task shape."""
    return {
        "id": item["id"],
        "title": item.get("title", "").strip(),
        "notes": item.get("notes", "").strip(),
        # Google stores only the date part; the time is always midnight UTC.
        "due": item.get("due", "")[:10],
        "status": item.get("status", "needsAction"),
        "completedAt": item.get("completed", ""),
    }


def google_body(status=None, due=None):
    """Build the PATCH body for an update. Reopening a task must also clear its completed timestamp."""
    body = {}
    if status is not None:
        body["status"] = status
        if status == "needsAction":
            body["completed"] = None
    if due is not None:
        body["due"] = f"{due}T00:00:00.000Z" if due else None
    return body


class GoogleTasksStore:
    """Tasks in the user's own Google Tasks default list, through the official API.

    The user supplies their own OAuth client file (see README). The token is cached in
    the data folder. Google libraries are imported lazily so local-only installs don't need them.
    """

    def __init__(self, client_secret_path, token_path=GOOGLE_TOKEN_PATH):
        self._client_secret_path = client_secret_path
        self._token_path = token_path
        self._service = None
        self._lock = threading.Lock()

    @staticmethod
    def _libraries():
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
        except ImportError as err:
            raise RuntimeError(t("google_not_installed")) from err
        return Request, Credentials, InstalledAppFlow, build

    def _connect(self, interactive):
        Request, Credentials, InstalledAppFlow, build = self._libraries()
        credentials = None
        if os.path.exists(self._token_path):
            credentials = Credentials.from_authorized_user_file(self._token_path, GOOGLE_SCOPES)
        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
            except Exception:
                # A revoked or expired refresh token falls through to a fresh login.
                credentials = None
        if not credentials or not credentials.valid:
            if not interactive:
                raise RuntimeError(t("google_login_needed"))
            if not self._client_secret_path or not os.path.exists(self._client_secret_path):
                raise RuntimeError(t("google_no_secret"))
            flow = InstalledAppFlow.from_client_secrets_file(self._client_secret_path, GOOGLE_SCOPES)
            # Opens the browser and waits for the user to approve on a random localhost port.
            credentials = flow.run_local_server(port=0)
        write_atomically(self._token_path, credentials.to_json().encode("utf-8"))
        self._service = build("tasks", "v1", credentials=credentials, cache_discovery=False)
        return self._service

    def connect(self):
        """Run the browser sign-in now (from the settings page)."""
        with self._lock:
            self._connect(interactive=True)

    def _tasks(self):
        return (self._service or self._connect(interactive=False)).tasks()

    def list_tasks(self):
        with self._lock:
            items, page_token = [], None
            while True:
                reply = self._tasks().list(
                    tasklist=GOOGLE_LIST,
                    showCompleted=True,
                    showHidden=True,  # tasks completed in Google's own apps are marked hidden
                    maxResults=GOOGLE_PAGE_SIZE,
                    pageToken=page_token,
                ).execute()
                items.extend(reply.get("items", []))
                page_token = reply.get("nextPageToken")
                if not page_token:
                    return [from_google(item) for item in items if item.get("title", "").strip()]

    def create(self, task):
        body = {"title": task["title"]}
        if task.get("notes"):
            body["notes"] = task["notes"]
        if task.get("due"):
            body["due"] = f"{task['due']}T00:00:00.000Z"
        with self._lock:
            return from_google(self._tasks().insert(tasklist=GOOGLE_LIST, body=body).execute())

    def update(self, task_id, status=None, due=None):
        with self._lock:
            reply = self._tasks().patch(tasklist=GOOGLE_LIST, task=task_id, body=google_body(status, due)).execute()
            return from_google(reply)

    def close(self):
        self._service = None


def make_store(settings):
    """Build the store chosen in settings."""
    if settings["backend"] == "google":
        return GoogleTasksStore(settings["google_client_secret"])
    return LocalStore()
