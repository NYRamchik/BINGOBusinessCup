# 🚀 Deployment on Railway

This guide walks through deploying the BINGOBusinessCup bot on Railway.

## Prerequisites

- GitHub account with the repository
- Railway account (free tier available at [railway.app](https://railway.app))
- Telegram Bot Token from @BotFather
- A Telegram group or channel to use as the admin chat

## Step 1: Create Railway Project

1. Go to [railway.app](https://railway.app)
2. Click **New Project**
3. Select **Deploy from GitHub repo**
4. Connect your GitHub account and select the `BINGOBusinessCup` repository
5. Railway will detect the Python project and prepare a deployment

## Step 2: Add PostgreSQL Database

1. In the Railway project dashboard, click **Add Service**
2. Select **Database → PostgreSQL**
3. Railway creates a managed PostgreSQL instance automatically
4. The `DATABASE_URL` environment variable is injected into your service automatically — no manual configuration needed

## Step 3: Configure Environment Variables

In the Railway dashboard, navigate to your bot service → **Variables** tab and add:

```
BOT_TOKEN=<your_telegram_bot_token>
ADMIN_IDS=<comma_separated_user_ids>
ADMIN_CHAT_ID=<your_admin_chat_id>
```

`DATABASE_URL` is provided automatically by Railway's PostgreSQL service.

### Getting Your Values

**BOT_TOKEN**:
- Message [@BotFather](https://t.me/BotFather) on Telegram
- Create a new bot with `/newbot` and follow the prompts
- Copy the token (format: `123456789:ABCdef...`)

**ADMIN_IDS**:
- Message [@userinfobot](https://t.me/userinfobot) on Telegram to get your user ID
- Format: `123456789` for one admin, `123456789,987654321` for multiple
- These users will have access to all admin commands

**ADMIN_CHAT_ID**:
- Create a private group or channel for admin notifications
- Add your bot to the group
- Forward any message from the group to [@userinfobot](https://t.me/userinfobot) to get the chat ID
- Group IDs are typically negative (e.g., `-1001234567890`)

## Step 4: Deploy

Railway deploys automatically when you push to the main branch. For the first deploy:

1. Push your code to the main branch:
   ```bash
   git push origin main
   ```

2. Railway will:
   - Install dependencies from `requirements.txt`
   - Start the bot with `python bot.py`
   - Initialize the PostgreSQL database and seed the 16 tasks on first run

3. Check the **Logs** tab in Railway dashboard to confirm the bot started successfully. You should see:
   ```
   База данных инициализирована / мигрирована.
   ✅ FSM storage initialized (MemoryStorage)
   ✅ Bot instance created
   ✅ Dispatcher created
   ✅ Middleware registered
   ✅ Routers registered
   🚀 Starting polling...
   ```

## Step 5: Verify Deployment

1. Send `/start` to your bot on Telegram — you should see the BINGO grid
2. As an admin, send `/list_tasks` to verify all 16 tasks are in the database
3. Check Railway logs for any errors

## Updating the Bot

Push changes to the main branch and Railway redeploys automatically:

```bash
git add .
git commit -m "your change"
git push origin main
```

Railway performs zero-downtime redeploys — the old instance stays up until the new one is healthy.

## Database Migrations

The bot handles schema migrations automatically on startup via `init_db()` in `database.py`. It:
- Creates all tables if they don't exist
- Adds any missing columns to existing tables (safe for upgrades)
- Seeds the 16 tasks if the `tasks` table is empty

No manual migration steps are required when deploying updates.

## Environment Variable Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | ✅ Yes | Telegram bot token from @BotFather |
| `DATABASE_URL` | ✅ Yes | PostgreSQL connection string (auto-set by Railway) |
| `ADMIN_IDS` | ✅ Yes | Comma-separated Telegram user IDs for admins |
| `ADMIN_CHAT_ID` | ✅ Yes | Chat ID where proof submissions are sent for review |

## Troubleshooting

### Bot not responding after deploy
- Check Railway logs for startup errors
- Verify `BOT_TOKEN` is correct and the bot is not already running elsewhere (only one polling instance allowed)
- Ensure `ADMIN_CHAT_ID` is set — the bot raises an error on startup if it's missing

### Database connection errors
- Confirm the PostgreSQL service is running in Railway dashboard
- Verify `DATABASE_URL` is linked from the PostgreSQL service (check Variables tab — it should show as a reference, not a plain string)
- Railway's internal `DATABASE_URL` uses the `postgresql://` scheme which asyncpg supports natively

### Bot starts but commands don't work
- Send `/start` first to register your user in the database
- For admin commands, confirm your Telegram user ID is in `ADMIN_IDS`
- Check that `ADMIN_CHAT_ID` matches the chat where you expect proof submissions

### Photos not appearing in admin chat
- Ensure the bot is a member of the admin chat/group
- For groups, the bot may need admin rights to send messages

## Monitoring

Railway provides built-in observability in the dashboard:
- **Logs** — Real-time and historical log streaming
- **Metrics** — CPU and memory usage graphs
- **Deployments** — Full deployment history with rollback support

The bot is I/O-bound (async polling), so CPU usage stays minimal. Memory baseline is approximately 120–150 MB.
