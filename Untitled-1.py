
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = "9251687929:AAFcDftKspKFKExgMSix8MOhtJNyHH8Ecf0"


# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name
    await update.message.reply_text(
        f"Привет, {name}! Добро пожаловать в мой бот!"
    )


# Команда /about
async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Меня зовут Зиму.\n"
        "Я студентка IT-колледжа.\n"
        "Изучаю программирование и Python."
    )


# Команда /help
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Список команд:\n"
        "/start - Начать работу\n"
        "/about - Информация обо мне\n"
        "/help - Список команд"
    )


# Создание бота
app = Application.builder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("about", about))
app.add_handler(CommandHandler("help", help_command))

print("Bot is running...")

app.run_polling()
