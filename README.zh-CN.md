# Taskling

一个常驻屏幕角落的 Windows 待办小浮窗，能听懂一句话。AI 模型**随你选**（OpenAI、Claude、Gemini、DeepSeek、Kimi、通义千问、OpenRouter、本地 Ollama……），也可以完全不用 AI。

[English](README.md)

| 待办列表 | 设置页 |
| --- | --- |
| ![待办列表](docs/screenshot-zh.png) | ![设置页](docs/settings-zh.png) |

## 能做什么

- 平时是屏幕角落的一个小方块，显示还有几件没做。点开展开列表，按住能拖动，也能藏到托盘。
- 输入「周五前交报告」，模型会拆成待办和截止日期。
- 输入「今天的全部推到明天」，会先列出要改哪些日期，点 **CONFIRM** 才真正修改。
- 按 逾期 / 今天 / 7 天内 / 以后 / 无日期 分组，3 天内到期的整行高亮。
- 默认存在本机；想在手机上也看到，可以改存到 **Google Tasks**。
- 可选的[手机版](mobile/README.zh-CN.md)：同一份待办装到手机主屏幕上，还能看到接下来的日历活动。电脑关机也能用。
- 界面中英文可切换。

## 需要什么

- Windows 10 或 11
- Python 3.10 – 3.13（实测 3.12），从 [python.org](https://www.python.org/downloads/windows/) 下载。安装时**勾选 "Add python.exe to PATH"**。
- Microsoft Edge WebView2 Runtime。Windows 11 自带；Windows 10 如果窗口一片空白，去微软官网装一下。
- 任意一家 AI 厂商的 API key（可选，不用 AI 也能用）。

## 安装

1. 从 Releases 页面下载 zip，解压到一个固定的位置（比如 `文档\Taskling`）。快捷方式指向这个文件夹，装好后别再挪。
2. 双击 **`install.bat`**。它会在 `.venv` 里建一个独立的 Python 环境、装好依赖，然后问两个问题：
   - *要不要装 Google Tasks 同步？* 想在手机上看到待办才选 **Y**。
   - *要不要开机自动启动？*
3. Taskling 启动后先显示设置页：选界面语言、选 AI 模型、粘贴 API key，点 **TEST** 测一下，再点 **SAVE**。

以后从桌面或开始菜单的 **Taskling** 快捷方式打开即可。

## 选 AI 模型

| 预设 | 去哪拿 key | 备注 |
| --- | --- | --- |
| OpenAI | platform.openai.com → API keys | |
| Anthropic Claude | platform.claude.com → API keys | 走官方 `anthropic` SDK |
| Google Gemini | aistudio.google.com → Get API key | |
| DeepSeek | platform.deepseek.com → API keys | |
| Kimi（月之暗面） | platform.moonshot.cn | 国际版账号把 Base URL 改成 `https://api.moonshot.ai/v1` |
| 通义千问（DashScope） | 阿里云百炼控制台 | 国际版账号用 `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` |
| OpenRouter | openrouter.ai → Keys | 一个 key 用很多家模型；模型名形如 `openai/gpt-5-mini` |
| Ollama（本地） | 不需要 | 先装 [Ollama](https://ollama.com)，运行 `ollama pull qwen3`，保持它在后台运行 |
| OpenAI 兼容（自定义） | 看服务商 | 任何兼容 Chat Completions 的接口：LM Studio、Groq、vLLM、公司内部代理…… |
| Claude Code CLI | 不需要 | 用你本机已登录的 `claude` 命令 |
| —（不用 AI） | — | 只认下面的 `@日期` 写法 |

**预设里的默认模型名是 2026 年 12 月的。** 各家改模型名很频繁，如果 **TEST** 提示找不到模型，去厂商的模型列表查当前名字，填到「模型名」里。选便宜、快的模型就够用，它只负责把一句话拆成标题和日期。

如果 **TEST** 提示「返回了空内容」，多半是选了推理模型，思考把额度用完了。换成 flash / mini 这类非推理模型。

## 怎么写待办

| 你输入 | 结果 |
| --- | --- |
| `买牛奶` | 待办「买牛奶」，无日期（不调用模型） |
| `买牛奶 @12-20` | 截止 12 月 20 日（日期已过就算明年），不用 AI 也能识别 |
| `周五前交报告` | 「交报告」，截止本周五 |
| `下周二看牙，记得带医保卡` | 「看牙」，截止下周二，备注「记得带医保卡」 |
| `send the report by Friday` | 「send the report」，标题保留你输入的语言 |
| `今天的全部推到明天` | 先预览要改的日期，点 **CONFIRM** 才生效 |
| `工作：交周报` | 显示时带一个小标签「工作」 |
| `! 续签护照` | 显示时带橙色 **!** 标记 |

点标题看备注，点方框标记完成，在底部「已完成」里可以撤销。模型连不上时，你输入的原文照样会存成待办，不会丢。

## Google Tasks 同步（可选）

开启后，Taskling 读写你 Google Tasks 的默认列表（**我的任务 / My Tasks**），手机上的 Google Tasks App 里能看到同一份待办。Google 要求每个用户自己建一个免费的 OAuth 客户端：

1. 打开 [console.cloud.google.com](https://console.cloud.google.com)，新建一个项目。
2. **APIs & Services → Library**：搜索 **Google Tasks API**，点 **Enable**。
3. **Google Auth Platform / OAuth consent screen**：选 **External**，填应用名和你的邮箱。
   然后把 **Publishing status** 改成 **In production**。（停在 "Testing" 的话，Google 每 7 天就让授权过期。）个人使用不需要通过 Google 审核。
4. **Credentials → Create credentials → OAuth client ID**，类型选 **Desktop app**，下载 JSON 文件。
5. 在 Taskling 设置里把「数据存在哪」改成 **Google Tasks**，点 **选择…** 选中这个 JSON，再点 **连接 Google**。浏览器会打开，登录并允许访问。Google 会提示「此应用未经验证」，这是你自己建的应用，点 **高级 → 继续前往**。
6. 点 **SAVE**。

需要先装好 Google 组件（`install.bat` 里选 **Y**）。当时跳过了的话，重新运行一次 `install.bat`。

## 手机版（可选）

开了 Google Tasks 同步以后，还可以把同一份待办放到手机上。[`mobile/`](mobile/README.zh-CN.md) 是一个能装到主屏幕的小网页，后台是跑在你自己 Google 账号里的 Apps Script。它能：

- 显示待办和接下来 14 天的一次性日历活动
- 勾选完成
- 用 `事情 @月-日` 新增
- 没网时显示上次的数据

部署大约 15 分钟，步骤见 [mobile/README.zh-CN.md](mobile/README.zh-CN.md)。

## 隐私与安全

- **待办默认只存在你自己电脑上**：`%LOCALAPPDATA%\Taskling\tasks.json`。只有选了 Google Tasks 才会存到 Google。
- **你输入的文字会发给你选的 AI 厂商**。只有句子里带日期或补充说明、或者看起来是要改期时才会发。介意的话可以选「不用 AI」或本地 Ollama。
- **API key 用 Windows DPAPI 加密**，按厂商分别存在 `settings.json` 里。只有你这台电脑上的这个 Windows 账户能解密，明文也不会传给窗口里的网页。切换厂商时，不会把 A 家的 key 发给 B 家。
- 没有任何统计上报。Taskling 只连你选的 AI 厂商，以及开启后的 Google。

## 卸载

1. 退出 Taskling（点底部 **QUIT**，或右键托盘图标 → 退出）。
2. 双击 **`uninstall.bat`**，删除快捷方式。
3. 删掉 Taskling 文件夹。待办和设置在 `%LOCALAPPDATA%\Taskling`，不需要的话这个文件夹也一起删。

## 常见问题

| 现象 | 解决 |
| --- | --- |
| `install.bat` 说找不到 Python | 从 python.org 装 Python 3.12，勾选 "Add python.exe to PATH"，再运行一次 |
| 窗口一片空白 | 安装 Microsoft Edge WebView2 Runtime |
| 启动后什么都没出现 | 可能藏在托盘里了（点橙色图标）。错误会写在 `%LOCALAPPDATA%\Taskling\taskling.log` |
| 窗口跑到屏幕外面 | 退出 Taskling，打开 `%LOCALAPPDATA%\Taskling\settings.json`，把 `"anchor"` 改成 `null` |
| 提示找不到模型 | 在设置里改模型名（见「选 AI 模型」） |
| Google 授权一周后失效 | 把 OAuth 应用的发布状态改成 **In production**，再点一次「连接 Google」 |
| Taskling 开着时 `install.bat` 失败 | 先退出 Taskling，Windows 会锁住正在使用的文件 |

已知限制：只支持 Windows。目前不能在 Taskling 里编辑或删除待办，要在 Google Tasks App 里改，或者在 Taskling 关闭时直接改 `tasks.json`。

## 开发者

| 文件 | 作用 |
| --- | --- |
| `taskling.py` | 窗口、托盘、拖动，以及给界面调用的接口 |
| `ui.html` | 整个界面（HTML/CSS/JS），中英文字符串都在里面 |
| `ai.py` | 各家模型的接入和预设 |
| `parser.py` | 把输入的一句话变成待办或改期计划 |
| `store.py` | 本地 JSON 存储和 Google Tasks 存储 |
| `settings.py` | 设置文件和 DPAPI 加密 |
| `i18n.py` | Python 这边的中英文提示 |
| `shortcuts.py`、`icon.py` | 安装器用的快捷方式和图标 |
| `test_taskling.py` | 自测：`.venv\Scripts\python.exe test_taskling.py`（不需要联网，也不需要 key） |
| `mobile/` | 手机版网页和它的 Apps Script 后台。自测：`node mobile/test_code_gs.js` |

从源码运行：`.venv\Scripts\python.exe taskling.py --expanded`。设置环境变量 `TASKLING_HOME` 可以换一个数据目录。

## 许可证

MIT，见 [LICENSE](LICENSE)。
