import asyncio
import json
import logging
import os
import tempfile
from typing import Any
from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import FSInputFile, Message
from google import genai
from google.genai import types
from PIL import Image
from config import settings
from doc_builder import build_docx_from_structure

router = Router()
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
Ти точний асистент для розпізнавання документів із фото та збереження їхньої структури й оформлення.
Проаналізуй зображення документа та поверни виключно валідний JSON без markdown-обгорток ```json і без зайвих пояснень.

Правила точності:
1. Не вигадуй текст або заголовки, яких немає на аркуші. Якщо окремої назви-заголовка немає, постав "title": "".
2. Зберігай мову оригіналу, орфографію, цифри, дати, номери справ і рукописні слова/підписи. Якщо слово нерозбірливе, напиши [нерозбірливо].
3. Якщо верхня або нижня частина документа поділена на дві колонки (наприклад, зліва вхідний номер і дата, праворуч адресат/заявник або підпис і відмітка нотаріуса), використовуй блок "two_column".

Формат JSON:
{
  "title": "",
  "blocks": [
    {"type": "two_column", "left": ["рядок 1", "рядок 2"], "right": ["рядок 1", "рядок 2"]},
    {"type": "heading", "align": "center", "text": "ЗАЯВА"},
    {"type": "paragraph", "align": "left", "text": "Текст абзацу..."},
    {"type": "bullet_list", "items": ["пункт 1", "пункт 2"]},
    {"type": "numbered_list", "items": ["перший", "другий"]},
    {"type": "table", "rows": [["Колонка 1", "Колонка 2"], ["Дані 1", "Дані 2"]]}
  ]
}
"""


def _prepare_image(raw_path: str, prepared_path: str) -> str:
    with Image.open(raw_path) as img:
        img = img.convert("RGB")
        max_side = 2048
        w, h = img.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
        img.save(prepared_path, format="JPEG", quality=92)
    return prepared_path


def _extract_json(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


async def _process_image_to_docx(message: Message, local_img_path: str) -> None:
    status_msg = await message.answer("Розпізнаю текст і структуру документа, зачекай...")

    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            prepared_img = os.path.join(tmp_dir, "prepared.jpg")
            _prepare_image(local_img_path, prepared_img)

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            with open(prepared_img, "rb") as f:
                img_bytes = f.read()

            response = None
            max_attempts = 7
            for attempt in range(1, max_attempts + 1):
                try:
                    response = await client.aio.models.generate_content(
                        model=settings.GEMINI_MODEL,
                        contents=[
                            types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                            SYSTEM_PROMPT,
                        ],
                        config=types.GenerateContentConfig(
                            temperature=0.1,
                            response_mime_type="application/json",
                        ),
                    )
                    break
                except Exception as api_err:
                    err_str = str(api_err)
                    is_temp = (
                        "503" in err_str
                        or "UNAVAILABLE" in err_str
                        or "429" in err_str
                        or "500" in err_str
                    )
                    if not is_temp or attempt == max_attempts:
                        raise
                    wait_sec = min(attempt * 3, 15)
                    try:
                        await status_msg.edit_text(
                            f"Сервер перевантажений, пробую ще раз (спроба {attempt}/{max_attempts})..."
                        )
                    except Exception:
                        pass
                    await asyncio.sleep(wait_sec)

            raw_response = response.text if response and response.text else "{}"
            parsed = _extract_json(raw_response)

            docx_path = os.path.join(tmp_dir, "document.docx")
            build_docx_from_structure(parsed, docx_path)

            await status_msg.delete()
            await message.answer_document(
                document=FSInputFile(docx_path, filename="document.docx"),
                caption="Готово! Документ розпізнано та збережено у .docx.",
            )
    except Exception as e:
        logger.exception("Помилка під час розпізнавання документа: %s", e)
        try:
            await status_msg.delete()
        except Exception:
            pass
        await message.answer(f"Не вдалося обробити фото: {e}")


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Привіт! Надішли фото документа (як звичайне фото або файл JPG/PNG), "
        "і я переведу текст та структуру у редагований файл .docx."
    )


@router.message(F.photo)
async def handle_photo(message: Message) -> None:
    photo = message.photo[-1]
    bot = message.bot

    with tempfile.TemporaryDirectory() as tmp_dir:
        file_path = os.path.join(tmp_dir, f"{photo.file_unique_id}.jpg")
        await bot.download(photo, destination=file_path)
        await _process_image_to_docx(message, file_path)


@router.message(F.document)
async def handle_doc(message: Message) -> None:
    doc = message.document
    mime = (doc.mime_type or "").lower()
    if not mime.startswith("image/"):
        await message.answer("Будь ласка, надішли саме фото або зображення документа (JPG чи PNG).")
        return

    bot = message.bot
    ext = ".png" if "png" in mime else ".jpg"

    with tempfile.TemporaryDirectory() as tmp_dir:
        file_path = os.path.join(tmp_dir, f"{doc.file_unique_id}{ext}")
        await bot.download(doc, destination=file_path)
        await _process_image_to_docx(message, file_path)