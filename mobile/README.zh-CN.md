# Taskling 手机版

Taskling 的手机版。它用跟电脑浮窗一样的布局，显示你的 Google Tasks 和接下来的 Google 日历活动。可以装到主屏幕上当 app 用，电脑关机也能用。

[English](README.md)

| 部分 | 目录 | 是什么 |
| --- | --- | --- |
| 手机网页（PWA） | `pwa/` | 一个 HTML 页面，加 manifest、service worker 和图标。放到任意 HTTPS 静态网站上，比如 GitHub Pages |
| 后台 | `apps-script/` | `Code.gs` 和 `appsscript.json`。粘贴到你自己的 Google Apps Script 项目里，负责读写 Google Tasks、读日历 |
| 自测 | `test_code_gs.js` | `node mobile/test_code_gs.js`，用假的 Google 服务跑一遍后台 |

```
手机（GitHub Pages 上的 PWA） ──POST {token, action}──▶ 你自己的 Apps Script 网页应用 ──▶ Google Tasks / 日历
```

不经过任何第三方服务器。后台跑在你自己的 Google 账号里，网页只在手机上存后台网址和你的口令。

## 能做什么

| | 手机版 | 电脑上的 Taskling |
| --- | --- | --- |
| 逾期 / 今天 / 7 天内 / 以后 / 无日期分组，3 天内到期整行高亮 | ✓ | ✓ |
| 接下来 14 天的一次性日历活动，混在列表里 | ✓ | ✗ |
| 勾选完成，在「已完成」里撤销 | ✓ | ✓ |
| 新增 `买牛奶 @12-20` | ✓ | ✓ |
| 一句话「下周五前买票」 | 按原文存，不拆日期 | ✓（AI） |
| 改期「今天的全部推到明天」 | ✗（会提示去电脑上改） | ✓（AI） |
| `! 续护照` 显示橙色标记，`工作：交报告` 显示小标签 | ✓ | ✓ |
| 没网时显示上次的数据 | ✓ | ✗ |
| 中英文界面 | ✓（跟手机语言走，可在 **SET** 里改） | ✓ |

手机版会读你**所有**的 Google Tasks 清单。新增的待办放进默认清单（**我的任务**），电脑上的 Taskling 同步的也是这个清单。每周重复的日历活动（上课、排班）故意不显示。同一天有标题相近的待办和日历活动时，只显示待办。

## 部署后台（只做一次，约 10 分钟）

