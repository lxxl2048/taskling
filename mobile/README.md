# Taskling Mobile

The phone version of Taskling. It shows your Google Tasks and upcoming Google Calendar events in the same layout as the desktop widget, and you can install it on your home screen like an app. It works with your computer switched off.

[中文说明](README.zh-CN.md)

| Part | Folder | What it is |
| --- | --- | --- |
| Phone app (PWA) | `pwa/` | One HTML page plus a manifest, a service worker and icons. You host it on any static HTTPS site, e.g. GitHub Pages |
| Backend | `apps-script/` | `Code.gs` and `appsscript.json`. You paste them into your own Google Apps Script project; it reads and writes Google Tasks and reads your calendar |
| Self-test | `test_code_gs.js` | `node mobile/test_code_gs.js` runs the backend against fake Google services |

```
phone (PWA on GitHub Pages)  ──POST {token, action}──▶  your Apps Script web app  ──▶  Google Tasks / Calendar
```

Nothing runs on anyone else's server. The backend runs in your Google account; the page only stores its address and your token on your phone.

## What it does

| | Phone | Desktop Taskling |
| --- | --- | --- |
| Overdue / Today / Next 7 days / Later / No date, rows due within 3 days highlighted | ✓ | ✓ |
| One-off calendar events in the next 14 days, mixed into the list | ✓ | ✗ |
| Tick to complete, undo from **Done** | ✓ | ✓ |
| Add `buy milk @12-20` | ✓ | ✓ |
| Plain sentences like `tickets by next Fri` | saved as typed, no date | ✓ (AI) |
| Reschedule `push everything due today to tomorrow` | ✗ (tells you to use the desktop) | ✓ (AI) |
| `! renew passport` flag, `Work: send report` tag | ✓ | ✓ |
| Shows the last data when offline | ✓ | ✗ |
| Chinese and English interface | ✓ (follows the phone's language; change it under **SET**) | ✓ |

It reads **all** your Google Tasks lists. New tasks go to the default list (**My Tasks**), which is the list desktop Taskling syncs with. Recurring calendar events (weekly classes, shifts) are left out on purpose. If a task and an event on the same day have similar titles, only the task is shown.

## Set up the backend (once, about 10 minutes)

1. Open [script.google.com](https://script.google.com) and create a new project. Call it anything, e.g. "Taskling backend".
2. Click the gear (**Project Settings**) on the left and tick **Show "appsscript.json" manifest file in editor**.
3. Back in the editor (`<>`):
   - Open `appsscript.json` and replace everything in it with [`apps-script/appsscript.json`](apps-script/appsscript.json).
   - **Change `"timeZone"` to your own**, e.g. `"Europe/London"` or `"Asia/Shanghai"` ([list of names](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones)). "Today" and event times follow it.
   - Open `Code.gs` and replace everything in it with [`apps-script/Code.gs`](apps-script/Code.gs).
   - Press **Ctrl+S**. **Tasks** now appears under **Services**.
4. Pick `setup` in the function menu at the top and click **Run**.
   - Google asks for permission to manage your tasks and view your calendar.
   - It then warns that "Google hasn't verified this app". It's your own script, so click **Advanced → Go to … (unsafe)**.
   - When it finishes, the **Execution log** shows `New token (shown only this once): …`. Copy that token.
5. **Deploy → New deployment**, click the gear and choose **Web app**:
   - **Execute as:** Me
   - **Who has access:** **Anyone** ← must be *Anyone*, not *Only myself* (see [Troubleshooting](#troubleshooting))
   - Click **Deploy** and copy the **Web app URL**. It ends with `/exec`.

Opening that URL in a browser should show `{"ok":false,"error":"USE_APP"}`. That means the backend is up.

## Host the phone app

The files in `pwa/` need an HTTPS address. GitHub Pages is free:

1. Create a new **public** repository on GitHub, e.g. `taskling-mobile`.
2. Upload the contents of the `pwa/` folder (`index.html`, `sw.js`, `manifest.webmanifest` and the three icons) to the root of that repository.
3. **Settings → Pages → Build and deployment**: Source **Deploy from a branch**, branch **main**, folder **/ (root)**, then **Save**.
4. After a minute the page is at `https://<your-name>.github.io/taskling-mobile/`.

Any other static host works too (Netlify, Cloudflare Pages, your own server), as long as it is HTTPS. The page contains no secrets, so a public repository is fine.

## Install on your phone (once per device)

1. Open your page in **Chrome** on Android (on iPhone use **Safari**; not tested yet).
2. Paste the `/exec` URL and the token, pick a language, tap **SAVE**. Your tasks appear.
3. Chrome menu **⋮ → Add to Home screen / Install app** (Safari: **Share → Add to Home Screen**).

You enter the token **once per device**. It is stored in that browser and stays until you clear the site's data, remove the app, or run `setup` again.

**Setup link (optional).** Instead of typing, open

```
https://<your-name>.github.io/taskling-mobile/#u=<exec URL>&t=<token>
```

on the device. It fills in both fields and removes them from the address bar at once. Browsers never send the part after `#` to the server, but the link itself contains your token: send it only to yourself (e.g. your own notes or "Saved Messages"), never to a group.

## Updating

- **Changed `Code.gs`:** **Deploy → Manage deployments → ✏️ Edit → Version: New version → Deploy**. The URL stays the same; phones don't need re-entering.
- **Changed `pwa/`:** upload the new files. The phone picks them up the next time the app opens (sometimes the second time).
- **Token leaked:** run `setup` again. The old token stops working immediately; enter the new one on each device.

## Privacy and security

- The web app runs as **you** with access **Anyone**, because the page lives on another website and a browser can only call it that way. So **every request must carry the token**; requests without the right one get `TOKEN` and nothing else.
- The token is 64 random characters, stored only in your Apps Script project's Script Properties and in your devices' browsers. It is never in the page's code or your GitHub repository.
- Anyone who has **both** the `/exec` URL and the token can read and change your tasks and read your calendar. Treat the pair like a password.
- The page only ever sends the token to an address of the form `https://script.google.com/macros/s/…/exec`; a mistyped URL is refused before anything is sent.
- The calendar is read-only: the backend asks for `calendar.readonly`, not full calendar access.
- No analytics, no third-party scripts. The page talks only to your own Apps Script URL.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| **‼ Can't reach the backend**, but the `/exec` URL opens fine in your browser | The deployment's **Who has access** is *Only myself*. Your browser is signed in to Google, the app's cross-site request is not, so Google answers with a sign-in page. **Deploy → Manage deployments → ✏️ → Who has access: Anyone → Deploy** |
| **Wrong token** / the setup screen keeps coming back | Copy the token again from the latest `setup` run. Running `setup` twice replaces the first token |
| `UNKNOWN_ACTION` | Your Apps Script still has an old `Code.gs`. Paste the new one and deploy a **New version** |
| Dates are a day off / "Today" is wrong | `timeZone` in `appsscript.json` is not yours. Fix it, save, deploy a new version |
| **CAL ERR** at the bottom | Tasks loaded but the calendar didn't. Open **Executions** in the Apps Script editor to see Google's error |
| The page doesn't update after you changed it | Close the app fully and open it again (twice if needed) |

## Known limits

- No rescheduling and no AI on the phone: sentences are saved as typed. Use `task @MM-DD` for dates, or reschedule in desktop Taskling.
- Tasks can't be edited or deleted on the phone yet; use the Google Tasks app for that.
- Only the default calendar is read.
- No notifications or home-screen widget; it's a web app.
- On Android the Chinese interface uses the system font instead of KaiTi.

## For developers

Run the backend self-test with Node 18+:

```
node mobile/test_code_gs.js
```

To try the page locally, serve `pwa/` over HTTP (e.g. `python -m http.server --directory mobile/pwa`) and open it on `localhost`. Backend errors the page translates are short codes (`TOKEN`, `RESCHEDULE`, `DATE_IN_TEXT`, …); add new ones to `errors` in both languages in `index.html`. Bump `CACHE` in `sw.js` when you rename or add shell files.
