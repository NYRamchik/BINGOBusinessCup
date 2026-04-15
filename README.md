# 📊 FLOOD Leaderboard Bot

A Telegram bot that tracks user activity in the Flood chat and displays real-time leaderboards. Automatically counts messages, reactions, and engagement to rank participants.

## Features

- 📈 **Real-time Leaderboard**: Live rankings updated as users chat
- 💬 **Message Tracking**: Counts messages per user
- 👍 **Reaction Tracking**: Tracks emoji reactions and engagement
- 🏆 **Top Rankings**: Display top 10, top 50, or all-time rankings
- 📊 **Statistics**: Per-user stats (messages, reactions, last activity)
- 💾 **Persistent Storage**: SQLite database with automatic backups
- ⚡ **Async**: Built with aiogram 3.x for high performance
- 🔐 **Admin Panel**: Commands to manage leaderboard and reset data

## Tech Stack

- **Python 3.10+**
- **aiogram 3.x** - Telegram Bot API framework
- **SQLite** - Lightweight persistent database
- **python-dotenv** - Environment variable loading

## Quick Start

### Prerequisites

- Python 3.10 or higher
- Telegram Bot Token (from @BotFather)
- Access to the Flood chat where the bot will track activity

### Local Development

1. **Clone the repository**
   ```bash
   git clone https://github.com/NYRamchik/FLOOD-LEADERBOARD-TG-BOT.git
   cd FLOOD-LEADERBOARD-TG-BOT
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
2. Create a volume at `/app/data` for persistent SQLite storage
3. Set environment variables in Railway dashboard:
   - `BOT_TOKEN` - Your Telegram bot token
   - `FLOOD_CHAT_ID` - Chat ID of the Flood chat to track
   - `ADMIN_IDS` - Comma-separated admin user IDs
4. Railway will auto-deploy on push to main branch

## Commands

See [ADMIN_COMMANDS.md](./ADMIN_COMMANDS.md) for complete reference.

### User Commands

- `/start` - Start the bot and see main menu
- `/leaderboard` - Show top 10 users by messages
- `/top50` - Show top 50 users
- `/mystats` - Show your personal statistics
- `/alltime` - Show all-time rankings

### Admin Commands

- `/reset_leaderboard` - Reset all activity data (requires confirmation)
- `/export` - Export leaderboard as CSV
- `/stats` - Show overall statistics

## Project Structure

```
.
├── bot.py                 # Main bot entry point
├── config.py              # Configuration and constants
├── database.py            # SQLite database functions
├── states.py              # FSM states
├── filters.py             # Custom filters
├── keyboards.py           # Inline keyboards
├── handlers/
│   ├── user.py            # User commands (leaderboard, stats)
│   └── admin.py           # Admin commands (reset, export)
├── requirements.txt       # Python dependencies
├── .env.example           # Environment variables template
├── DEPLOYMENT.md          # Railway deployment guide
└── ADMIN_COMMANDS.md      # Admin commands reference
```

## Database Schema

### activity table
- `id` (INTEGER PRIMARY KEY)
- `user_id` (INTEGER) - Telegram user ID
- `username` (TEXT) - Telegram @username
- `full_name` (TEXT) - User's display name
- `message_count` (INTEGER) - Total messages sent
- `reaction_count` (INTEGER) - Total reactions given
- `last_activity` (TIMESTAMP) - Last message timestamp
- `first_seen` (TIMESTAMP) - First message timestamp

## How It Works

### Tracking

1. Bot joins the Flood chat
2. Listens to all messages and reactions
3. Updates user activity in SQLite database
4. Calculates rankings in real-time

### Leaderboard Display

1. User sends `/leaderboard`
2. Bot queries top 10 users from database
3. Formats and displays rankings with emojis
4. Shows message count and last activity

### Admin Functions

1. Admin sends `/reset_leaderboard`
2. Bot asks for confirmation
3. Admin confirms with `ОЧИСТИТЬ`
4. All activity data is cleared for fresh start

## Configuration

All configuration is in `config.py`:

```python
BOT_TOKEN = os.getenv("BOT_TOKEN")
FLOOD_CHAT_ID = int(os.getenv("FLOOD_CHAT_ID"))
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").split(",")]
DB_PATH = "/app/data/activity.db"  # Persistent volume on Railway
```

## Performance

- **Handles 200+ concurrent users** with current Railway plan
- **Memory usage**: ~100-150 MB baseline
- **Database**: SQLite handles thousands of queries efficiently
- **Persistent storage**: Volume at `/app/data` survives restarts

## Troubleshooting

### Bot doesn't start
- Check `BOT_TOKEN` is valid
- Check `FLOOD_CHAT_ID` is correct
- Ensure bot is added to the Flood chat

### Leaderboard not updating
- Verify bot has permission to read messages in Flood chat
- Check database file exists at `/app/data/activity.db`
- Review logs for any errors

### Admin commands not working
- Verify your user ID is in `ADMIN_IDS`
- Ensure you're sending commands in a private chat with the bot

## License

MIT

## Support

For issues or questions, open an issue on GitHub.
