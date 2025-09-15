import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    CallbackQueryHandler,
    ConversationHandler,
)

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# In-memory database
user_db = {}
ADMIN_ID = 466496291
BOT_TOKEN = "8466891348:AAF76p1bOtMw30VrDR_7bVP81kPTU9Tf-lg"

# Conversation states for admin
CHOOSING, TYPING_REPLY = range(2)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handles the /start command for regular users."""
    user = update.effective_user

    if user.id in user_db and user_db[user.id].get("agreed"):
        await update.message.reply_text("Вы уже запустили мониторинг.")
        return

    keyboard = [[InlineKeyboardButton("Я согласен", callback_data='agree')]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Чтобы начать мониторинг, пожалуйста, согласитесь на обработку персональных данных.",
        reply_markup=reply_markup,
    )

async def button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Parses the CallbackQuery and updates the message text."""
    query = update.callback_query
    await query.answer()

    if query.data == 'agree':
        user_id = query.from_user.id
        if user_id not in user_db or not user_db[user_id].get("agreed"):
            user_db[user_id] = {"agreed": True, "username": query.from_user.username or "N/A"}
            await query.edit_message_text(text="Мониторинг успешно запущен.")
            logger.info(f"User {user_id} ({user_db[user_id]['username']}) agreed and was added to the database.")
        else:
            await query.edit_message_text(text="Вы уже запустили мониторинг.")

async def admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Starts the admin conversation to send a message to a user."""
    if not user_db:
        await update.message.reply_text("Пока ни один пользователь не запустил бота.")
        return ConversationHandler.END

    user_list = "Пользователи, которые запустили бота:\n\n"
    for uid, udata in user_db.items():
        user_list += f"ID: {uid}\nИмя пользователя: @{udata.get('username', 'N/A')}\n---\n"

    await update.message.reply_text(user_list)
    await update.message.reply_text("Пожалуйста, введите ID пользователя, которому вы хотите отправить сообщение, или /cancel для отмены.")

    return CHOOSING

async def choose_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Asks for the message to send to the chosen user."""
    try:
        user_id_to_message = int(update.message.text)
        if user_id_to_message not in user_db:
            await update.message.reply_text("Этого ID пользователя нет в базе данных. Пожалуйста, попробуйте еще раз или /cancel для отмены.")
            return CHOOSING

        context.user_data["user_id_to_message"] = user_id_to_message
        await update.message.reply_text("Отлично. Теперь введите сообщение, которое вы хотите отправить этому пользователю.")
        return TYPING_REPLY

    except (ValueError, TypeError):
        await update.message.reply_text("Неверный ID. Пожалуйста, введите числовой ID пользователя или /cancel для отмены.")
        return CHOOSING

async def send_message_to_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Sends the message to the chosen user."""
    user_id_to_message = context.user_data.get("user_id_to_message")
    message_text = update.message.text

    if user_id_to_message:
        try:
            await context.bot.send_message(chat_id=user_id_to_message, text=message_text)
            await update.message.reply_text("Сообщение успешно отправлено!")
        except Exception as e:
            await update.message.reply_text(f"Не удалось отправить сообщение: {e}")
            logger.error(f"Failed to send message to {user_id_to_message}: {e}")
    else:
        await update.message.reply_text("Не удалось найти ID пользователя для отправки сообщения. Пожалуйста, начните сначала с /start.")

    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels and ends the conversation."""
    await update.message.reply_text('Операция отменена.')
    context.user_data.clear()
    return ConversationHandler.END

def main() -> None:
    """Start the bot."""
    if BOT_TOKEN == "YOUR_BOT_TOKEN":
        logger.error("Bot token is not configured. Please replace 'YOUR_BOT_TOKEN' in bot.py.")
        return

    application = Application.builder().token(BOT_TOKEN).build()

    # Admin conversation handler
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", admin_start, filters=filters.User(user_id=ADMIN_ID))],
        states={
            CHOOSING: [MessageHandler(filters.TEXT & ~filters.COMMAND, choose_user)],
            TYPING_REPLY: [MessageHandler(filters.TEXT & ~filters.COMMAND, send_message_to_user)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(conv_handler)

    # Regular user handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button))

    # Run the bot until the user presses Ctrl-C
    logger.info("Bot is starting...")
    application.run_polling()

if __name__ == "__main__":
    main()
