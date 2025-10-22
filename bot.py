"""
Vocabulary Bot - Бот для изучения английских слов
Разработан для курсового проекта
"""

import sqlite3
import random
import os
import asyncio
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.error import BadRequest

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)


class VocabularyBot:
    """Класс для управления базой данных и логикой бота"""

    def __init__(self, db_path: str = "vocabulary.db"):
        self.db_path = db_path
        self.init_database()

    def get_connection(self):
        """Создание соединения с базой данных"""
        return sqlite3.connect(self.db_path)

    def init_database(self):
        """Инициализация структуры базы данных"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Таблица пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            # Таблица слов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS words (
                    word_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    russian_word TEXT NOT NULL,
                    english_word TEXT NOT NULL,
                    is_common BOOLEAN DEFAULT 1,
                    UNIQUE(russian_word, english_word)
                )
            ''')

            # Таблица пользовательских слов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_words (
                    user_word_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    word_id INTEGER NOT NULL,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (user_id),
                    FOREIGN KEY (word_id) REFERENCES words (word_id),
                    UNIQUE(user_id, word_id)
                )
            ''')

            # Таблица статистики
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_stats (
                    user_id INTEGER PRIMARY KEY,
                    total_answers INTEGER DEFAULT 0,
                    correct_answers INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (user_id)
                )
            ''')

            # Заполняем базовыми словами
            common_words = [
                ('красный', 'red'),
                ('синий', 'blue'),
                ('зеленый', 'green'),
                ('желтый', 'yellow'),
                ('дом', 'house'),
                ('кот', 'cat'),
                ('собака', 'dog'),
                ('машина', 'car'),
                ('книга', 'book'),
                ('стол', 'table')
            ]

            for russian, english in common_words:
                cursor.execute(
                    "INSERT OR IGNORE INTO words (russian_word, english_word) VALUES (?, ?)",
                    (russian, english)
                )

            conn.commit()

    def add_user(self, user_id: int, username: str, first_name: str, last_name: str):
        """Добавление нового пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR IGNORE INTO users (user_id, username, first_name, last_name) VALUES (?, ?, ?, ?)",
                (user_id, username, first_name, last_name)
            )
            cursor.execute(
                "INSERT OR IGNORE INTO user_stats (user_id) VALUES (?)",
                (user_id,)
            )

            # Добавляем общие слова для пользователя
            cursor.execute('''
                INSERT OR IGNORE INTO user_words (user_id, word_id)
                SELECT ?, word_id FROM words WHERE is_common = 1
            ''', (user_id,))

            conn.commit()

    def add_user_word(self, user_id: int, russian_word: str, english_word: str):
        """Добавление пользовательского слова"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            try:
                # Добавляем слово в общий словарь
                cursor.execute(
                    "INSERT OR IGNORE INTO words (russian_word, english_word, is_common) VALUES (?, ?, 0)",
                    (russian_word, english_word)
                )

                # Получаем ID добавленного слова
                cursor.execute(
                    "SELECT word_id FROM words WHERE russian_word = ? AND english_word = ?",
                    (russian_word, english_word)
                )
                result = cursor.fetchone()
                if not result:
                    return False

                word_id = result[0]

                # Связываем слово с пользователем
                cursor.execute(
                    "INSERT OR IGNORE INTO user_words (user_id, word_id) VALUES (?, ?)",
                    (user_id, word_id)
                )

                conn.commit()
                return True

            except sqlite3.IntegrityError:
                return False

    def get_random_word(self, user_id: int):
        """Получение случайного слова для пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT w.word_id, w.russian_word, w.english_word 
                FROM words w
                JOIN user_words uw ON w.word_id = uw.word_id
                WHERE uw.user_id = ?
                ORDER BY RANDOM()
                LIMIT 1
            ''', (user_id,))
            return cursor.fetchone()

    def get_wrong_answers(self, correct_word: str, count: int = 3):
        """Получение неправильных вариантов ответов"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT english_word FROM words 
                WHERE english_word != ? 
                ORDER BY RANDOM() 
                LIMIT ?
            ''', (correct_word, count))
            results = [row[0] for row in cursor.fetchall()]

            # Дополняем стандартными словами если нужно
            standard_words = ['apple', 'book', 'car', 'dog', 'eye', 'fish', 'game', 'home']
            while len(results) < count:
                word = random.choice(standard_words)
                if word != correct_word and word not in results:
                    results.append(word)

            return results[:count]

    def delete_user_word(self, user_id: int, word_id: int):
        """Удаление слова пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM user_words WHERE user_id = ? AND word_id = ?",
                (user_id, word_id)
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_user_words(self, user_id: int):
        """Получение всех слов пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT w.word_id, w.russian_word, w.english_word 
                FROM words w
                JOIN user_words uw ON w.word_id = uw.word_id
                WHERE uw.user_id = ?
                ORDER BY w.russian_word
            ''', (user_id,))
            return cursor.fetchall()

    def get_user_words_count(self, user_id: int):
        """Получение количества слов пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COUNT(*) FROM user_words WHERE user_id = ?",
                (user_id,)
            )
            return cursor.fetchone()[0]

    def update_stats(self, user_id: int, is_correct: bool):
        """Обновление статистики пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE user_stats SET total_answers = total_answers + 1 WHERE user_id = ?",
                (user_id,)
            )
            if is_correct:
                cursor.execute(
                    "UPDATE user_stats SET correct_answers = correct_answers + 1 WHERE user_id = ?",
                    (user_id,)
                )
            conn.commit()

    def get_user_stats(self, user_id: int):
        """Получение статистики пользователя"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT total_answers, correct_answers FROM user_stats WHERE user_id = ?",
                (user_id,)
            )
            result = cursor.fetchone()
            return result if result else (0, 0)


# Создаем экземпляр бота
bot = VocabularyBot()


async def send_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Приветственное сообщение"""
    welcome_text = (
        "🎓 Добро пожаловать в бот для изучения английских слов!\n\n"
        "📚 Основные команды:\n"
        "/start - Начать работу\n"
        "/learn - Учить слова (4 варианта ответа)\n"
        "/add - Добавить новое слово\n"
        "/my_words - Мои слова\n"
        "/delete - Удалить слово\n"
        "/stats - Статистика\n"
        "/help - Помощь\n\n"
        "📝 Добавление слов:\n"
        "Отправьте: русское - английское\n"
        "Пример: дом - house\n\n"
        "🌟 Приятного обучения!"
    )
    await update.message.reply_text(welcome_text)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    bot.add_user(user.id, user.username, user.first_name, user.last_name)
    await send_welcome(update, context)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = (
        "📖 Справка по командам:\n\n"
        "/learn - Начать изучение слов\n"
        "/add - Добавить слово в формате: русское - английское\n"
        "/my_words - Показать все слова\n"
        "/delete [ID] - Удалить слово по ID\n"
        "/stats - Показать статистику\n\n"
        "💡 Пример добавления:\n"
        "машина - car\n"
        "солнце - sun"
    )
    await update.message.reply_text(help_text)


async def learn_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /learn"""
    user_id = update.effective_user.id

    if bot.get_user_words_count(user_id) == 0:
        await update.message.reply_text(
            "❌ Нет слов для изучения. Добавьте слова через /add"
        )
        return

    await ask_question(update, context, user_id)


async def ask_question(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int):
    """Задать вопрос с вариантами ответов"""
    try:
        word_data = bot.get_random_word(user_id)
        if not word_data:
            await update.message.reply_text("❌ Ошибка загрузки слов")
            return

        word_id, russian, correct = word_data
        wrong_answers = bot.get_wrong_answers(correct, 3)

        # Смешиваем варианты
        all_answers = wrong_answers + [correct]
        random.shuffle(all_answers)

        # Сохраняем данные
        context.user_data['correct'] = correct
        context.user_data['russian'] = russian

        # Создаем кнопки
        keyboard = []
        for answer in all_answers:
            keyboard.append([InlineKeyboardButton(answer, callback_data=answer)])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await update.message.reply_text(
            f"🔍 Переведите слово:\n{russian}",
            reply_markup=reply_markup
        )

    except Exception as e:
        logger.error(f"Error in ask_question: {e}")
        await update.message.reply_text("❌ Произошла ошибка")


async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ответа пользователя"""
    query = update.callback_query

    try:
        await query.answer()
    except BadRequest as e:
        if "query is too old" in str(e).lower():
            return
        raise

    user_id = query.from_user.id
    user_answer = query.data
    correct = context.user_data.get('correct')
    russian = context.user_data.get('russian')

    if not correct or not russian:
        await query.message.reply_text("❌ Сессия устарела. Начните с /learn")
        return

    if user_answer == correct:
        bot.update_stats(user_id, True)
        await query.edit_message_text(
            f"✅ Правильно!\n{russian} - {correct}"
        )
        await asyncio.sleep(2)
        await ask_next_question(context, user_id, query.message)
    else:
        bot.update_stats(user_id, False)
        await query.edit_message_text(
            f"❌ Неверно!\nПопробуйте еще раз:\n{russian}",
            reply_markup=query.message.reply_markup
        )


async def ask_next_question(context: ContextTypes.DEFAULT_TYPE, user_id: int, message):
    """Задать следующий вопрос"""
    try:
        word_data = bot.get_random_word(user_id)
        if not word_data:
            await message.reply_text("🎉 Вы изучили все слова!")
            return

        word_id, russian, correct = word_data
        wrong_answers = bot.get_wrong_answers(correct, 3)

        all_answers = wrong_answers + [correct]
        random.shuffle(all_answers)

        context.user_data['correct'] = correct
        context.user_data['russian'] = russian

        keyboard = []
        for answer in all_answers:
            keyboard.append([InlineKeyboardButton(answer, callback_data=answer)])

        reply_markup = InlineKeyboardMarkup(keyboard)

        await message.reply_text(
            f"🔍 Переведите слово:\n{russian}",
            reply_markup=reply_markup
        )

    except Exception as e:
        logger.error(f"Error in ask_next_question: {e}")


async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /add"""
    await update.message.reply_text(
        "📝 Добавьте слово:\nрусское - английское\n\nПример:\nдом - house"
    )


async def handle_add_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка добавления слова"""
    user_id = update.effective_user.id
    text = update.message.text.strip()

    if ' - ' not in text:
        await update.message.reply_text("❌ Формат: русское - английское")
        return

    parts = text.split(' - ', 1)
    if len(parts) != 2:
        await update.message.reply_text("❌ Неверный формат")
        return

    russian, english = [part.strip() for part in parts]

    if not russian or not english:
        await update.message.reply_text("❌ Заполните оба слова")
        return

    if bot.add_user_word(user_id, russian, english):
        count = bot.get_user_words_count(user_id)
        await update.message.reply_text(
            f"✅ Добавлено!\n{russian} - {english}\n\n📊 Слов: {count}"
        )
    else:
        await update.message.reply_text("❌ Слово уже существует")


async def my_words_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /my_words"""
    user_id = update.effective_user.id
    words = bot.get_user_words(user_id)

    if not words:
        await update.message.reply_text("📝 Нет слов для изучения")
        return

    text = "📚 Ваши слова:\n\n"
    for word_id, russian, english in words:
        text += f"• {russian} - {english} (ID: {word_id})\n"

    text += "\n❌ Удалить: /delete ID"

    # Разбиваем длинные сообщения
    if len(text) > 4000:
        parts = [text[i:i+4000] for i in range(0, len(text), 4000)]
        for part in parts:
            await update.message.reply_text(part)
    else:
        await update.message.reply_text(text)


async def delete_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /delete"""
    if not context.args:
        await update.message.reply_text("❌ Укажите ID: /delete ID")
        return

    try:
        word_id = int(context.args[0])
        user_id = update.effective_user.id

        if bot.delete_user_word(user_id, word_id):
            count = bot.get_user_words_count(user_id)
            await update.message.reply_text(f"✅ Удалено! Слов: {count}")
        else:
            await update.message.reply_text("❌ Слово не найдено")
    except ValueError:
        await update.message.reply_text("❌ ID должен быть числом")


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /stats"""
    user_id = update.effective_user.id
    total, correct = bot.get_user_stats(user_id)
    count = bot.get_user_words_count(user_id)

    accuracy = (correct / total * 100) if total > 0 else 0

    text = (
        f"📊 Статистика:\n\n"
        f"• Ответов: {total}\n"
        f"• Верных: {correct}\n"
        f"• Точность: {accuracy:.1f}%\n"
        f"• Слов: {count}"
    )
    await update.message.reply_text(text)


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Exception: {context.error}")

    try:
        if update and update.effective_message:
            await update.effective_message.reply_text("❌ Произошла ошибка")
    except Exception:
        pass


def get_bot_token():
    """Получение токена бота"""
    token_file = "bot_token.txt"

    if os.path.exists(token_file):
        with open(token_file, 'r') as f:
            token = f.read().strip()
            if token and token != "YOUR_BOT_TOKEN_HERE":
                return token

    print("\n" + "="*50)
    print("НАСТРОЙКА БОТА")
    print("="*50)
    token = input("Введите токен бота: ").strip()

    with open(token_file, 'w') as f:
        f.write(token)

    return token


def main():
    """Основная функция"""
    TOKEN = get_bot_token()

    if not TOKEN:
        print("❌ Токен не указан")
        return

    try:
        application = Application.builder().token(TOKEN).build()

        # Обработчики команд
        application.add_handler(CommandHandler("start", start_command))
        application.add_handler(CommandHandler("help", help_command))
        application.add_handler(CommandHandler("learn", learn_command))
        application.add_handler(CommandHandler("add", add_command))
        application.add_handler(CommandHandler("my_words", my_words_command))
        application.add_handler(CommandHandler("delete", delete_command))
        application.add_handler(CommandHandler("stats", stats_command))

        # Обработчики сообщений
        application.add_handler(CallbackQueryHandler(handle_answer))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_add_word))

        # Обработчик ошибок
        application.add_error_handler(error_handler)

        print("✅ Бот запущен")
        print("📱 Найдите бота в Telegram и отправьте /start")
        application.run_polling()

    except Exception as e:
        print(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    main()