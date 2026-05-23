import asyncio
import logging
import os
from PIL import Image, ImageFilter, ImageEnhance
import io
from datetime import datetime
from config.database import save_user, save_photo, save_effect, get_stats, images_collection
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, BufferedInputFile
from dotenv import load_dotenv
load_dotenv()

TOKEN = os.getenv("TOKEN")

logging.basicConfig(level=logging.INFO)

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

if not os.path.exists("original_photos"):
    os.makedirs("original_photos")
if not os.path.exists("processed_photos"):
    os.makedirs("processed_photos")

user_last_photo = {}


def get_photo_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📷 Rasm haqida"),        KeyboardButton(text="📉 Rasmni kichraytirish")],
            [KeyboardButton(text="⬛ Qora-oq"),             KeyboardButton(text="🟤 Sepiya")],
            [KeyboardButton(text="🔄 Negativ"),             KeyboardButton(text="🌫 Xiralash")],
            [KeyboardButton(text="☀️ Yorqinlik"),           KeyboardButton(text="🎨 Kontrast")],
            [KeyboardButton(text="🔃 90° Burish"),          KeyboardButton(text="🗜 Siqish")],
            [KeyboardButton(text="🔍 Aniqlash"),            KeyboardButton(text="🟦 Piksellashtirish")],
            [KeyboardButton(text="💧 Watermark"),           KeyboardButton(text="📐 Format o'zgartirish")],
            [KeyboardButton(text="🎨 Rang kuchaytirish"),   KeyboardButton(text="🖼 Oq ramka")],
            [KeyboardButton(text="✨ HDR effekti"),         KeyboardButton(text="📊 Statistika")],
            [KeyboardButton(text="❓ Yordam")]
        ],
        resize_keyboard=True
    )


