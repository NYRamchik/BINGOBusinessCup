# 🎯 BINGO Business Cup Bot

A Telegram bot for managing BINGO Business Cup events. Players complete a 4×4 grid of 16 challenges by submitting photo, text, or link proofs. Admins review submissions, manage tasks, and export results — all from within Telegram.

## 📋 Table of Contents

- [Features](#-features)
- [System Requirements](#️-system-requirements)
- [Installation](#-installation)
- [Configuration](#️-configuration)
- [Commands](#-commands)
- [Functions](#-functions)
- [Database Schema](#-database-schema)
- [Deployment](#-deployment)
- [Performance & Scaling](#-performance--scaling)
- [Troubleshooting](#-troubleshooting)

---

## ✨ Features

- ✅ User registration and progress tracking
- ✅ 4×4 BINGO grid with 16 real event challenges
- ✅ Photo, text, and link proof submissions
- ✅ Multi-photo album support (send multiple photos at once)
- ✅ Admin review workflow — approve or reject proofs inline
- ✅ Reference photo upload per task (shown to users as an example)
- ✅ Automatic winner detection and notification
- ✅ XLSX and CSV export of all results
- ✅ Task description editing without redeployment
- ✅ Safe game reset with confirmation flow
- ✅ PostgreSQL for persistent storage with auto-migration
- ✅ Fully async — built on aiogram 3 and asyncpg

---

## 🖥️ System Requirements

### Minimum
- Python 3.10+
- PostgreSQL 12+
- 128 MB RAM
- 1 vCPU

### Recommended (Production)
- Python 3.12+
- PostgreSQL 14+
- 256 MB RAM
- 1 vCPU

> **Note:** Redis is not required. FSM state is stored in-process with `MemoryStorage`. For multi-instance deployments, switch to `RedisStorage` from `aiogram-contrib`.

---

## 📦 Installation

### Local Development

1. **Clone the repository**
   ```bash
   git clone https://github.com/NYRamchik/BINGOBusinessCup.git
   cd BINGOBusinessCup
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your values
   ```

5. **Run the bot**
   ```bash
   python bot.py
   ```

   On first run, `init_db()` automatically creates all tables and seeds the 16 tasks into the database.

### Docker Deployment

```bash
docker build -t bingo-bot .
docker run \
  -e BOT_TOKEN=your_token \
  -e DATABASE_URL=postgresql://user:password@host:5432/bingo_db \
  -e ADMIN_IDS=123456789 \
  -e ADMIN_CHAT_ID=-1001234567890 \
  bingo-bot
```

---

## ⚙️ Configuration

All configuration is loaded from environment variables via `python-dotenv`. Create a `.env` file in the project root:

```env
# Telegram Bot
BOT_TOKEN=your_bot_token_from_botfather

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/bingo_db

# Admin access — comma-separated Telegram user IDs
ADMIN_IDS=123456789,987654321

# Admin chat — group or channel where proof submissions are sent for review
ADMIN_CHAT_ID=-1001234567890
```

### Environment Variable Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | ✅ Yes | Telegram bot token from @BotFather |
| `DATABASE_URL` | ✅ Yes | PostgreSQL connection string (`postgresql://...`) |
| `ADMIN_IDS` | ✅ Yes | Comma-separated Telegram user IDs with admin access |
| `ADMIN_CHAT_ID` | ✅ Yes | Chat ID where proof submissions are forwarded for review |

### Internal Constants (in `config.py`)

```python
ALBUM_LATENCY = 0.7   # Seconds to wait before flushing a multi-photo album
WIN_THRESHOLD = 16    # Number of tasks required to win
```

### Getting Your BOT_TOKEN

1. Open Telegram and find [@BotFather](https://t.me/BotFather)
2. Send `/newbot` and follow the prompts
3. Copy the token (format: `123456789:ABCdef...`) into your `.env`

### Getting ADMIN_CHAT_ID

1. Create a private group or channel for admin notifications
2. Add your bot to the group
3. Forward any message from the group to [@userinfobot](https://t.me/userinfobot) to get the chat ID
4. Group IDs are typically negative (e.g., `-1001234567890`)

---

## 🎮 Commands

### User Commands

| Command | Description |
|---------|-------------|
| `/start` | Register and open the main BINGO grid menu |
| `/tasks` | List all 16 challenges with descriptions and submission format |
| `/cancel` | Cancel the current proof submission and return to the menu |

**Inline interactions:**
- Tap any task button in the BINGO grid to see its description and reference photo (if uploaded)
- Send a photo, text, or link as proof — the bot routes it to the admin chat automatically

### Admin Commands

| Command | Description |
|---------|-------------|
| `/upload_task` | Upload a reference photo and description for a task (steps: number → photo → description) |
| `/edit_desc` | Edit only the description of a task without changing its photo |
| `/list_tasks` | List all 16 tasks with their submission type and reference photo status |
| `/export` | Export all results as a formatted XLSX (Excel) file |
| `/exportcsv` | Export all results as a UTF-8 CSV file |
| `/clear_game` | Reset all user progress and submissions (requires typing `ОЧИСТИТЬ` to confirm) |

> Admin access is controlled by the `ADMIN_IDS` environment variable. Only users whose Telegram ID is listed there can use admin commands.

### Submission Review (no command needed)

When a user submits proof, it appears in the admin chat automatically with **Approve ✅** and **Reject ❌** inline buttons:

- **Approve** — marks the task complete, notifies the user with updated progress, and checks for a winner
- **Reject** — notifies the user their proof was rejected so they can resubmit

---

## 🔧 Functions

### Database Functions (`database.py`)

#### `init_db()`
Initialises the database on startup. Creates all tables if they don't exist, runs column-level auto-migrations for schema upgrades, and seeds the 16 tasks if the `tasks` table is empty. Called once at bot startup.

```python
await init_db()
```

---

#### `ensure_user(user_id, username)`
Registers a new user or updates their username if they already exist. Called on every `/start`.

**Parameters:**
- `user_id` (int): Telegram user ID
- `username` (str): Telegram @username or display name

```python
await ensure_user(123456789, "john_doe")
```

---

#### `get_user_tasks(user_id)`
Returns the completion status of all 16 tasks for a user.

**Parameters:**
- `user_id` (int): Telegram user ID

**Returns:** `dict[int, bool]` — task number → completed (True/False)

```python
done = await get_user_tasks(123456789)
completed_count = sum(done.values())  # e.g. 7
```

---

#### `complete_task(user_id, task_id)`
Marks a task as completed and records the timestamp. Returns the new total number of completed tasks.

**Parameters:**
- `user_id` (int): Telegram user ID
- `task_id` (int): Task number (1–16)

**Returns:** `int` — total tasks completed after this update

```python
total_done = await complete_task(123456789, 5)
```

---

#### `is_task_done(user_id, task_id)`
Checks whether a specific task is already completed by the user.

**Parameters:**
- `user_id` (int): Telegram user ID
- `task_id` (int): Task number (1–16)

**Returns:** `bool`

```python
if await is_task_done(123456789, 3):
    print("Already done!")
```

---

#### `was_notified_win(user_id)` / `mark_notified_win(user_id)`
Guards the winner notification so it fires only once per user. `was_notified_win` checks the flag; `mark_notified_win` sets it and records the win timestamp.

```python
if not await was_notified_win(user_id):
    await mark_notified_win(user_id)
    # send congratulations
```

---

#### `get_all_tasks()`
Returns all 16 task records from the database, ordered by task number.

**Returns:** `list[asyncpg.Record]`

```python
tasks = await get_all_tasks()
for task in tasks:
    print(task["task_number"], task["name"], task["submission_type"])
```

---

#### `get_task_by_number(task_number)`
Fetches a single task record by its number (1–16).

**Parameters:**
- `task_number` (int): Task number

**Returns:** `asyncpg.Record | None`

```python
task = await get_task_by_number(1)
print(task["description"], task["reference_photo_url"])
```

---

#### `get_task_by_id(task_id)`
Fetches a single task record by its primary key.

**Parameters:**
- `task_id` (int): Database primary key

**Returns:** `asyncpg.Record | None`

```python
task = await get_task_by_id(3)
```

---

#### `update_task_reference_photo(task_number, photo_file_id)`
Updates the reference photo (Telegram `file_id`) for a task.

**Parameters:**
- `task_number` (int): Task number (1–16)
- `photo_file_id` (str): Telegram file_id of the uploaded photo

**Returns:** `bool` — True if the task was found and updated

```python
ok = await update_task_reference_photo(1, "AgACAgIAAxkBAAI...")
```

---

#### `update_task_description(task_number, description)`
Updates the description text for a task.

**Parameters:**
- `task_number` (int): Task number (1–16)
- `description` (str): New description text

**Returns:** `bool` — True if the task was found and updated

```python
ok = await update_task_description(1, "Take a selfie at the main banner.")
```

---

#### `save_task_submission(user_id, task_number, submission_data)`
Saves a user's proof submission to the `task_submissions` table.

**Parameters:**
- `user_id` (int): Telegram user ID
- `task_number` (int): Task number (1–16)
- `submission_data` (dict): `{"photo_file_ids": [...]}`, `{"text": "..."}`, or `{"link": "..."}`

**Returns:** `asyncpg.Record | None` — the inserted row, or None if the task wasn't found

```python
await save_task_submission(123456789, 1, {"photo_file_ids": ["AgACAgIA..."]})
await save_task_submission(123456789, 11, {"text": "Our team manifesto..."})
await save_task_submission(123456789, 8, {"link": "https://linkedin.com/..."})
```

---

#### `export_xlsx()`
Generates a formatted Excel workbook with all user results. Completed tasks are highlighted green (✓), incomplete tasks red (✗). Winners are highlighted in the `ts_win` column.

**Returns:** `bytes` — raw XLSX file content

```python
xlsx_bytes = await export_xlsx()
# Send as a Telegram document
```

---

#### `export_csv()`
Generates a UTF-8 CSV (with BOM for Excel compatibility) of all user results.

**Returns:** `bytes` — raw CSV file content

```python
csv_bytes = await export_csv()
```

---

#### `clear_all_task_submissions()`
Deletes all rows from the `task_submissions` table. Used during game reset. **Irreversible.**

```python
await clear_all_task_submissions()
```

---

#### `reset_all_user_progress()`
Resets all `task_N`, `ts_N`, `notified_win`, and `ts_win` columns to zero/NULL for every user. Task definitions in the `tasks` table are not affected. **Irreversible.**

```python
await reset_all_user_progress()
```

---

### Handler Functions

#### `cmd_start` (`handlers/user.py`)
Handles `/start`. Registers the user via `ensure_user`, fetches their task completion status, and sends the 4×4 BINGO grid keyboard with current progress.

#### `cmd_tasks` (`handlers/user.py`)
Handles `/tasks`. Fetches all tasks from the database and sends a numbered list with descriptions and submission format hints. Splits into multiple messages if the text exceeds Telegram's 4096-character limit.

#### `task_selected` (`handlers/user.py`)
Handles taps on task buttons in the BINGO grid. Checks if the task is already done, sets FSM state to `ProofUpload.waiting_for_proof`, and sends the task description with reference photo (if available).

#### `proof_photo_received` (`handlers/user.py`)
Handles photo proof submissions. Supports single photos and multi-photo albums (via `AlbumMiddleware`). Saves the submission to the database and forwards it to the admin chat with Approve/Reject buttons.

#### `proof_text_received` (`handlers/user.py`)
Handles text and link proof submissions. Detects whether the input is a URL or plain text, saves the appropriate submission type, and forwards to the admin chat.

#### `approve_task` (`handlers/admin.py`)
Handles the **Approve** button callback. Marks the task complete, notifies the user with updated progress, edits the admin message to show who approved it, and triggers winner detection.

#### `reject_task` (`handlers/admin.py`)
Handles the **Reject** button callback. Notifies the user their proof was rejected and they can resubmit. Edits the admin message to show who rejected it.

#### `_check_winner` (`handlers/admin.py`)
Internal function called after every approval. If the user has reached `WIN_THRESHOLD` (16) completed tasks and hasn't been notified yet, sends a winner congratulation to the user and a winner alert to the admin chat.

---

### Middleware

#### `AlbumMiddleware` (`middleware/album.py`)
Groups multi-photo Telegram messages (which arrive as separate updates with the same `media_group_id`) into a single handler call. Waits `ALBUM_LATENCY` seconds (default: 0.7s) after the last photo before flushing the group. The full list of messages is passed to the handler as `data["album"]`. Single messages pass through unchanged with `data["album"] = None`.

---

### Keyboards (`keyboards.py`)

#### `main_menu_keyboard(done_tasks)`
Builds the 4×4 BINGO grid inline keyboard. Completed tasks are prefixed with ✅.

**Parameters:**
- `done_tasks` (dict[int, bool]): Task completion map from `get_user_tasks()`

**Returns:** `InlineKeyboardMarkup`

#### `admin_review_keyboard(user_id, task_id)`
Builds the Approve/Reject inline keyboard attached to proof submissions in the admin chat.

**Parameters:**
- `user_id` (int): Submitting user's Telegram ID
- `task_id` (int): Task number

**Returns:** `InlineKeyboardMarkup`

---

## 💾 Database Schema

### `users` table

```sql
CREATE TABLE users (
    user_id      BIGINT PRIMARY KEY,
    username     TEXT,
    task_1       INTEGER NOT NULL DEFAULT 0,
    ts_1         TEXT,
    -- ... task_2 through task_15 follow the same pattern ...
    task_16      INTEGER NOT NULL DEFAULT 0,
    ts_16        TEXT,
    notified_win INTEGER NOT NULL DEFAULT 0,
    ts_win       TEXT
);
```

- `task_N` — `1` if completed, `0` if not
- `ts_N` — ISO 8601 UTC timestamp of completion, or NULL
- `notified_win` — `1` if the winner notification has been sent (prevents duplicates)
- `ts_win` — ISO 8601 UTC timestamp of the moment the user completed all 16 tasks

### `tasks` table

```sql
CREATE TABLE tasks (
    id                   SERIAL PRIMARY KEY,
    task_number          INT UNIQUE NOT NULL,
    name                 VARCHAR(255) NOT NULL,
    description          TEXT NOT NULL,
    submission_type      VARCHAR(100) NOT NULL,  -- 'photo', 'text', 'link', 'photo_text'
    reference_photo_url  TEXT,                   -- Telegram file_id of the example photo
    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### `task_submissions` table

```sql
CREATE TABLE task_submissions (
    id               SERIAL PRIMARY KEY,
    user_id          BIGINT NOT NULL,
    task_id          INT NOT NULL REFERENCES tasks(id),
    submission_data  JSONB NOT NULL,  -- {"photo_file_ids": [...]}, {"text": "..."}, or {"link": "..."}
    submitted_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_task_submissions_user ON task_submissions(user_id);
CREATE INDEX idx_task_submissions_task ON task_submissions(task_id);
```

> The schema is managed automatically by `init_db()` in `database.py`. Tables are created on first run, and missing columns are added via `ALTER TABLE` on subsequent runs — no manual migration steps required.

---

## 🚀 Deployment

### Railway (Recommended)

See [DEPLOYMENT.md](./DEPLOYMENT.md) for the full step-by-step guide.

**Quick summary:**

1. Connect your GitHub repository to [Railway](https://railway.app)
2. Add a **PostgreSQL** service — Railway injects `DATABASE_URL` automatically
3. Set the following environment variables in the Railway dashboard:
   - `BOT_TOKEN`
   - `ADMIN_IDS`
   - `ADMIN_CHAT_ID`
4. Push to `main` — Railway auto-deploys on every push

**Expected startup log output:**
```
База данных инициализирована / мигрирована.
✅ FSM storage initialized (MemoryStorage)
✅ Bot instance created
✅ Dispatcher created
✅ Middleware registered
✅ Routers registered
🚀 Starting polling...
```

### Manual / Docker Deployment

```bash
# Build the image
docker build -t bingo-bot:latest .

# Run with environment variables
docker run -d \
  -e BOT_TOKEN=your_token \
  -e DATABASE_URL=postgresql://user:password@host:5432/bingo_db \
  -e ADMIN_IDS=123456789 \
  -e ADMIN_CHAT_ID=-1001234567890 \
  bingo-bot:latest
```

---

## 📊 Performance & Scaling

The bot is I/O-bound (async polling + database queries). CPU usage is minimal.

| Metric | Value |
|--------|-------|
| **Memory baseline** | ~120–150 MB |
| **Concurrency model** | Fully async (asyncio + aiogram 3) |
| **FSM storage** | In-process `MemoryStorage` (single instance) |
| **Database driver** | asyncpg (connection pool) |
| **Album grouping latency** | 0.7 seconds |

**For high-traffic deployments:**
- Switch FSM storage from `MemoryStorage` to `RedisStorage` to support multiple bot instances
- Add a PostgreSQL connection pooler (e.g., PgBouncer) if connection count becomes a bottleneck
- Railway's built-in metrics (CPU, memory, logs) are sufficient for monitoring at typical event scale

---

## 🐛 Troubleshooting

### Bot doesn't start

- Verify `BOT_TOKEN` is valid — test with `https://api.telegram.org/bot<TOKEN>/getMe`
- Ensure `ADMIN_CHAT_ID` is set — the bot raises a `ValueError` on startup if it's missing
- Check `DATABASE_URL` is reachable from the deployment environment

```bash
# Test database connectivity
psql $DATABASE_URL -c "SELECT 1"
```

### Admin commands not working

- Confirm your Telegram user ID is listed in `ADMIN_IDS`
- IDs must be plain integers separated by commas (e.g., `123456789,987654321`)
- Get your ID by messaging [@userinfobot](https://t.me/userinfobot)

### Photos not appearing in admin chat

- Ensure the bot is a member of the admin group/channel
- For groups, the bot may need permission to send media messages

### Database errors on startup

- The bot auto-creates all tables via `init_db()` — no manual SQL needed
- If upgrading from an older schema, missing columns are added automatically via `ALTER TABLE`
- Check Railway logs for the specific error message

### Bot not responding to messages

- Only one polling instance is allowed per bot token — stop any other running instances
- Check Railway logs for unhandled exceptions
- Verify the bot is not in webhook mode (polling and webhooks are mutually exclusive)

---

## 📁 Project Structure

```
.
├── bot.py                    # Entry point — initialises DB, registers routers, starts polling
├── config.py                 # Environment variables, task definitions, and constants
├── database.py               # All PostgreSQL operations via asyncpg
├── states.py                 # FSM state groups (ProofUpload, ClearGame)
├── filters.py                # IsAdmin filter
├── keyboards.py              # Inline keyboard builders
├── middleware/
│   └── album.py              # Multi-photo album grouping middleware
├── handlers/
│   ├── user.py               # /start, /tasks, /cancel, proof submission handlers
│   ├── admin.py              # Approve/reject callbacks, /export, /exportcsv, /clear_game
│   └── admin_tasks.py        # /upload_task, /edit_desc, /list_tasks
├── data/
│   └── tasks_init.py         # Seed data for the 16 tasks (used by init_db)
├── migrations/
│   └── add_tasks_table.sql   # SQL schema reference
├── requirements.txt          # Python dependencies
├── DEPLOYMENT.md             # Full Railway deployment guide
└── ADMIN_COMMANDS.md         # Complete admin command reference
```

---

## 🔗 Additional Documentation

- [DEPLOYMENT.md](./DEPLOYMENT.md) — Step-by-step Railway deployment guide
- [ADMIN_COMMANDS.md](./ADMIN_COMMANDS.md) — Complete admin command reference with examples and workflows

---

## 📄 License

MIT

## 👥 Contributors

- [NYRamchik](https://github.com/NYRamchik) — Main Developer

---

**Version:** 1.0.0 | **Framework:** aiogram 3.4.1 | **Database:** PostgreSQL (asyncpg)
