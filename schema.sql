-- Схема базы данных для Vocabulary Bot
-- Количество таблиц: 4

-- Таблица пользователей
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    last_name TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Таблица слов (общий словарь)
CREATE TABLE IF NOT EXISTS words (
    word_id INTEGER PRIMARY KEY AUTOINCREMENT,
    russian_word TEXT NOT NULL,
    english_word TEXT NOT NULL,
    is_common BOOLEAN DEFAULT 1,
    UNIQUE(russian_word, english_word)
);

-- Таблица пользовательских слов (связь многие-ко-многим)
CREATE TABLE IF NOT EXISTS user_words (
    user_word_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    word_id INTEGER NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (user_id),
    FOREIGN KEY (word_id) REFERENCES words (word_id),
    UNIQUE(user_id, word_id)
);

-- Таблица статистики пользователей
CREATE TABLE IF NOT EXISTS user_stats (
    user_id INTEGER PRIMARY KEY,
    total_answers INTEGER DEFAULT 0,
    correct_answers INTEGER DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users (user_id)
);

-- Начальные данные
INSERT OR IGNORE INTO words (russian_word, english_word) VALUES
('красный', 'red'),
('синий', 'blue'),
('зеленый', 'green'),
('желтый', 'yellow'),
('дом', 'house'),
('кот', 'cat'),
('собака', 'dog'),
('машина', 'car'),
('книга', 'book'),
('стол', 'table');