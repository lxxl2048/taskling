"""Messages produced by the Python side (errors, tray menu). The web UI keeps its own strings in ui.html."""

MESSAGES = {
    "zh": {
        "tray_toggle": "显示 / 隐藏",
        "tray_quit": "退出",
        "tray_title": "待办 {count}",
        "has_notes": "有备注",
        "not_understood": "没解析，按原文",
        "ai_off": "没有配置 AI，改期需要先在设置里选一个模型",
        "model_http": "模型返回 HTTP {code}：{detail}",
        "model_unreachable": "连不上 {url}：{reason}",
        "model_bad_json": "模型接口返回的不是 JSON",
        "model_bad_shape": "看不懂模型接口的返回格式",
        "model_empty": "模型返回了空内容（finish_reason={reason}）。如果是推理模型，可能是思考用完了额度",
        "model_refused": "模型拒绝了这个请求",
        "model_bad_key": "API key 无效或没有权限",
        "model_not_found": "找不到模型「{model}」，去设置里检查模型名",
        "model_rate_limited": "请求太频繁或额度用完，稍后再试",
        "model_no_url": "没填 Base URL",
        "model_no_model": "没填模型名",
        "cli_missing": "找不到 claude 命令，先安装 Claude Code",
        "cli_login": "Claude Code 登录过期，在终端运行 claude auth login",
        "cli_failed": "claude 命令失败：{detail}",
        "reply_unreadable": "没读懂模型的回复，什么都没改",
        "reschedule_partial": "改「{title}」时失败，前 {done} 条已改：{error}",
        "store_corrupt": "待办文件损坏，为防止覆盖已停止写入：{path}",
        "task_missing": "找不到这条待办（可能已在别处删除）",
        "google_not_installed": "没装 Google 同步组件：重新运行 install.bat，在 Google 那一步选 Y",
        "google_no_secret": "还没选 Google OAuth 客户端文件，去设置里选",
        "google_login_needed": "Google 还没授权，去设置里点「连接 Google」",
    },
    "en": {
        "tray_toggle": "Show / Hide",
        "tray_quit": "Quit",
        "tray_title": "To-do {count}",
        "has_notes": "with notes",
        "not_understood": "not parsed, saved as typed",
        "ai_off": "No AI configured. Pick a model in Settings to use rescheduling",
        "model_http": "Model returned HTTP {code}: {detail}",
        "model_unreachable": "Can't reach {url}: {reason}",
        "model_bad_json": "The model API did not return JSON",
        "model_bad_shape": "Unexpected reply format from the model API",
        "model_empty": "The model returned nothing (finish_reason={reason}). Reasoning models may have spent the whole budget thinking",
        "model_refused": "The model refused this request",
        "model_bad_key": "API key is invalid or lacks permission",
        "model_not_found": "Model \"{model}\" not found. Check the model name in Settings",
        "model_rate_limited": "Rate limited or out of credit. Try again later",
        "model_no_url": "Base URL is empty",
        "model_no_model": "Model name is empty",
        "cli_missing": "The claude command was not found. Install Claude Code first",
        "cli_login": "Claude Code login expired. Run `claude auth login` in a terminal",
        "cli_failed": "claude command failed: {detail}",
        "reply_unreadable": "Couldn't read the model's reply. Nothing was changed",
        "reschedule_partial": "Failed while changing \"{title}\"; the first {done} were changed: {error}",
        "store_corrupt": "The task file is damaged; writing stopped so it isn't overwritten: {path}",
        "task_missing": "That task no longer exists (maybe deleted elsewhere)",
        "google_not_installed": "Google sync is not installed. Run install.bat again and answer Y at the Google step",
        "google_no_secret": "No Google OAuth client file chosen yet. Pick one in Settings",
        "google_login_needed": "Google is not authorized yet. Click \"Connect Google\" in Settings",
    },
}

_language = "en"


def set_language(language):
    """Switch the language used by t(); unknown values fall back to English."""
    global _language
    _language = language if language in MESSAGES else "en"


def t(key, **values):
    """Look up a message in the current language and fill in {placeholders}."""
    return MESSAGES[_language][key].format(**values)
