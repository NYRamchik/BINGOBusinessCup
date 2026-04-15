# 👨‍💼 Admin Commands Reference

Complete guide to all administrator commands for the FLOOD-LEADERBOARD-TG-BOT.

## User Commands (available to everyone)

### /start
Shows the main menu with available commands.

**Usage**: `/start`

**Output**: Menu with buttons for leaderboard, stats, and other commands.

---

### /leaderboard
Display the top 10 users by message count.

**Usage**: `/leaderboard`

**Output**:
```
🏆 TOP 10 LEADERBOARD

1. 🥇 @username1 — 245 messages
2. 🥈 @username2 — 198 messages
3. 🥉 @username3 — 187 messages
...
10. @username10 — 45 messages
```

---

### /top50
Display the top 50 users by message count.

**Usage**: `/top50`

**Output**: Extended leaderboard with 50 users, formatted in multiple messages if needed.

---

### /mystats
Show your personal activity statistics.

**Usage**: `/mystats`

**Output**:
```
📊 YOUR STATISTICS

👤 Username: @yourname
💬 Messages: 42
👍 Reactions: 18
📅 First seen: 2026-04-10 14:30
⏰ Last activity: 2026-04-15 09:45
🏅 Rank: #7
```

---

### /alltime
Show all-time rankings (all users who have ever participated).

**Usage**: `/alltime`

**Output**: Complete leaderboard with all users, paginated if necessary.

---

## Admin Commands (admin only)

### /reset_leaderboard
⚠️ **IRREVERSIBLE** — Clear all activity data for a fresh start.

**Usage**: `/reset_leaderboard`

**What it clears**:
- All message counts
- All reaction counts
- All activity timestamps
- Complete leaderboard history

**What it preserves**:
- Nothing — complete reset

**Confirmation flow**:
1. Send `/reset_leaderboard`
2. Bot shows a warning
3. Type `ОЧИСТИТЬ` (exactly, in Cyrillic) to confirm
4. Or `/cancel` to abort safely

**Example**:
```
/reset_leaderboard
→ Bot: "⚠️ ВНИМАНИЕ! Это удалит все данные активности..."
→ You: ОЧИСТИТЬ
→ Bot: "✅ Leaderboard reset!"
```

---

### /export
Export the current leaderboard as a CSV file.

**Usage**: `/export`

**Output**: CSV file with columns:
- `rank` — Position in leaderboard
- `user_id` — Telegram user ID
- `username` — Telegram @username
- `full_name` — User's display name
- `message_count` — Total messages
- `reaction_count` — Total reactions
- `first_seen` — First activity timestamp
- `last_activity` — Most recent activity timestamp

**File format**: UTF-8 with BOM (opens correctly in Excel)

---

### /stats
Show overall leaderboard statistics.

**Usage**: `/stats`

**Output**:
```
📊 LEADERBOARD STATISTICS

👥 Total users: 127
💬 Total messages: 12,456
👍 Total reactions: 3,421
📅 Tracking since: 2026-04-01
⏰ Last update: 2026-04-15 10:30
🏆 Top user: @username1 (245 messages)
```

---

## Admin Permissions

Only users with IDs listed in the `ADMIN_IDS` environment variable can use admin commands.

**To add a new admin**:
1. Get their Telegram user ID (they can message [@userinfobot](https://t.me/userinfobot))
2. Add their ID to `ADMIN_IDS` in Railway environment variables (comma-separated)
3. Redeploy the bot (or Railway will pick it up on next restart)

---

## Common Workflows

### Before an Event

```
/stats                    → Check current leaderboard status
/reset_leaderboard        → Clear old data if starting fresh
→ Confirm with: ОЧИСТИТЬ
```

### During an Event

```
# Users naturally send /leaderboard and /mystats to check rankings
# Bot automatically tracks all messages and reactions
# No admin action needed — just monitor
```

### After an Event

```
/export                   → Download final leaderboard as CSV
/stats                    → Get final statistics
/reset_leaderboard        → Clear data for next event (optional)
→ Confirm with: ОЧИСТИТЬ
```

---

## Tips for Admins

1. **Before Event**: Run `/stats` to verify bot is tracking correctly
2. **During Event**: Let users check `/leaderboard` and `/mystats` naturally
3. **After Event**: Export results with `/export` before resetting
4. **Troubleshooting**: Check logs if leaderboard isn't updating

---

## Troubleshooting

### Leaderboard not updating
- Verify bot is in the Flood chat
- Check that messages are being sent in the Flood chat
- Review logs for any errors

### Admin commands not working
- Confirm your Telegram user ID is in `ADMIN_IDS`
- Ensure you're sending commands in a private chat with the bot

### Data loss
- Ensure the persistent volume is mounted at `/app/data`
- Check Railway dashboard for volume status
- Download backups regularly from the Data tab
