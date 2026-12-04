# Taskling

A small always-on-top to-do widget for Windows that understands plain sentences — with **any AI model you choose** (OpenAI, Claude, Gemini, DeepSeek, Kimi, Qwen, OpenRouter, a local Ollama model…) or with no AI at all.

[中文说明](README.zh-CN.md)

| Task list | Settings |
| --- | --- |
| ![Task list](docs/screenshot-en.png) | ![Settings](docs/settings-en.png) |

## What it does

- Sits in a corner of your screen as a tiny tile showing how many tasks are open. Click to expand, drag to move, hide it to the tray.
- Type a sentence like `send the report by Friday` and the model turns it into a task with a due date.
- Type `push everything due today to tomorrow` and it shows which tasks would move; nothing changes until you click **CONFIRM**.
- Groups tasks into Overdue / Today / Next 7 days / Later / No date, and highlights anything due within 3 days.
- Stores tasks on your computer by default, or in **Google Tasks** if you want them on your phone too.
- Optional [phone app](mobile/README.md): the same list on your phone's home screen, with your upcoming calendar events. Works with the computer off.
- Chinese and English interface.

## Requirements

- Windows 10 or 11
- Python 3.10 – 3.13 (tested on 3.12) from [python.org](https://www.python.org/downloads/windows/). Tick **"Add python.exe to PATH"** while installing.
- Microsoft Edge WebView2 Runtime. It comes with Windows 11; on Windows 10 install it from Microsoft if the window stays blank.
- An API key from one AI provider (optional — Taskling works without AI too).

## Install

1. Download the zip from the Releases page and unzip it somewhere permanent (e.g. `Documents\Taskling`). The shortcuts point to this folder, so don't move it afterwards.
2. Double-click **`install.bat`**. It creates a private Python environment in `.venv`, installs the packages, and asks two questions:
   - *Install optional Google Tasks sync?* — answer **Y** only if you want phone sync.
   - *Start Taskling automatically when Windows starts?*
3. Taskling starts on its settings page. Pick a language, an AI model and paste your API key, click **TEST**, then **SAVE**.

Afterwards, open it from the **Taskling** shortcut on the Desktop or in the Start menu.

## Choosing an AI model

| Preset | Where to get a key | Notes |
| --- | --- | --- |
| OpenAI | platform.openai.com → API keys | |
| Anthropic Claude | platform.claude.com → API keys | Uses the official `anthropic` SDK |
| Google Gemini | aistudio.google.com → Get API key | |
| DeepSeek | platform.deepseek.com → API keys | |
| Kimi (Moonshot) | platform.moonshot.cn | International accounts: change Base URL to `https://api.moonshot.ai/v1` |
| Qwen (DashScope) | Alibaba Cloud Model Studio (Bailian) | International accounts: `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` |
| OpenRouter | openrouter.ai → Keys | One key for many models; model names look like `openai/gpt-5-mini` |
| Ollama (local) | no key | Install [Ollama](https://ollama.com), run `ollama pull qwen3`, keep it running |
| OpenAI-compatible (custom) | depends | Any Chat Completions API: LM Studio, Groq, vLLM, a company proxy… |
| Claude Code CLI | no key | Uses the `claude` command you are already signed in to |
| — (no AI) | — | Only the `@date` shorthand below is understood |

**The default model names were current in December 2026.** Providers rename models often. If **TEST** says the model wasn't found, look up the current name on the provider's model list and type it in the *Model* field. A cheap, fast model is plenty: this only turns one sentence into a title and a date.

If **TEST** reports an *empty reply*, you probably picked a reasoning model that spent its whole budget thinking; choose a "flash"/"mini"/non-reasoning model instead.

## Writing tasks

| You type | You get |
| --- | --- |
| `buy milk` | Task "buy milk", no date (no AI call) |
| `buy milk @12-20` | Due 20 December (this year, or next year if the date has passed). Works without AI |
| `send the report by Friday` | "send the report", due this Friday |
| `dentist next Tue, bring insurance card` | "dentist", due next Tuesday, note "bring insurance card" |
| `下周五前交报告` | "交报告", due next Friday — the title keeps your language |
| `push everything due today to tomorrow` | A preview of the date changes; click **CONFIRM** to apply |
| `Work: send report` | Shown with a small **Work** tag |
| `! renew passport` | Shown with an orange **!** flag |

Click a task's title to see its notes, click the box to complete it, and open **Done** at the bottom to undo. If the model can't be reached, what you typed is still saved as a task — nothing is lost.

## Google Tasks sync (optional)

Taskling then reads and writes your default Google Tasks list (**My Tasks**), so the same tasks appear in the Google Tasks app on your phone. Google requires each user to create their own free OAuth client:

1. Go to [console.cloud.google.com](https://console.cloud.google.com) and create a project.
2. **APIs & Services → Library**: search for **Google Tasks API** and click **Enable**.
3. **Google Auth Platform / OAuth consent screen**: choose **External**, enter an app name and your email.
   Then set **Publishing status** to **In production**. (In "Testing" mode Google expires the sign-in after 7 days.) You don't need Google's verification for personal use.
4. **Credentials → Create credentials → OAuth client ID**, application type **Desktop app**. Download the JSON file.
5. In Taskling's settings choose **Google Tasks**, click **Choose…** and pick that JSON file, then **Connect Google**. Your browser opens; sign in and allow access. Google warns that the app isn't verified — it's your own app, so click **Advanced → Go to …**.
6. Click **SAVE**.

Install the Google packages first (answer **Y** in `install.bat`). If you skipped it, run `install.bat` again.

## Phone app (optional)

With Google Tasks sync on, you can also put the same list on your phone. [`mobile/`](mobile/README.md) is a small web app you install to your home screen, backed by a Google Apps Script that runs in your own Google account. It shows your tasks plus one-off calendar events for the next 14 days, lets you tick tasks off and add `task @MM-DD`, and keeps the last data for offline use. Setup takes about 15 minutes; see [mobile/README.md](mobile/README.md).

## Privacy and security

- **Your tasks stay on your computer** in `%LOCALAPPDATA%\Taskling\tasks.json`, unless you choose Google Tasks.
- **The text you type is sent to the AI provider you picked** (only when it contains a date or extra detail, or looks like a reschedule). Choose *no AI* or a local Ollama model if that matters to you.
- **API keys are encrypted with Windows DPAPI** and stored per provider in `settings.json`. They only decrypt under your Windows account on this computer, and the plain key is never sent to the window's web page. Switching providers never sends one provider's key to another.
- No telemetry. Taskling only talks to the AI provider and, if enabled, Google.

## Uninstall

1. Quit Taskling (**QUIT** at the bottom, or right-click the tray icon → Quit).
2. Double-click **`uninstall.bat`** — it removes the shortcuts.
3. Delete the Taskling folder. Your tasks and settings are in `%LOCALAPPDATA%\Taskling`; delete that folder too if you don't need them.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `install.bat` says Python was not found | Install Python 3.12 from python.org with "Add python.exe to PATH" ticked, then run it again |
| The window is blank | Install the Microsoft Edge WebView2 Runtime |
| Nothing appears after starting | It may be hidden in the tray (click the orange icon). Errors are written to `%LOCALAPPDATA%\Taskling\taskling.log` |
| The window is off-screen | Quit Taskling, open `%LOCALAPPDATA%\Taskling\settings.json` and set `"anchor": null` |
| "Model not found" | Update the model name in Settings (see *Choosing an AI model*) |
| Google says sign-in expired after a week | Set the OAuth app's publishing status to **In production**, then Connect Google again |
| `install.bat` fails while Taskling is running | Quit Taskling first; Windows locks files that are in use |

Known limits: Windows only. Tasks can't be edited or deleted inside Taskling yet — edit them in the Google Tasks app, or in `tasks.json` while Taskling is closed.

## For developers

| File | What it does |
| --- | --- |
| `taskling.py` | Window, tray, dragging, and the API the web UI calls |
| `ui.html` | The whole interface (HTML/CSS/JS), including both languages |
| `ai.py` | Model providers and presets |
| `parser.py` | Turns typed text into tasks and reschedule plans |
| `store.py` | Local JSON store and Google Tasks store |
| `settings.py` | Settings file and DPAPI key encryption |
| `i18n.py` | Python-side messages in both languages |
| `shortcuts.py`, `icon.py` | Shortcuts and the icon, used by the installer |
| `test_taskling.py` | Self-tests: `.venv\Scripts\python.exe test_taskling.py` (no network or key needed) |
| `mobile/` | The phone app and its Apps Script backend. Self-test: `node mobile/test_code_gs.js` |

Run from source with `.venv\Scripts\python.exe taskling.py --expanded`. Set the `TASKLING_HOME` environment variable to use a different data folder.

## License

MIT — see [LICENSE](LICENSE).
