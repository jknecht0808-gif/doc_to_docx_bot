
import os
import tempfile
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer("Привіт! Кидай фото документа — перевіряємо роботу.")


@router.message(F.photo)
async def handle_photo(message: Message) -> None:
    photo = message.photo[-1]
    bot = message.bot

    with tempfile.TemporaryDirectory() as tmp_dir:
        file_path = os.path.join(tmp_dir, f"{photo.file_unique_id}.jpg")
        await bot.download(photo, destination=file_path)
        size_kb = os.path.getsize(file_path) / 1024
        await message.answer(f"Отримав фото ({size_kb:.1f} КБ). Крок 1 працює!")


@router.message(F.document)
async def handle_doc(message: Message) -> None:
    doc = message.document
    mime = (doc.mime_type or "").lower()
    if not mime.startswith("image/"):
        await message.answer("Кинь саме картинку (JPG або PNG).")
        return

    bot = message.bot
    ext = os.path.splitext(doc.file_name or "")[1] or ".img"
    with tempfile.TemporaryDirectory() as tmp_dir:
        file_path = os.path.join(tmp_dir, f"{doc.file_unique_id}{ext}")
        await bot.download(doc, destination=file_path)
        size_kb = os.path.getsize(file_path) / 1024
        await message.answer(f"Отримав файл-картинку ({size_kb:.1f} КБ). Крок 1 працює!")