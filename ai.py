"""Connect Taskling to an AI model.

A "model" here is just a function prompt -> reply text. Four kinds are supported:
  - "openai":     any OpenAI-compatible Chat Completions API (OpenAI, Gemini, DeepSeek, Kimi,
                  Qwen, OpenRouter, Ollama, LM Studio, ...), called with the standard library
  - "anthropic":  Claude through the official anthropic SDK
  - "claude-cli": the local `claude` command (Claude Code), for people already signed in to it
  - "none":       no AI; only the "@MM-DD" shorthand is understood
"""
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

from i18n import t

TIMEOUT_S = 45
ANTHROPIC_MAX_TOKENS = 4096
ERROR_DETAIL_CHARS = 300
TEST_PROMPT = "Reply with the single word OK."

# Default model names were current in December 2026. Providers rename models often;
# the settings page lets the user change them and "Test" shows a bad name immediately.
PRESETS = [
    {"id": "none", "provider": "none", "label": "—", "base_url": "", "model": "", "key": False},
    {"id": "openai", "provider": "openai", "label": "OpenAI", "base_url": "https://api.openai.com/v1", "model": "gpt-5-mini", "key": True},
    {"id": "anthropic", "provider": "anthropic", "label": "Anthropic Claude", "base_url": "", "model": "claude-haiku-5-5", "key": True},
    {"id": "gemini", "provider": "openai", "label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-flash-latest", "key": True},
    {"id": "deepseek", "provider": "openai", "label": "DeepSeek", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-v4-flash", "key": True},
    {"id": "kimi", "provider": "openai", "label": "Kimi (Moonshot)", "base_url": "https://api.moonshot.cn/v1", "model": "kimi-k3", "key": True},
    {"id": "qwen", "provider": "openai", "label": "Qwen (DashScope)", "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-flash", "key": True},
    {"id": "openrouter", "provider": "openai", "label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "model": "openai/gpt-5-mini", "key": True},
    {"id": "ollama", "provider": "openai", "label": "Ollama (local)", "base_url": "http://localhost:11434/v1", "model": "qwen3", "key": False},
    {"id": "custom", "provider": "openai", "label": "OpenAI-compatible (custom)", "base_url": "", "model": "", "key": True},
    {"id": "claude-cli", "provider": "claude-cli", "label": "Claude Code CLI", "base_url": "", "model": "", "key": False},
]
PRESETS_BY_ID = {preset["id"]: preset for preset in PRESETS}


class ModelUnavailable(Exception):
    """The model could not be called or gave nothing usable. The message is shown to the user."""


def openai_compatible(base_url, model, api_key):
    """Return a function that sends one user message to {base_url}/chat/completions.

    Only "model" and "messages" are sent: token-limit and temperature parameters differ
    between providers (some reject max_tokens, some reject temperature), and the
    provider defaults are fine for a one-line task.
    """
    if not base_url:
        raise ModelUnavailable(t("model_no_url"))
    if not model:
        raise ModelUnavailable(t("model_no_model"))
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    def ask(prompt):
        body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
                raw = response.read()
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="replace").strip()[:ERROR_DETAIL_CHARS]
            if err.code in (401, 403):
                raise ModelUnavailable(t("model_bad_key")) from err
            if err.code == 404:
                raise ModelUnavailable(t("model_not_found", model=model) + f" ({detail})") from err
            if err.code == 429:
                raise ModelUnavailable(t("model_rate_limited")) from err
            raise ModelUnavailable(t("model_http", code=err.code, detail=detail)) from err
        except (urllib.error.URLError, OSError) as err:
            reason = getattr(err, "reason", err)
            raise ModelUnavailable(t("model_unreachable", url=base_url, reason=reason)) from err
        try:
            reply = json.loads(raw.decode("utf-8"))
        except ValueError as err:
            raise ModelUnavailable(t("model_bad_json")) from err
        try:
            choice = reply["choices"][0]
            text = choice["message"].get("content") or ""
        except (KeyError, IndexError, TypeError, AttributeError) as err:
            raise ModelUnavailable(t("model_bad_shape")) from err
        if not text.strip():
            # Reasoning models can spend their whole output budget thinking and return no text.
            raise ModelUnavailable(t("model_empty", reason=choice.get("finish_reason")))
        return text

    return ask


def anthropic_model(model, api_key, base_url=""):
    """Return a function that asks Claude through the official SDK.

    An empty api_key lets the SDK find credentials itself (ANTHROPIC_API_KEY or an
    `ant auth login` profile). base_url is optional, for proxies.
    """
    if not model:
        raise ModelUnavailable(t("model_no_model"))
    try:
        import anthropic
    except ImportError as err:
        raise ModelUnavailable(t("model_http", code="-", detail="anthropic package not installed")) from err
    options = {"timeout": TIMEOUT_S, "max_retries": 1}
    if api_key:
        options["api_key"] = api_key
    if base_url:
        options["base_url"] = base_url
    client = anthropic.Anthropic(**options)

    def ask(prompt):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=ANTHROPIC_MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.AuthenticationError as err:
            raise ModelUnavailable(t("model_bad_key")) from err
        except anthropic.PermissionDeniedError as err:
            raise ModelUnavailable(t("model_bad_key")) from err
        except anthropic.NotFoundError as err:
            raise ModelUnavailable(t("model_not_found", model=model)) from err
        except anthropic.RateLimitError as err:
            raise ModelUnavailable(t("model_rate_limited")) from err
        except anthropic.APIStatusError as err:
            raise ModelUnavailable(t("model_http", code=err.status_code, detail=str(err.message)[:ERROR_DETAIL_CHARS])) from err
        except anthropic.APIConnectionError as err:
            raise ModelUnavailable(t("model_unreachable", url=base_url or "api.anthropic.com", reason=err)) from err
        if response.stop_reason == "refusal":
            raise ModelUnavailable(t("model_refused"))
        text = "".join(block.text for block in response.content if block.type == "text")
        if not text.strip():
            raise ModelUnavailable(t("model_empty", reason=response.stop_reason))
        return text

    return ask


def claude_cli(model=""):
    """Return a function that runs `claude -p` with the prompt on stdin.

    The prompt goes through stdin, not the command line, so cmd.exe never parses it.
    --setting-sources local keeps the user's own hooks from firing on every call.
    """
    executable = shutil.which("claude.cmd") or shutil.which("claude")
    if not executable:
        raise ModelUnavailable(t("cli_missing"))
    command = [executable, "-p", "--setting-sources", "local", "--strict-mcp-config",
               "--no-session-persistence", "--max-turns", "1"]
    if model:
        command += ["--model", model]

    def ask(prompt):
        try:
            process = subprocess.run(
                command,
                input=prompt.encode("utf-8"),
                capture_output=True,
                timeout=TIMEOUT_S,
                creationflags=subprocess.CREATE_NO_WINDOW,
                cwd=os.path.expanduser("~"),
            )
        except (OSError, subprocess.SubprocessError) as err:
            raise ModelUnavailable(t("cli_failed", detail=repr(err))) from err
        reply = process.stdout.decode("utf-8", errors="replace")
        if process.returncode != 0:
            if "authenticate" in reply.lower() or "login" in reply.lower():
                raise ModelUnavailable(t("cli_login"))
            raise ModelUnavailable(t("cli_failed", detail=reply.strip()[:ERROR_DETAIL_CHARS] or process.returncode))
        return reply

    return ask


def make_model(preset_id, base_url, model, api_key):
    """Build the ask(prompt) function for a preset, or return None when AI is turned off."""
    preset = PRESETS_BY_ID.get(preset_id, PRESETS_BY_ID["none"])
    provider = preset["provider"]
    if provider == "none":
        return None
    if provider == "anthropic":
        return anthropic_model(model, api_key, base_url)
    if provider == "claude-cli":
        return claude_cli(model)
    return openai_compatible(base_url, model, api_key)


def check_model(ask):
    """Send a tiny prompt; returns (reply snippet, seconds taken). Raises ModelUnavailable on failure."""
    started = time.monotonic()
    reply = ask(TEST_PROMPT)
    return reply.strip()[:40], round(time.monotonic() - started, 1)
