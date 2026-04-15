# 👨‍💼 Admin Commands Reference

Complete guide to all administrator commands for the BINGOBusinessCup bot. Admin access is controlled by the `ADMIN_IDS` environment variable — only users whose Telegram ID is listed there can use these commands.

---

## User Commands (available to everyone)

### /start
Registers the user and shows the main BINGO grid menu.

**Usage**: `/start`

**Output**: 4×4 inline keyboard with all 16 tasks. Completed tasks are visually marked. Shows current progress (e.g., `Выполнено: 3/16`).

---

### /tasks
Lists all 16 challenges with their full descriptions and submission format.

**Usage**: `/tasks`

**Output**: Numbered list of all tasks pulled from the database, including the submission type (📸 photo, ✏️ text, 🔗 link).

---

### /cancel
Cancels the current proof submission flow and returns to the main menu.

**Usage**: `/cancel`

Works at any point during proof submission (waiting for photo, text, or link).

---

## Task Management (admin only)

### /upload_task
Upload or update a task's reference photo and description. The reference photo is shown to users when they tap the task button.

**Usage**: `/upload_task`

**Steps**:
1. Send `/upload_task`
2. Enter the task number (1–16)
3. Send a photo — this becomes the reference/example photo shown to users
4. Send the task description text

**Example**:
```
/upload_task
→ Bot: "Введи номер задания (1–16)"
→ You: 1
→ Bot: "Отправь фото-образец для задания #1 «Лицо ивента»"
→ You: [send photo]
→ Bot: "Теперь отправь описание для задания #1"
→ You: Сделать селфи на фоне главного баннера Business Cup 2026.
→ Bot: "✅ Задание #1 обновлено!"
```

Send `/cancel` at any step to abort.

---

### /edit_desc
Edit only the description of a task without changing its reference photo.

**Usage**: `/edit_desc`

**Steps**:
1. Send `/edit_desc`
2. Enter the task number (1–16)
3. The bot shows the current description
4. Send the new description text

**Example**:
```
/edit_desc
→ Bot: "Введи номер задания"
→ You: 5
→ Bot: shows current description
→ You: Updated description for task 5
→ Bot: "✅ Описание задания #5 обновлено!"
```

---

### /list_tasks
Show all 16 tasks with their current status — useful for verifying setup before an event.

**Usage**: `/list_tasks`

**Output**:
```
📋 Все задания Business Cup:

#1 Лицо ивента
  Тип: photo | Фото: ✅

#2 Zimran Corner
  Тип: photo | Фото: ❌

#3 Команда в сборе
  Тип: photo | Фото: ✅
...
```

`Фото: ✅` means a reference photo has been uploaded. `Фото: ❌` means no reference photo yet (task still works, just without an example image).

---

## Results & Export (admin only)

### /export
Export all user submissions as a formatted Excel (XLSX) file.

**Usage**: `/export`

**Output**: `bingo_results.xlsx` with:
- One row per user
- Columns: `user_id`, `username`, task completion columns (✓/✗ with colour coding), timestamps, total completed, win timestamp
- Green cells = completed, red cells = not completed
- Bold red highlighting for winners (ts_win column)
- Frozen header row and first two columns for easy scrolling

---

### /exportcsv
Export all user submissions as a CSV file.

**Usage**: `/exportcsv`

**Output**: `bingo_results.csv` with UTF-8 BOM encoding (opens correctly in Excel) containing:
- `user_id`, `username`
- `task_N | <task name>` columns (1 = completed, 0 = not)
- `ts_N (время выполнения)` timestamp columns
- `всего выполнено` (total completed count)
- `ts_win (время победы)` (win timestamp)

---

## Game Management (admin only)

### /clear_game
⚠️ **IRREVERSIBLE** — Clears all game data to prepare for a new event.

**Usage**: `/clear_game`

**What it clears**:
- All entries in `task_submissions` table
- All user progress: `task_1`–`task_16` reset to 0, all `ts_N` set to NULL
- `notified_win` and `ts_win` reset for all users

**What it preserves**:
- Task definitions (names, descriptions, reference photos in `tasks` table)
- User profiles (`users` table rows remain, just progress is zeroed)

**Confirmation flow**:
1. Send `/clear_game`
2. Bot shows a warning listing exactly what will be deleted
3. Type `ОЧИСТИТЬ` (exactly, in Cyrillic) to confirm
4. Or send `/cancel` to abort safely

**Example**:
```
/clear_game
→ Bot: "⚠️ ВНИМАНИЕ! Это действие удалит..."
→ You: ОЧИСТИТЬ
→ Bot: "✅ Данные игры очищены!"
```

---

## Submission Review

When a user submits proof for a task, it appears in the admin chat automatically. No command needed — just monitor the chat.

**Submission format in admin chat**:
```
📬 Новый пруф (1 фото)
👤 Пользователь: @username (ID: 123456789)
📋 Задание #1: 📸 Лицо ивента

[Approve ✅]  [Reject ❌]
```

**Approve** (`approve:` callback): Marks the task as complete for the user, sends them a congratulation with updated progress, and edits the admin message to show who approved it.

**Reject** (`reject:` callback): Notifies the user their proof was rejected and they can try again. Edits the admin message to show who rejected it.

**Winner detection**: After each approval, the bot checks if the user has now completed all 16 tasks. If so, it automatically sends a winner congratulation to the user and a winner notification to the admin chat. This fires only once per user (guarded by the `notified_win` flag).

---

## Admin Permissions

Only users with IDs listed in the `ADMIN_IDS` environment variable can use admin commands. The `IsAdmin` filter is applied at the router level.

**To add a new admin**:
1. Get their Telegram user ID (they can message [@userinfobot](https://t.me/userinfobot))
2. Add their ID to `ADMIN_IDS` in Railway environment variables (comma-separated)
3. Redeploy the bot (or Railway will pick it up on next restart)

---

## Common Workflows

### Before the Event

```
/list_tasks              → Check all 16 tasks exist in the database
/upload_task             → Upload reference photo + description for task 1
/upload_task             → Upload reference photo + description for task 2
... (repeat for all 16)
/list_tasks              → Verify all tasks show Фото: ✅
```

### During the Event

```
# Monitor the admin chat for incoming proof submissions
# Click ✅ Approve or ❌ Reject on each submission
# Use /export periodically to check overall progress
```

### After the Event

```
/export                  → Download final XLSX results
/exportcsv               → Download CSV results (optional)
/clear_game              → Reset all data
→ Confirm with: ОЧИСТИТЬ
```
