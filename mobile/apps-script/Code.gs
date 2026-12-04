// Taskling Mobile backend. Runs as a Google Apps Script web app in your own Google account:
// reads and writes Google Tasks, and reads (never writes) your default Google Calendar.
//
// The phone app lives on another website (e.g. GitHub Pages), so this web app has to be
// deployed with access "Anyone" for the browser to reach it. That is why every request must
// carry a secret token. setup() creates the token; it is kept only in this project's
// Script Properties and on your own devices.
//
// Errors the phone app should translate are returned as short codes (TOKEN, RESCHEDULE, ...).
// Anything else (for example a Google API error) is passed through as Google wrote it.

const TOKEN_KEY = 'TOKEN'
const WINDOW_DAYS = 14        // calendar events shown: today plus the next 14 days
const NOTES_MAX_CHARS = 400   // longer event descriptions are cut, to keep replies small
const SIMILAR_THRESHOLD = 0.5 // share of matching character pairs for "same title"
const DONE_DAYS = 14          // completed tasks older than this are not sent to the phone
const TITLE_MAX = 120

// "buy milk @12-20" or "buy milk @2027-1-3"
const EXPLICIT = /^([\s\S]*?)\s+@(?:(\d{4})-)?(\d{1,2})-(\d{1,2})$/
// Text that looks like it contains a date or extra detail the desktop AI would have parsed.
const DATE_OR_DETAIL = /今[天晚]|明[天早晚]|大?后天|周\s*[一二三四五六日天]|星期|礼拜|[下这本]个?[周月]|月[底初]|\d+\s*[号日月]|\d+\s*[/.]\s*\d+|之?前|提醒|备注|tomorrow|today|tonight|\b(next|this)\s|\bby\s/i
// Text that asks to move dates. The phone has no AI, so this is refused rather than saved as a task.
const RESCHEDULE = /推到|推迟|延期|延后|延到|挪到|改到|改期|往后推|提前到|postpone|reschedule|\b(move|push)\b.*\bto\b/i
const NOT_WORD = /[^\p{L}\p{N}]+/gu

// Run once from the editor: makes a new token and prints it to the execution log.
// Running it again replaces the token; the old one stops working at once.
function setup() {
  const token = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '')
  PropertiesService.getScriptProperties().setProperty(TOKEN_KEY, token)
  Logger.log('New token (shown only this once): ' + token)
}

// Opening the /exec URL in a browser lands here. It only confirms the deployment works.
function doGet() {
  return json({ ok: false, error: 'USE_APP' })
}

// The phone app posts JSON as text/plain (a "simple" request, so the browser skips the
// CORS preflight that Apps Script cannot answer): { token, action, args }
function doPost(e) {
  let request
  try {
    request = JSON.parse(e.postData.contents)
  } catch (err) {
    return json({ ok: false, error: 'BAD_REQUEST' })
  }
  const expected = PropertiesService.getScriptProperties().getProperty(TOKEN_KEY)
  if (!expected || typeof request.token !== 'string' || request.token !== expected) return json({ ok: false, error: 'TOKEN', auth: false })
  const action = ACTIONS[request.action]
  if (!action) return json({ ok: false, error: 'UNKNOWN_ACTION' })
  try {
    return json(Object.assign({ ok: true }, action(request.args || {})))
  } catch (err) {
    console.error(err)
    return json({ ok: false, error: err instanceof CodedError ? err.code : String(err && err.message || err) })
  }
}

// Action names match the desktop widget's API so the two UIs stay alike.
const ACTIONS = {
  list_tasks: () => ({ tasks: listTasks(), today: today(), time: clock(new Date()) }),
  list_events: args => ({ events: hideDuplicates(upcomingEvents(), args.tasks || []) }),
  set_status: args => setStatus(args.id, args.status),
  add: args => add(args.text || ''),
}

class CodedError extends Error {
  constructor(code) {
    super(code)
    this.code = code
  }
}

function json(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON)
}

// "Today" follows the project's time zone (appsscript.json → timeZone).
function zone() {
  return Session.getScriptTimeZone()
}

function today() {
  return Utilities.formatDate(new Date(), zone(), 'yyyy-MM-dd')
}

function clock(date) {
  return Utilities.formatDate(date, zone(), 'HH:mm')
}

// ---------- Google Tasks ----------

// Reads every task list. Task ids are sent as "listId::taskId" so set_status knows which list to change.
function listTasks() {
  const doneSince = new Date(Date.now() - DONE_DAYS * 86400000).toISOString()
  const tasks = []
  for (const list of Tasks.Tasklists.list({ maxResults: 100 }).items || []) {
    let pageToken
    do {
      const page = Tasks.Tasks.list(list.id, {
        maxResults: 100, showCompleted: true, showHidden: true, pageToken,
      })
      for (const item of page.items || []) {
        if (!item.title || item.deleted) continue
        if (item.status === 'completed' && (item.completed || '') < doneSince) continue
        tasks.push(fromGoogle(list.id, item))
      }
      pageToken = page.nextPageToken
    } while (pageToken)
  }
  return tasks
}

