# 🎮 BINGO Business Cup Bot

A Telegram bot for the Business Cup 2026 event. Players complete 16 challenges (BINGO grid) to win. Admins can manage tasks, upload reference photos, and review submissions.

## Features

- 📋 **16 Challenges**: Photo, text, and link submissions
- 📸 **Reference Photos**: Admins can upload example photos for each task
- ✅ **Progress Tracking**: Real-time user progress and completion status
- 🏆 **Winner Detection**: Automatic notification when player completes all 16 tasks
- 📊 **Export**: CSV and XLSX export of all submissions
- 🔐 **Admin Panel**: Full task and submission management
- 💾 **PostgreSQL**: Persistent data storage
- ⚡ **Async**: Built with aiogram 3.x for high performance

## Tech Stack

- **Python 3.10+**
- **aiogram 3.x** — Telegram Bot API framework
- **asyncpg** — PostgreSQL async driver
- **openpyxl** — Excel export
- **python-dotenv** — Environment variable loading

## Quick Start

### Prerequisites

- Python 3.10 or higher
- PostgreSQL 12+
- Telegram Bot Token (from @BotFather)

### Local Development

1. **Clone the repository**
   ```bash
   git clone https://github.com/NYRamchik/BINGOBusinessCup.git
   cd BINGOBusinessCup
   ```

2. **Create virtual environment**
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

## Deployment on Railway

See [DEPLOYMENT.md](./DEPLOYMENT.md) for detailed Railway setup instructions.

### Quick Deploy

1. Connect your GitHub repository to Railway
2. Set environment variables in Railway dashboard:
   - `BOT_TOKEN` — Your Telegram bot token
   - `DATABASE_URL` — PostgreSQL connection string (set automatically by Railway)
   - `ADMIN_IDS` — Comma-separated admin user IDs
   - `ADMIN_CHAT_ID` — Chat ID for admin notifications
3. Railway will auto-deploy on push to main branch

## Admin Commands

See [ADMIN_COMMANDS.md](./ADMIN_COMMANDS.md) for complete admin reference.

### Key Commands

| Command | Who | Description |
|---------|-----|-------------|
| `/start` | Everyone | Main menu with BINGO grid |
| `/tasks` | Everyone | List all 16 challenges |
| `/cancel` | Everyone | Cancel current proof submission |
| `/upload_task` | Admin | Upload task reference photo + description |
| `/edit_desc` | Admin | Edit task description only |
| `/list_tasks` | Admin | List all tasks with status |
| `/export` | Admin | Export results as XLSX (Excel) |
| `/exportcsv` | Admin | Export results as CSV |
| `/clear_game` | Admin | Clear all game data for new event |

## Project Structure

```
.
├── bot.py                    # Main bot entry point
├── config.py                 # Configuration, task definitions, and constants
├── database.py               # Database functions and initialization (asyncpg)
├── states.py                 # FSM states (ProofUpload, ClearGame)
├── filters.py                # Custom IsAdmin filter
├── keyboards.py              # Inline keyboards
├── middleware/
│   └── album.py              # Album grouping middleware (multi-photo support)
├── handlers/
│   ├── user.py               # User commands and task submission
│   ├── admin.py              # Admin export, approve/reject, and game management
│   └── admin_tasks.py        # Task upload and editing
├── data/
│   └── tasks_init.py         # Initial 16 task definitions (seed data)
├── migrations/
│   └── add_tasks_table.sql   # Database schema reference
├── requirements.txt          # Python dependencies
├── .env.example              # Environment variables template
├── DEPLOYMENT.md             # Railway deployment guide
└── ADMIN_COMMANDS.md         # Admin commands reference
```

## Database Schema

### users table
- `user_id` (BIGINT PRIMARY KEY) — Telegram user ID
- `username` (TEXT) — Telegram @username or display name
- `task_1` to `task_16` (INTEGER) — 1 if completed, 0 if not
- `ts_1` to `ts_16` (TEXT) — ISO timestamp of completion
- `notified_win` (INTEGER) — 1 if winner notification has been sent
- `ts_win` (TEXT) — ISO timestamp of win moment

### tasks table
- `id` (SERIAL PRIMARY KEY)
- `task_number` (INT UNIQUE) — 1–16
- `name` (VARCHAR) — Short task name
- `description` (TEXT) — Full task description shown to users
- `submission_type` (VARCHAR) — `photo`, `text`, `link`, or `photo_text`
- `reference_photo_url` (TEXT) — Telegram file_id of the example photo
- `created_at`, `updated_at` (TIMESTAMP)

### task_submissions table
- `id` (SERIAL PRIMARY KEY)
- `user_id` (BIGINT) — References the submitting user
- `task_id` (INT) — References tasks.id
- `submission_data` (JSONB) — `{photo_file_ids: [...]}`, `{text: "..."}`, or `{link: "..."}`
- `submitted_at` (TIMESTAMP)

## Configuration

All configuration is loaded from environment variables in `config.py`:

```python
BOT_TOKEN      = os.getenv("BOT_TOKEN")
DATABASE_URL   = os.getenv("DATABASE_URL")
ADMIN_IDS      = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",")]
ADMIN_CHAT_ID  = int(os.getenv("ADMIN_CHAT_ID", "0"))
ALBUM_LATENCY  = 0.7   # Seconds to wait and group photos into albums
WIN_THRESHOLD  = 16    # Tasks needed to win
```

Task names, descriptions, and submission types are also defined in `config.py` and seeded into the database on first run via `data/tasks_init.py`.

## How It Works

### User Flow

1. User sends `/start` → Gets main menu with 4×4 BINGO grid
2. User taps a task button → Sees description + reference photo (if uploaded)
3. User submits proof (photo/text/link) → Forwarded to admin chat for review
4. Admin clicks **Approve** → Task marked complete, user notified with updated progress
5. Admin clicks **Reject** → User notified and can resubmit
6. User completes all 16 tasks → Automatic winner notification sent to user and admin chat

### Admin Flow

1. Admin sends `/upload_task` → Uploads reference photo + description for a task
2. Admin sends `/list_tasks` → Reviews all tasks and their photo status
3. Admin monitors the admin chat for incoming proof submissions
4. Admin sends `/export` → Gets XLSX with all submissions and progress
5. Admin sends `/clear_game` → Resets all data for a new event (requires confirmation)

## Troubleshooting

### Bot doesn't start
- Check `BOT_TOKEN` is valid and not expired
- Check `DATABASE_URL` is correct and PostgreSQL is accessible
- Check `ADMIN_CHAT_ID` is set (bot will refuse to start without it)

### Photos not uploading
- Telegram file_ids are permanent for bots — no expiry concern
- Ensure the bot has permission to send media in the target chat

### Admin commands not working
- Verify your Telegram user ID is listed in `ADMIN_IDS`
- IDs must be integers separated by commas, with no spaces

### Database errors on startup
- The bot auto-creates all tables on first run via `init_db()`
- If migrating from an older schema, missing columns are added automatically

## License

MIT

## Support

For issues or questions, open an issue on GitHub.
