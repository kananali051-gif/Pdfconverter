import os
import logging
import threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
import fitz  # PyMuPDF
import google.generativeai as genai

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = "8648957828:AAEN1OP-PwzOzjLn6O9en3RmyrreldNFG04"
GEMINI_API_KEY = "AIzaSyAxxXj3MOchhYI5xKYeWiLysZaWfRXLCjw"
PORT = int(os.environ.get("PORT", 8080))

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# ─── سيرفر Flask لـ UptimeRobot ───────────────────────────────────────────────
flask_app = Flask(__name__)

@flask_app.route("/")
def home():
    return "البوت يعمل ✅", 200

@flask_app.route("/ping")
def ping():
    return "pong", 200

def run_flask():
    flask_app.run(host="0.0.0.0", port=PORT)

# ──────────────────────────────────────────────────────────────────────────────


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()
    return text.strip()


def translate_to_sorani(arabic_text: str) -> str:
    chunk_size = 3000
    chunks = [arabic_text[i:i+chunk_size] for i in range(0, len(arabic_text), chunk_size)]
    translated_chunks = []

    for chunk in chunks:
        prompt = (
            "تۆ وەرگێڕێکی پسپۆڕی کوردی سۆرانییت. "
            "دەقی عەرەبی خوارەوە وەربگێڕە بۆ کوردی سۆرانی بە شێوازی دروست و ڕاستی ڕێنووسی. "
            "تەنها وەرگێڕانەکە بنووسە، هیچ ڕوونکردنەوەیەک مەزیاد مەکە:\n\n"
            + chunk
        )
        response = model.generate_content(prompt)
        translated_chunks.append(response.text)

    return "\n\n".join(translated_chunks)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "سەلام! 👋\n"
        "ملفی PDF بە زمانی عەرەبی بنێرەم،\n"
        "دەیگێڕێمەوە بۆ کوردی سۆرانی و وەکو ملفی .txt دەیگەڵینمەوە."
    )


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    doc = update.message.document

    if not doc.file_name.lower().endswith(".pdf"):
        await update.message.reply_text("تکایە تەنها ملفی PDF بنێرە.")
        return

    await update.message.reply_text("⏳ ملفەکەت وەرگرتم، تکایە چەند خولەکێک چاوەڕوان بە...")

    file = await context.bot.get_file(doc.file_id)
    pdf_bytes = await file.download_as_bytearray()

    arabic_text = extract_text_from_pdf(bytes(pdf_bytes))

    if not arabic_text:
        await update.message.reply_text("ناتوانم دەقی ملفەکە بخوێنمەوە. دڵنیابە کە ملفەکەت دەقی دروستی تێدایە.")
        return

    await update.message.reply_text("🔄 وەرگێڕانەکە دەستپێکرد، تکایە چاوەڕوان بە...")

    translated = translate_to_sorani(arabic_text)

    original_name = os.path.splitext(doc.file_name)[0]
    output_filename = f"{original_name}_sorani.txt"

    with open(output_filename, "w", encoding="utf-8") as f:
        f.write(translated)

    with open(output_filename, "rb") as f:
        await update.message.reply_document(
            document=f,
            filename=output_filename,
            caption="✅ وەرگێڕانەکەت ئامادەیە!"
        )

    os.remove(output_filename)


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("تکایە ملفی PDF بنێرەم تا وەریبگێڕم بۆ کوردی سۆرانی.")


def main():
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    logger.info(f"سيرفر UptimeRobot يعمل على البورت {PORT}")

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("البوت يعمل...")
    app.run_polling()


if __name__ == "__main__":
    main()
