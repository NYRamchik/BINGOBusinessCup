# 🚀 Deployment on Railway

This guide walks through deploying the FLOOD-LEADERBOARD-TG-BOT on Railway.

## Prerequisites

- GitHub account with the repository
- Railway account (free tier available at [railway.app](https://railway.app))
- Telegram Bot Token from @BotFather
- Chat ID of the Flood chat to track

## Step 1: Create Railway Project

1. Go to [railway.app](https://railway.app)
2. Click **New Project**
3. Select **Deploy from GitHub repo**
4. Connect your GitHub account and select the `FLOOD-LEADERBOARD-TG-BOT` repository
5. Railway will detect the Python project and prepare a deployment

## Step 2: Create Persistent Volume

The bot uses SQLite which requires persistent storage. Create a volume:

1. In the Railway project dashboard, go to your bot service
2. Click **Data** tab
3. Click **Create Volume**
4. Set mount path to `/app/data`
5. Set size to 1 GB (more than enough for activity tracking)

This volume persists across deployments and restarts, keeping your leaderboard data safe.

## Step 3: Configure Environment Variables

In the Railway dashboard, navigate to your bot service → **Variables** tab and add:

```
BOT_TOKEN=<your_telegram_bot_token>
FLOOD_CHAT_ID=<chat_id_of_flood_chat>
ADMIN_IDS=<comma_separated_user_ids>
```

### Getting Your Values

**BOT_TOKEN**:
- Message [@BotFather](https://t.me/BotFather) on Telegram
- Create a new bot with `/newbot` and follow the prompts
- Copy the token (format: `123456789:ABCdef...`)

**FLOOD_CHAT_ID**:
- Add the bot to the Flood chat
- Forward any message from the Flood chat to [@userinfobot](https://t.me/userinfobot)
- The bot will show you the chat ID
- Group/channel IDs are typically negative (e.g., `-1001234567890`)

**ADMIN_IDS**:
- Message [@userinfobot](https://t.me/userinfobot) on Telegram to get your user ID
- Format: `123456789` for one admin, `123456789,987654321` for multiple

## Step 4: Deploy

Railway deploys automatically when you push to the main branch. For the first deploy:

1. Push your code to the main branch:
   ```bash
   git push origin main
   ```

2. Railway will:
   - Install dependencies from `requirements.txt`
   - Create the persistent volume at `/app/data`
   - Start the bot with `python bot.py`
   - Initialize the SQLite database on first run

3. Check the **Logs** tab in Railway dashboard to confirm the bot started successfully. You should see:
   ```
   ✅ Database initialized
   ✅ Bot instance created
   ✅ Dispatcher created
   ✅ Routers registered
   🚀 Starting polling...
   ```

## Step 5: Verify Deployment

1. Send `/start` to your bot on Telegram — you should see the main menu
2. Send `/leaderboard` to verify the bot is tracking activity
3. Check Railway logs for any errors

## Updating the Bot

Push changes to the main branch and Railway redeploys automatically:

```bash
git add .
git commit -m "your change"
git push origin main
```

Railway performs zero-downtime redeploys — the old instance stays up until the new one is healthy.

## Database Persistence

The SQLite database is stored in the persistent volume at `/app/data/activity.db`. This means:

- ✅ Data survives bot restarts
- ✅ Data survives deployments
- ✅ Data survives Railway service updates
- ✅ You can download backups from Railway dashboard

To backup your data:
1. Go to Railway dashboard → your service → **Data** tab
2. Click the volume → **Download**

## Environment Variable Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `BOT_TOKEN` | ✅ Yes | Telegram bot token from @BotFather |
| `FLOOD_CHAT_ID` | ✅ Yes | Chat ID of the Flood chat to track |
| `ADMIN_IDS` | ✅ Yes | Comma-separated Telegram user IDs for admins |

## Troubleshooting

### Bot not responding after deploy
- Check Railway logs for startup errors
- Verify `BOT_TOKEN` is correct
- Ensure bot is added to the Flood chat

### Leaderboard not updating
- Confirm `FLOOD_CHAT_ID` is correct
- Verify bot has permission to read messages in the Flood chat
- Check that messages are being sent in the Flood chat

### Database errors
- Ensure the persistent volume is mounted at `/app/data`
- Check that the volume has free space
- Review logs for SQLite errors

### Volume not persisting
- Verify the volume is mounted at `/app/data` in Railway dashboard
- Check that the bot is writing to `/app/data/activity.db`
- Restart the service to test persistence

## Monitoring

Railway provides built-in observability in the dashboard:
- **Logs** — Real-time and historical log streaming
- **Metrics** — CPU and memory usage graphs
- **Deployments** — Full deployment history with rollback support
- **Data** — Volume management and backup

The bot is I/O-bound (async polling), so CPU usage stays minimal. Memory baseline is approximately 100–150 MB.

## Scaling

The current Railway plan handles:
- 200+ concurrent users
- Real-time leaderboard updates
- Full activity tracking

To scale further:
- Upgrade Railway plan
- Migrate to PostgreSQL for larger datasets
- Implement caching layer
