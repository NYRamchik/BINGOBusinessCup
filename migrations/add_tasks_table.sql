CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    task_number INT UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    submission_type VARCHAR(100) NOT NULL, -- 'photo', 'text', 'link', 'photo_text', etc
    reference_photo_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS task_submissions (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    task_id INT NOT NULL REFERENCES tasks(id),
    submission_data JSONB NOT NULL, -- {photo_file_id, text, link}
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_task_submissions_user ON task_submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_task_submissions_task ON task_submissions(task_id);