function fromGoogle(listId, item) {
  return {
    id: listId + '::' + item.id,
    title: item.title.trim(),
    notes: (item.notes || '').trim(),
    due: item.due ? item.due.slice(0, 10) : '',
    status: item.status,
    completedAt: item.completed || '',
  }
}

function setStatus(id, status) {
  if (status !== 'completed' && status !== 'needsAction') throw new CodedError('BAD_STATUS')
  const [listId, taskId] = String(id).split('::')
  if (!listId || !taskId) throw new CodedError('BAD_ID')
  Tasks.Tasks.patch({ status }, listId, taskId)
  return {}
}

// New tasks go to the default list ("My Tasks"), the same list Taskling's Google sync uses.
function add(text) {
  if (RESCHEDULE.test(text)) throw new CodedError('RESCHEDULE')
  const task = parseTyped(text, today())
  if (!task) return { added: '' }
  const body = { title: task.title.slice(0, TITLE_MAX) }
  if (task.due) body.due = task.due + 'T00:00:00.000Z'
  Tasks.Tasks.insert(body, '@default')
  // Taskling on the desktop would let the AI find the date in "tickets by next Fri".
  // The phone saves the text as typed and tells the app to show the @MM-DD hint.
  const hint = !task.due && DATE_OR_DETAIL.test(text) ? 'DATE_IN_TEXT' : ''
  return { added: [body.title, task.due ? task.due.slice(5) : ''].filter(Boolean).join(' · '), hint }
}

// "buy milk @12-20" → due 12-20 this year, or next year if that day has passed.
// Same rule as Taskling's parser.py.
function parseTyped(text, todayIso) {
  text = String(text).trim()
  if (!text) return null
  const match = text.match(EXPLICIT)
  if (!match || !match[1].trim()) return { title: text }
  let year = match[2]
  const monthDay = pad(match[3]) + '-' + pad(match[4])
  if (!year) {
    const thisYear = todayIso.slice(0, 4)
    year = thisYear + '-' + monthDay < todayIso ? String(Number(thisYear) + 1) : thisYear
  }
  return { title: match[1].trim(), due: year + '-' + monthDay }
}

function pad(number) {
  return String(Number(number)).padStart(2, '0')
}

// ---------- Google Calendar (read only) ----------

// One-off events in the next WINDOW_DAYS days. Recurring events (weekly classes, shifts)
// are left out: they would bury the list.
function upcomingEvents() {
  const now = new Date()
  const end = new Date(now.getTime() + (WINDOW_DAYS + 1) * 86400000)
  const todayIso = today()
  return CalendarApp.getDefaultCalendar().getEvents(now, end)
    .filter(event => !event.isRecurringEvent())
    .map(event => toItem({
      id: event.getId(),
      title: event.getTitle(),
      day: Utilities.formatDate(event.isAllDayEvent() ? event.getAllDayStartDate() : event.getStartTime(), zone(), 'yyyy-MM-dd'),
      time: event.isAllDayEvent() ? '' : clock(event.getStartTime()),
      location: event.getLocation(),
      description: event.getDescription(),
    }, todayIso))
}

// A multi-day event that started before today is shown under today, without its start time.
function toItem(event, todayIso) {
  let notes = [event.location, event.description].map(part => (part || '').trim()).filter(Boolean).join('\n')
  if (notes.length > NOTES_MAX_CHARS) notes = notes.slice(0, NOTES_MAX_CHARS).trimEnd() + '…'
  return {
    id: 'cal:' + event.id,
    kind: 'event',
    title: event.title,
    due: event.day > todayIso ? event.day : todayIso,
    time: event.day >= todayIso ? event.time : '',
    notes,
    status: 'needsAction',
  }
}

// Titles are compared by their pairs of neighbouring characters, which works for
// Chinese (no spaces) as well as English.
function bigrams(title) {
  const text = String(title).replace(NOT_WORD, '').toLowerCase()
  const grams = new Set()
  for (let i = 0; i < text.length - 1; i++) grams.add(text.slice(i, i + 2))
  if (!grams.size && text) grams.add(text)
  return grams
}

function isSimilar(first, second) {
  const a = bigrams(first)
  const b = bigrams(second)
  if (!a.size || !b.size) return false
  let shared = 0
  for (const gram of a) if (b.has(gram)) shared++
  return shared / Math.min(a.size, b.size) >= SIMILAR_THRESHOLD
}

// If a task and an event on the same day have similar titles, keep only the task
// (a task can be ticked off; an event can't).
function hideDuplicates(events, tasks) {
  return events.filter(event => !tasks.some(task => task.due === event.due && isSimilar(task.title, event.title)))
}