@router.message(Command("start"))
async def cmd_start(message: Message):
    await save_user(
        message.from_user.id,
        message.from_user.username or "",
        message.from_user.full_name or ""
    )
    await message.answer(
        f"👋 Salom, *{message.from_user.full_name}*!\n\n"
        "📷 *Rasm-Bot*\n\n"
        "Rasm yuboring va effekt tanlang!\n\n"
        "/stats — statistika\n"
        "/help — yordam",
        reply_markup=get_photo_keyboard(),
        parse_mode="Markdown"
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📷 *Yordam*\n\n"
        "1. Rasm yuboring\n"
        "2. Menyudan effekt tanlang\n\n"
        "Mavjud effektlar:\n"
        "📷 Rasm haqida\n"
        "📉 Rasmni kichraytirish\n"
        "⬛ Qora-oq\n"
        "🟤 Sepiya\n"
        "🔄 Negativ\n"
        "🌫 Xiralash\n"
        "☀️ Yorqinlikni oshirish\n"
        "🎨 Kontrastni oshirish\n"
        "🔃 90° ga burish\n"
        "🗜 Siqish\n"
        "🔍 Aniqlashni oshirish\n"
        "🟦 Piksellashtirish\n"
        "💧 Watermark\n"
        "📐 Format o'zgartirish\n"
        "🎨 Rang kuchaytirish\n"
        "🖼 Oq ramka\n"
        "✨ HDR effekti",
        parse_mode="Markdown"
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    user, stats, total_users = await get_stats(message.from_user.id)

    total_photos = user.get("total_photos", 0) if user else 0
    total_effects = stats.get("total_effects", 0) if stats else 0
    last_effect = stats.get("last_effect", "Yo'q") if stats else "Yo'q"
    joined = user.get("joined_at", datetime.now()).strftime("%d.%m.%Y") if user else "—"

    await message.answer(
        f"📊 *Sizning statistikangiz*\n\n"
        f"👤 Ism: {message.from_user.full_name}\n"
        f"📅 Qo'shilgan: {joined}\n"
        f"🖼 Yuklangan rasmlar: {total_photos}\n"
        f"✨ Ishlatilgan effektlar: {total_effects}\n"
        f"🔄 Oxirgi effekt: {last_effect}\n\n"
        f"👥 Jami foydalanuvchilar: {total_users}",
        parse_mode="Markdown"
    )


async def apply_effect(message: Message, effect_name: str, effect_func):
    user_id = message.from_user.id
    photo = user_last_photo.get(user_id)

    if not photo:
        await message.answer("❗ Avval rasm yuboring!")
        return

    status_msg = await message.answer(f"⏳ Effekt qo'llanmoqda: {effect_name}...")
    try:
        file = await bot.get_file(photo.file_id)
        downloaded = await bot.download_file(file.file_path)
        image = Image.open(io.BytesIO(downloaded.getvalue()))

        processed_image = effect_func(image)

        output_buffer = io.BytesIO()
        processed_image.save(output_buffer, format="JPEG", quality=95)
        output_buffer.seek(0)

        await message.answer_photo(
            BufferedInputFile(output_buffer.getvalue(), filename="processed.jpg"),
            caption=f"✅ '{effect_name}' effekti qo'llandi!"
        )
        await save_effect(user_id, effect_name)
        await status_msg.delete()
    except Exception as e:
        await status_msg.delete()
        await message.answer(f"❌ Xatolik: {str(e)}")


@router.message(F.photo)
async def handle_photo(message: Message):
    user_id = message.from_user.id
    photo = message.photo[-1]
    user_last_photo[user_id] = photo

    file = await bot.get_file(photo.file_id)
    downloaded = await bot.download_file(file.file_path)
    image = Image.open(io.BytesIO(downloaded.getvalue()))
    size_kb = len(downloaded.getvalue()) // 1024

    # config.database orqali saqlash
    await save_photo(user_id, photo.file_id, image.width, image.height, size_kb)

    filename = f"original_photos/{user_id}_{photo.file_id}.jpg"
    with open(filename, "wb") as f:
        f.write(downloaded.getvalue())

    await message.answer(
        f"✅ Rasm qabul qilindi!\n"
        f"📐 O'lcham: {image.width}x{image.height} px\n"
        f"📦 Hajm: {size_kb} KB\n\n"
        "Effekt tanlang 👇",
        reply_markup=get_photo_keyboard()
    )


@router.message(F.text == "📷 Rasm haqida")
async def photo_info(message: Message):
    user_id = message.from_user.id
    photo = user_last_photo.get(user_id)

    if not photo:
        await message.answer("❗ Avval rasm yuboring!")
        return

    try:
        file = await bot.get_file(photo.file_id)
        downloaded = await bot.download_file(file.file_path)
        image = Image.open(io.BytesIO(downloaded.getvalue()))
        size_kb = len(downloaded.getvalue()) // 1024

        photo_data = await images_collection.find_one(
            {"user_id": user_id},
            sort=[("uploaded_at", -1)]
        )
        uploaded_at = photo_data["uploaded_at"].strftime("%d.%m.%Y %H:%M") if photo_data else "—"

        await message.answer(
            f"🖼 *Rasm haqida ma'lumot*\n\n"
            f"📐 O'lcham: {image.width} x {image.height} px\n"
            f"🎨 Rejim: {image.mode}\n"
            f"📦 Hajm: {size_kb} KB\n"
            f"📋 Format: {image.format or 'JPEG'}\n"
            f"📅 Yuklangan: {uploaded_at}",
            parse_mode="Markdown"
        )
    except Exception as e:
        await message.answer(f"❌ Xatolik: {str(e)}")


@router.message(F.text == "📉 Rasmni kichraytirish")
async def resize_photo(message: Message):
    def effect(img):
        return img.resize((img.width // 2, img.height // 2), Image.LANCZOS)
    await apply_effect(message, "Rasmni kichraytirish", effect)


@router.message(F.text == "⬛ Qora-oq")
async def bw_photo(message: Message):
    await apply_effect(message, "Qora-oq", lambda img: img.convert("L").convert("RGB"))


@router.message(F.text == "🟤 Sepiya")
async def sepia_photo(message: Message):
    def effect(img):
        img = img.convert("RGB")
        pixels = img.load()
        for i in range(img.width):
            for j in range(img.height):
                r, g, b = pixels[i, j]
                pixels[i, j] = (
                    min(255, int(r * 0.393 + g * 0.769 + b * 0.189)),
                    min(255, int(r * 0.349 + g * 0.686 + b * 0.168)),
                    min(255, int(r * 0.272 + g * 0.534 + b * 0.131))
                )
        return img
    await apply_effect(message, "Sepiya", effect)


@router.message(F.text == "🔄 Negativ")
async def negative_photo(message: Message):
    def effect(img):
        img = img.convert("RGB")
        pixels = img.load()
        for i in range(img.width):
            for j in range(img.height):
                r, g, b = pixels[i, j]
                pixels[i, j] = (255 - r, 255 - g, 255 - b)
        return img
    await apply_effect(message, "Negativ", effect)


@router.message(F.text == "🌫 Xiralash")
async def blur_photo(message: Message):
    await apply_effect(message, "Xiralash", lambda img: img.filter(ImageFilter.GaussianBlur(radius=5)))


@router.message(F.text == "☀️ Yorqinlik")
async def brightness_photo(message: Message):
    await apply_effect(message, "Yorqinlikni oshirish", lambda img: ImageEnhance.Brightness(img).enhance(1.8))


@router.message(F.text == "🎨 Kontrast")
async def contrast_photo(message: Message):
    await apply_effect(message, "Kontrastni oshirish", lambda img: ImageEnhance.Contrast(img).enhance(2.0))


@router.message(F.text == "🔃 90° Burish")
async def rotate_photo(message: Message):
    await apply_effect(message, "90° ga burish", lambda img: img.rotate(-90, expand=True))


@router.message(F.text == "🗜 Siqish")
async def compress_photo(message: Message):
    user_id = message.from_user.id
    photo = user_last_photo.get(user_id)

    if not photo:
        await message.answer("❗ Avval rasm yuboring!")
        return

    status_msg = await message.answer("⏳ Rasm siqilmoqda...")
    try:
        file = await bot.get_file(photo.file_id)
        downloaded = await bot.download_file(file.file_path)
        image = Image.open(io.BytesIO(downloaded.getvalue()))

        compressed = image.resize((image.width // 2, image.height // 2), Image.LANCZOS)
        output_buffer = io.BytesIO()
        compressed.save(output_buffer, format="JPEG", quality=40)
        output_buffer.seek(0)

        original_kb = len(downloaded.getvalue()) // 1024
        new_kb = len(output_buffer.getvalue()) // 1024

        await message.answer_photo(
            BufferedInputFile(output_buffer.getvalue(), filename="compressed.jpg"),
            caption=f"🗜 Rasm siqildi!\n📦 Oldin: {original_kb} KB → 📉 Keyin: {new_kb} KB"
        )
        await save_effect(user_id, "Siqish")
        await status_msg.delete()
    except Exception as e:
        await status_msg.delete()
        await message.answer(f"❌ Xatolik: {str(e)}")


@router.message(F.text == "🔍 Aniqlash")
async def sharpen_photo(message: Message):
    await apply_effect(message, "Aniqlashni oshirish", lambda img: img.filter(ImageFilter.SHARPEN))


@router.message(F.text == "🟦 Piksellashtirish")
async def pixelate_photo(message: Message):
    def effect(img):
        small = img.resize((img.width // 10, img.height // 10), Image.NEAREST)
        return small.resize((img.width, img.height), Image.NEAREST)
    await apply_effect(message, "Piksellashtirish", effect)


@router.message(F.text == "💧 Watermark")
async def watermark_photo(message: Message):
    user_id = message.from_user.id
    photo = user_last_photo.get(user_id)

    if not photo:
        await message.answer("❗ Avval rasm yuboring!")
        return

    status_msg = await message.answer("⏳ Watermark qo'shilmoqda...")
    try:
        from PIL import ImageDraw, ImageFont

        file = await bot.get_file(photo.file_id)
        downloaded = await bot.download_file(file.file_path)
        image = Image.open(io.BytesIO(downloaded.getvalue())).convert("RGB")

        draw = ImageDraw.Draw(image)
        text = "© My Photo"
        font_size = max(30, image.width // 20)
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
        except:
            font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        x = image.width - text_w - 20
        y = image.height - text_h - 20

        draw.text((x + 2, y + 2), text, font=font, fill=(0, 0, 0, 128))
        draw.text((x, y), text, font=font, fill=(255, 255, 255, 200))

        output_buffer = io.BytesIO()
        image.save(output_buffer, format="JPEG", quality=95)
        output_buffer.seek(0)

        await message.answer_photo(
            BufferedInputFile(output_buffer.getvalue(), filename="watermark.jpg"),
            caption="💧 Watermark qo'shildi!"
        )
        await save_effect(user_id, "Watermark")
        await status_msg.delete()
    except Exception as e:
        await status_msg.delete()
        await message.answer(f"❌ Xatolik: {str(e)}")


@router.message(F.text == "📐 Format o'zgartirish")
async def format_photo(message: Message):
    format_keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Instagram (1080x1080)"), KeyboardButton(text="📌 Pinterest (1000x1500)")],
            [KeyboardButton(text="🖥 Full HD (1920x1080)"),   KeyboardButton(text="🔙 Orqaga")]
        ],
        resize_keyboard=True
    )
    await message.answer("📐 Qaysi formatga o'tkazaylik?", reply_markup=format_keyboard)


@router.message(F.text.in_(["📱 Instagram (1080x1080)", "📌 Pinterest (1000x1500)", "🖥 Full HD (1920x1080)"]))
async def apply_format(message: Message):
    user_id = message.from_user.id
    photo = user_last_photo.get(user_id)

    if not photo:
        await message.answer("❗ Avval rasm yuboring!")
        return

    formats = {
        "📱 Instagram (1080x1080)": (1080, 1080),
        "📌 Pinterest (1000x1500)": (1000, 1500),
        "🖥 Full HD (1920x1080)": (1920, 1080),
    }
    target_w, target_h = formats[message.text]
    status_msg = await message.answer(f"⏳ {message.text} formatiga o'tkazilmoqda...")
    try:
        file = await bot.get_file(photo.file_id)
        downloaded = await bot.download_file(file.file_path)
        image = Image.open(io.BytesIO(downloaded.getvalue())).convert("RGB")

        image.thumbnail((target_w, target_h), Image.LANCZOS)
        new_img = Image.new("RGB", (target_w, target_h), (255, 255, 255))
        offset_x = (target_w - image.width) // 2
        offset_y = (target_h - image.height) // 2
        new_img.paste(image, (offset_x, offset_y))

        output_buffer = io.BytesIO()
        new_img.save(output_buffer, format="JPEG", quality=95)
        output_buffer.seek(0)

        await message.answer_photo(
            BufferedInputFile(output_buffer.getvalue(), filename="formatted.jpg"),
            caption=f"📐 Format: {target_w}x{target_h} px",
            reply_markup=get_photo_keyboard()
        )
        await save_effect(user_id, "Format o'zgartirish")
        await status_msg.delete()
    except Exception as e:
        await status_msg.delete()
        await message.answer(f"❌ Xatolik: {str(e)}")


@router.message(F.text == "🔙 Orqaga")
async def go_back(message: Message):
    await message.answer("🔙 Asosiy menyu", reply_markup=get_photo_keyboard())


@router.message(F.text == "🎨 Rang kuchaytirish")
async def saturation_photo(message: Message):
    await apply_effect(message, "Rang kuchaytirish", lambda img: ImageEnhance.Color(img).enhance(2.5))


@router.message(F.text == "🖼 Oq ramka")
async def border_photo(message: Message):
    def effect(img):
        img = img.convert("RGB")
        border_size = max(20, img.width // 20)
        new_img = Image.new("RGB", (img.width + border_size * 2, img.height + border_size * 2), (255, 255, 255))
        new_img.paste(img, (border_size, border_size))
        return new_img
    await apply_effect(message, "Oq ramka", effect)


@router.message(F.text == "✨ HDR effekti")
async def hdr_photo(message: Message):
    def effect(img):
        img = ImageEnhance.Contrast(img).enhance(1.5)
        img = ImageEnhance.Color(img).enhance(1.4)
        img = ImageEnhance.Sharpness(img).enhance(2.0)
        img = ImageEnhance.Brightness(img).enhance(0.95)
        return img
    await apply_effect(message, "HDR effekti", effect)


@router.message(F.text == "📊 Statistika")
async def stats_button(message: Message):
    await cmd_stats(message)


@router.message(F.text == "❓ Yordam")
async def help_button(message: Message):
    await cmd_help(message)


async def main():
    dp.include_router(router)
    print("✅ Bot ishga tushdi!")
    print("📦 MongoDB ga ulandi!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())