1. 打开 [script.google.com](https://script.google.com)，新建项目，名字随意，比如「Taskling 后台」。
2. 点左边的齿轮「项目设置」，勾上「在编辑器中显示"appsscript.json"清单文件」。
3. 回到编辑器（`<>`）：
   - 打开 `appsscript.json`，用 [`apps-script/appsscript.json`](apps-script/appsscript.json) 的内容整个覆盖。
   - **把 `"timeZone"` 改成你自己的时区**，比如 `"Asia/Shanghai"`、`"Asia/Singapore"`（[时区名列表](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones)）。「今天」和活动时间都按它算。
   - 打开 `Code.gs`（中文界面叫 `代码.gs`），用 [`apps-script/Code.gs`](apps-script/Code.gs) 的内容整个覆盖。
   - 按 **Ctrl+S** 保存。左边「服务」下面会出现 **Tasks**。
4. 顶部函数下拉选 `setup`，点「运行」：
   - Google 会请求两项权限：管理你的待办、查看你的日历。
   - 然后会提示「Google 尚未验证此应用」。这是你自己的脚本，点「高级」→「转至…（不安全）」。
   - 运行完，下面的「执行日志」里有一行 `New token (shown only this once): …`。复制这个口令。
5. 「部署」→「新部署」，点齿轮选「网页应用」：
   - 执行身份：**我**
   - 有权访问的用户：**任何人**。注意一定是「任何人」，不是「仅限我自己」，原因见[常见问题](#常见问题)。
   - 点「部署」，复制「网页应用」的网址，以 `/exec` 结尾。

用浏览器打开这个网址，看到 `{"ok":false,"error":"USE_APP"}` 就说明后台已经通了。

## 托管手机网页

`pwa/` 里的文件需要一个 HTTPS 网址。GitHub Pages 是免费的：

1. 在 GitHub 新建一个**公开**仓库，比如 `taskling-mobile`。
2. 把 `pwa/` 文件夹里的内容（`index.html`、`sw.js`、`manifest.webmanifest` 和三个图标）上传到仓库根目录。
3. 「Settings → Pages → Build and deployment」：Source 选 **Deploy from a branch**，分支选 **main**，目录选 **/ (root)**，然后点 **Save**。
4. 大约一分钟后，网页就在 `https://<你的用户名>.github.io/taskling-mobile/`。

别的静态网站也可以（Netlify、Cloudflare Pages、自己的服务器），只要是 HTTPS。网页里没有任何秘密，用公开仓库没关系。

## 装到手机（每台设备一次）

1. 安卓用 **Chrome** 打开你的网页。iPhone 用 **Safari**，但还没测过。
2. 粘贴 `/exec` 网址和口令，选好语言，点 **SAVE**。你的待办就会出来。
3. Chrome 菜单「⋮ → 添加到主屏幕 / 安装应用」。Safari 是「分享 → 添加到主屏幕」。

口令**每台设备只填一次**，存在这台设备的浏览器里。只有这三种情况要重填：
- 清了这个网站的数据
- 删了这个 app
- 重新运行了 `setup`

**设置链接（可选）：** 不想打字，可以在设备上打开下面这个链接：

```
https://<你的用户名>.github.io/taskling-mobile/#u=<exec 网址>&t=<口令>
```

它会自动填好网址和口令，并马上从地址栏抹掉。浏览器不会把 `#` 后面的内容发给服务器，但这条链接本身含有口令。只发给你自己（比如自己的备忘录、Telegram「收藏夹」），别发进群里。

## 以后要改

- **改了 `Code.gs`：** 「部署」→「管理部署」→ ✏️ 编辑 → 版本选「新版本」→ 部署。网址不变，手机不用重填。
- **改了 `pwa/`：** 上传新文件即可。手机下次打开 app 时会拿到新版，有时要打开两次。
- **口令泄露了：** 再运行一次 `setup`，旧口令立刻失效。然后每台设备填一次新口令。

## 隐私与安全

- 网页应用以**你的身份**运行，访问权限是**任何人**。原因是网页在另一个网站上，浏览器只能这样跨站调用后台。所以**每个请求都必须带口令**，口令不对只会收到 `TOKEN`，别的什么都拿不到。
- 口令是 64 位随机字符，只存在两个地方：你 Apps Script 项目的「脚本属性」，和你设备的浏览器里。它不在网页代码里，也不在你的 GitHub 仓库里。
- 同时拿到 `/exec` 网址**和**口令的人，能读写你的待办、读你的日历。请把这两样当密码对待。
- 网页只会把口令发给 `https://script.google.com/macros/s/…/exec` 这种网址。网址填错会直接被拒，什么都不会发出去。
- 日历只读：后台申请的是 `calendar.readonly`，不是完整的日历权限。
- 没有统计、没有第三方脚本。网页只跟你自己的 Apps Script 网址通信。

## 常见问题

| 问题 | 怎么办 |
| --- | --- |
| 显示「‼ 连不上后台」，但浏览器直接打开 `/exec` 网址是正常的 | 部署的「有权访问的用户」是「仅限我自己」。浏览器里登录着 Google 所以能打开，app 的跨站请求不带登录状态，Google 回了一个登录页。改法：「部署」→「管理部署」→ ✏️ →「有权访问的用户：任何人」→ 部署 |
| 提示「口令不对」，或者一直跳回设置页 | 从最近一次 `setup` 的执行日志里重新复制口令。运行两次 `setup`，第一次的口令就作废了 |
| 提示「后台不认识这个操作」 | Apps Script 里还是旧的 `Code.gs`。粘贴新版，然后部署一个「新版本」 |
| 日期差一天，或者「今天」不对 | `appsscript.json` 里的 `timeZone` 不是你的时区。改好、保存，再部署一个新版本 |
| 底部显示 **CAL ERR** | 待办拿到了，日历没拿到。去 Apps Script 编辑器左边的「执行作业」看 Google 报的错 |
| 改了网页但手机上没变 | 把 app 彻底关掉再打开，必要时开两次 |

## 已知限制

- 手机上不能改期，也没有 AI，一句话会按原文存。加日期请写 `事情 @月-日`，改期去电脑上的 Taskling。
- 手机上还不能编辑或删除待办，请用 Google Tasks app。
- 只读默认日历。
- 没有通知和桌面小组件，因为它是网页应用。
- 安卓没有楷体，中文界面会用系统字体。

## 开发者

用 Node 18 以上跑后台自测：

```
node mobile/test_code_gs.js
```

本地试网页：用 HTTP 托管 `pwa/` 目录（比如 `python -m http.server --directory mobile/pwa`），然后在 `localhost` 上打开。

几点约定：
- 网页会翻译的后台错误都是短代码（`TOKEN`、`RESCHEDULE`、`DATE_IN_TEXT` 等）。新增代码时，在 `index.html` 的 `errors` 里把中英两种语言都加上。
- 新增或改名了外壳文件，要改 `sw.js` 里的 `CACHE`。
