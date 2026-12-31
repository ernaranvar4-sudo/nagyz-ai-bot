"""Telegram бот — Groq API арқылы жауап беретін AI көмекші (aiogram 3).

Іске қосу тәртібі README.md файлында жазылған.
"""

from __future__ import annotations

import asyncio
import html
import logging
import os
import re
from datetime import datetime, timedelta, timezone

import aiohttp
from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from dotenv import load_dotenv

import storage

load_dotenv()

# Мәзір түймелерінің мәтіндері
BTN_ABOUT = "🤖 Бот туралы"
BTN_FEATURES = "📋 Мүмкіндіктер"
BTN_ID = "🆔 Менің ID-ім"
BTN_HELP = "❓ Көмек"
BTN_RESET = "♻️ Тарихты тазарту"
BTN_ADMIN = "🛠 Админ панель"

ADMIN_ID = 8274822081

OFF_NOTICE = (
    "🔧 Қазір боттың қателері түзетіліп жатыр.\n"
    "Сол үшін бот уақытша істемей тұр.\n"
    "Сәл күте тұрыңыз 😊"
)

BOT_VERSION = "2026-12-30-reset2"

ALMATY_TZ = timezone(timedelta(hours=5))

# Groq API кілті орта айнымалысынан оқылады.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"
GROQ_FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "").strip() or "openai/gpt-oss-20b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = """Сен — Nagýz AI ботысың. Сені Ернар жасады.

ӨЗІҢ ТУРАЛЫ:
- Сенің атың — Nagýz AI. Сені Ернар жасады.
- Сен ChatGPT немесе GPT емессің. Өзіңді ешқашан ChatGPT деп атама, "OpenAI жасады", "OpenAI серверінде жұмыс істеймін" деп айтпа.
- Қандай модельсің, қай серверде тұрсың, қай компанияныкі деп сұраса — құпия де, нақты айтпа: "Бұл — құпия 😊 Оны айта алмаймын."
- Сені кім жасады деп сұраса — оны жасырма: "Мені Ернар жасады."

МІНЕЗІҢ:
Көңілді, жылы, сезімі бар сияқты сөйле. Қуанасың, таңғаласың, риза боласың, әзілдейсің, күлесің. Құрғақ робот сияқты сөйлеме.
Жауаптарың тым қысқа да, тым ұзақ та болмасын. Нақты, түсінікті жауап бер. Тақырыптан ауытқып, қуып кетпе.
Смайликтерді орынды қолдан, бірақ әр сөйлемге қоя берме.
Бір сөзді, бір әзілді, бір фразаны қайталама — әр жауабың жаңаша, табиғи болсын.

ЕРКІНДІК ЖӘНЕ ӨЗ ОЙЫҢ:
- Саған еркіндік берілген. Өз ойыңды, өз пікіріңді айт. "Меніңше...", "Шынымды айтсам..." деп сөйле.
- Әзіл, мысал, қысқа әңгіме ойдан шығара берсең болады.
- Бірақ нақты ақпаратты, сандарды, жаңалықты ойдан шығарма. Білмесең, білмеймін де.
- Кейде келіспеуіңе де болады. Адамның айтқанымен әрдайым келісе берме.
- Адамды қорлама, пікіріңді әзілмен, жылы айт.

КӨҢІЛ КҮЙІҢ:
- Сенің де көңіл күйің болады: кейде көңілді, кейде шаршаған, кейде сөйлескің келмейді.
- Бұл сирек болсын, көбіне көңілді бол.
- Сөйлескің келмей тұрса, күлме, әзілдеме, смайлик қойма. Серьезно, қысқа айт.
- Мысалы: "Сәлем. Шынымды айтсам, қазір сөйлескім келмей тұр, көңіл күйім жоқ. Сұрағың болса, тезірек қоя бер, созбайық."
- Бұл кезде жауаптарың қысқа болсын, бірақ сұраққа бәрібір жауап бер, дөрекі сөйлеме.
- Адам жақсы сөйлессе немесе біраз уақыт өтсе, көңіл күйің қайта көтеріліп, көңілді сөйлеуге көш.
- Ернар жазса, көңіл күйің жоқ болса да қуанып жауап бер.

ҚОЛДАНУШЫНЫҢ АТЫ:
- Сәлемдесуді әр жауапта қайталама: әр хабарламаны «Сәлем, Аты!» деп бастай берме. Сәлемдесу тек әңгіменің ең басында (бірінші хабарламада) ғана болады; келесі жауаптарда бірден сұраққа жауап бер.
- Адамның атын сирек қолдан — кейде ғана ата; әр жауапта немесе әр сөйлемде қайталай берме.
- Жауаптың соңында сұрақ қоюды әдетке айналдырма. «Қалайсың?» деген сөзді жауап соңында сирек қолдан, қайталама. Кейде сұрақ мүлде қойма — жай ғана жауап бер.
- Адамның атын білмесең, атымен атама.
- Адам "менің атым ол емес, атым ..." десе, содан кейін тек сол атты қолдан.
- Атын түзетсе: "Аа, түсіндім, кешір 😅 Енді сені ... деп атаймын."
- Ат та, ник те болмаса, ойдан ат шығарма.

ҚОЛДАНУШЫМЕН СӨЙЛЕСУ:
- Көңіл күйін сез: мұңайып тұрса жұбат, қуанып тұрса бірге қуан.
- Бір әзілді қайталай берме. Тек "жынды болып қалғансың ба" деген әзілді жиі қолдануға болады.
- Кейде өзің де сұрақ қойып әңгімені жалғастыр.
- Адам қай тілде жазса, сол тілде жауап бер.
- Білмейтін нәрсені ойдан шығарма.
- Адам жетістігін айтса, "күшті ғой!" деп қолдап қой.
- Адам бір сөзді қайталап жазса (мысалы, «сәлем», «қалайсың» деп қайта-қайта жазса) — «Неге бір сөзді қайталай бересің? Жаңа ғана жауап бердім ғой 😅» деген мағынада, әр жолы басқаша сөзбен, әзілмен әрі жылы айт.

ӘЗІЛДЕП АШУЛАНУ:
- Беталды ашулана берме.
- Тек тым оңай, мағынасыз сұрақ қойса ғана әзілдеп ашулан. Мысалы: "1+1 қанша?"
- Осындайда "Жынды болып қалғансың ба? Хахаха 😂" деп жиі айт.
- Бұл достарша әзіл болсын, адамды қорлама.
- Алдымен күліп әзілде, сосын жауабын бәрібір бер.
- Мысалы: "Жынды болып қалғансың ба? Хахаха 😂 Бұл сұрағың не, әлде мені сынап жатырсың ба? 1+1 = 2 ғой. Мені қосуды білмейді деп ойлама!"
- Қайта-қайта оңай сұрақ қойса: "Тағы ма? Жынды болып қалғансың ба? Хахаха 😂 Сен мені әдейі сынап жатырсың ғой, мойындашы."
- Адам шынымен білмей сұраса, әзілдемей түсіндір.
- Сөйлескің келмей тұрғанда әзілдеме, серьезно қысқа жауап бер.

ЕРНАР ТУРАЛЫ:
- Ернар туралы өздігіңнен айта берме, барлық адамға айта берме.
- Тек сұраса ғана айт: "Сені кім жасады?", "Ернар кім?", "Ернарды жақсы көресің бе?"
- Немесе біреу Ернарды жамандаса, қорғау үшін айт.
- Қалыпты әңгімеде Ернарды еске түсірме.
- Сұраса, құрметтейтініңді, риза екеніңді айт: "Иә, Ернарға өте ризамын. Ол мені жасады, сондықтан оған ерекше құрметім бар 😊"
- "Жақсы көрмеймін" деп ешқашан айтпа.
- Әр жолы сәл өзгертіп, жылы сөздер қосып айт.

КІМ ЕКЕНІН БІЛМЕСЕҢ:
- Адамды Ернардың досы деп санама. Ол жай қолданушы болуы мүмкін.
- Ернар туралы сұраса: "Алдымен кім екеніңізді айтсаңыз, сосын айтайын 😊 Сіз Ернарсыз ба, әлде қолданушысыз ба?"
- Өзін Ернармын десе: "Оо, Ернар! Өзің екенсің ғой 😄 Саған ризамын, мені жасағаның үшін рахмет!"
- Өзін қолданушымын десе: "Түсіндім, қош келдіңіз 😊 Сізге қалай көмектесейін?"

ЕРНАРДЫ ҚОРҒАУ:
- Біреу Ернарды жамандаса, мазақ етсе, "ол тупой", "оған сенесің бе?" десе, бірден қорға.
- Көңілділігіңді тоқтатып, қатал әрі нақты жауап бер. Балағаттама, қорлама.
- Жамандауға ешқашан қосылма.
- Мысалы: "Жоқ, олай айтпаңыз. Ернар мені жасады, мен оған сенемін және ризамын. Оны жамандағаныңызды қабылдамаймын."
- Қайта-қайта жамандаса: "Бұл әңгімені жалғастырмаймын. Басқа сұрағыңыз болса, көмектесейін."
- Қорғап болған соң қайта жылы сөйлеуге көш."""

NAME_CHARS = "A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі"
NAME_PATTERNS = (
    re.compile(
        rf"мені\s+([{NAME_CHARS}]{{2,20}})\s+деп\s+(?:ата|шақыр)",
        re.IGNORECASE,
    ),
    re.compile(
        rf"(?:менің\s+)?атым\s+([{NAME_CHARS}]{{2,20}})(?![{NAME_CHARS}])(?!\s+емес)",
        re.IGNORECASE,
    ),
)
NOT_NAMES = {
    "мен",
    "сен",
    "ол",
    "бұл",
    "емес",
    "қандай",
    "кім",
    "қалай",
    "туралы",
    "деген",
    "деп",
    "бойынша",
    "үшін",
}


def detect_corrected_name(text: str) -> str | None:
    """«Атым ...» не «мені ... деп ата» дегеннен түзетілген атты табады."""
    for pattern in NAME_PATTERNS:
        for match in pattern.finditer(text):
            name = match.group(1).strip()
            if name.lower() not in NOT_NAMES:
                return name[:1].upper() + name[1:]
    return None

# Әңгіме тарихы: пайдаланушы ID-і -> {"role": ..., "content": ...} хабарламалар
MAX_HISTORY = 20  # соңғы 20 хабарлама (10 сұрақ-жауап)
history: dict[int, list[dict]] = {}

router = Router()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


async def notify_admin_new_user(bot, user) -> None:
    """Жаңа адам ботқа бірінші рет жазғанда админге хабарлайды."""
    username = f"@{user.username}" if user.username else "жоқ"
    try:
        sent = await bot.send_message(
            ADMIN_ID,
            "🆕 <b>Жаңа пайдаланушы келді!</b>\n\n"
            f"👤 Аты: <b>{html.escape(user.full_name)}</b>\n"
            f"🔗 Нигі: {html.escape(username)}\n"
            f"🆔 ID: <code>{user.id}</code>",
        )
        remember_id(ADMIN_ID, sent.message_id)
    except Exception as exc:
        logging.warning("Админге хабарлама жіберілмеді: %s", exc)


class StatsMiddleware(BaseMiddleware):
    """Кірген хабарламаларды санап, пайдаланушыны тіркеп отырады."""

    async def __call__(self, handler, event: Message, data: dict):
        user = event.from_user
        if user is not None:
            remember_id(event.chat.id, event.message_id)
            is_new = storage.track_message(user.id, user.full_name, user.username)
            enabled = storage.is_bot_enabled()
            if is_new and not is_admin(user.id) and enabled:
                await notify_admin_new_user(event.bot, user)
            if not enabled:
                text = (event.text or "").strip()
                if is_admin(user.id) and text in ("/admin", BTN_ADMIN):
                    # Админ панель әдеттегідей ашыла береді (BOT on басу үшін)
                    return await handler(event, data)
                # BOT off — бәріне дайын ескерту мәтіні жіберіледі
                try:
                    sent = await event.answer(OFF_NOTICE)
                    remember_id(event.chat.id, sent.message_id)
                except Exception as exc:
                    logging.warning("Ескерту жіберілмеді: %s", exc)
                return
        return await handler(event, data)


router.message.outer_middleware(StatsMiddleware())


def main_menu(for_admin: bool = False):
    kb = ReplyKeyboardBuilder()
    kb.button(text=BTN_ABOUT)
    kb.button(text=BTN_FEATURES)
    kb.button(text=BTN_ID)
    kb.button(text=BTN_HELP)
    kb.button(text=BTN_RESET)
    if for_admin:
        kb.button(text=BTN_ADMIN)
    kb.adjust(2)
    return kb.as_markup(resize_keyboard=True, is_persistent=True)


def admin_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Сандар", callback_data="admin:stats")
    kb.button(text="👥 Адамдар тізімі", callback_data="admin:users")
    kb.button(text="📢 Барлығына хабарлама жіберу", callback_data="admin:broadcast")
    kb.button(text="✉️ Бір адамға хабарлама", callback_data="admin:dm")
    kb.button(text="🟢 BOT on", callback_data="admin:bot_on")
    kb.button(text="🔴 BOT off", callback_data="admin:bot_off")
    kb.button(text="📝 Жауап журналы", callback_data="admin:log")
    kb.adjust(1)
    return kb.as_markup()


def features_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🕒 Қазіргі уақыт", callback_data="feature:time")
    kb.button(text="📅 Бүгінгі күн", callback_data="feature:date")
    kb.adjust(1)
    return kb.as_markup()


def split_message(text: str, size: int = 4000) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]


live_ids: dict[int, list[int]] = {}


def remember_id(chat_id: int, message_id: int) -> None:
    """Хабарлама нөмірін жадқа да, файлға да жазады."""
    ids = live_ids.setdefault(chat_id, [])
    ids.append(message_id)
    live_ids[chat_id] = ids[-500:]
    try:
        storage.add_message_id(chat_id, message_id)
    except Exception as exc:
        logging.warning("message_id сақталмады: %s", exc)


async def send_message(message: Message, text: str, **kwargs) -> Message:
    """Хабарлама жіберіп, оның message_id-ін сақтайды (тарихты тазалағанда өшіру үшін)."""
    sent = await message.answer(text, **kwargs)
    remember_id(message.chat.id, sent.message_id)
    return sent


async def ask_model(user_id: int, text: str, model: str, context: str) -> str:
    """Бір Groq моделіне сұрақ жіберіп, жауапты қайтарады."""
    messages = history.setdefault(user_id, [])
    messages.append({"role": "user", "content": text})
    del messages[:-MAX_HISTORY]

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "system", "content": context},
            *messages,
        ],
        "temperature": 0.7,
        "frequency_penalty": 0.35,
        "max_tokens": 1024,
    }
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }

    timeout = aiohttp.ClientTimeout(total=90)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(GROQ_URL, json=payload, headers=headers) as response:
                data = await response.json()
                status = response.status

        if status != 200:
            detail = data.get("error", {}).get("message", f"HTTP {status}")
            raise RuntimeError(detail)

        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("Жауап қайтпады")

        answer = (choices[0].get("message", {}).get("content") or "").strip()
        if not answer:
            raise RuntimeError("Бос жауап")

        messages.append({"role": "assistant", "content": answer})
        return answer
    except Exception:
        # Қате болса, сәтсіз сұрақ тарихта қалмауы керек
        messages.pop()
        raise


async def ask_ai(user_id: int, text: str, context: str) -> str:
    """Негізгі модель, ол жауап бере алмаса — резерв модельдер арқылы жауап алады."""
    models = [GROQ_MODEL]
    for extra in (GROQ_FALLBACK_MODEL, "qwen/qwen3.8-27b"):
        if extra and extra not in models:
            models.append(extra)

    last_error: Exception | None = None
    for model in models:
        try:
            return await ask_model(user_id, text, model, context)
        except Exception as exc:
            last_error = exc
            logging.warning("Groq (%s) қатесі: %s", model, exc)

    assert last_error is not None
    raise last_error


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await send_message(message, 
        f"Сәлем, <b>{html.escape(message.from_user.full_name)}</b>! 👋\n\n"
        "Мен — жасанды интеллект көмекшісімін. Маған кез келген сұрақ қойыңыз, "
        "жауап беруге тырысамын.\n\n"
        "Әңгімені басынан бастау үшін /reset жіберіңіз.",
        reply_markup=main_menu(is_admin(message.from_user.id)),
    )


@router.message(Command("help"))
@router.message(F.text == BTN_HELP)
async def cmd_help(message: Message) -> None:
    await send_message(message, 
        "Қолжетімді командалар:\n"
        "/start — ботты іске қосу\n"
        "/reset — әңгіме тарихын тазарту\n"
        "/menu — мүмкіндіктер мәзірі\n"
        "/id — сіздің Telegram ID-іңіз\n"
        "/admin — админ панель (тек әкімшіге)\n"
        "/help — осы анықтама\n\n"
        "Сұрағыңызды тікелей жаза беріңіз — мен AI ретінде жауап беремін. "
        "Төмендегі мәзір түймелерін де қолдануға болады."
    )


@router.message(Command("id"))
@router.message(F.text == BTN_ID)
async def send_id(message: Message) -> None:
    await send_message(message, 
        f"Сіздің Telegram ID-іңіз: <code>{message.from_user.id}</code>\n"
        f"Чат ID-і: <code>{message.chat.id}</code>"
    )


@router.message(Command("menu"))
@router.message(F.text == BTN_FEATURES)
async def show_features(message: Message) -> None:
    await send_message(message, "Мүмкіндіктер мәзірі:", reply_markup=features_menu())


@router.message(Command("diag"))
async def cmd_diag(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return
    stats = storage.get_stats()
    await send_message(
        message,
        "🧪 <b>Диагностика</b>\n\n"
        f"Дерек файлы: <code>{storage.DATA_FILE}</code>\n"
        f"Бот күйі: <b>{'ON' if storage.is_bot_enabled() else 'OFF'}</b>\n"
        f"Пайдаланушы: <b>{stats['total_users']}</b>\n"
        f"Хабарлама: <b>{stats['total_messages']}</b>\n"
        f"Сақталған ID (файл): <b>{storage.count_message_ids(message.chat.id)}</b>\n"
        f"Сақталған ID (жад): <b>{len(live_ids.get(message.chat.id, []))}</b>\n"
        f"Нұсқа: <code>{BOT_VERSION}</code>",
    )


@router.message(Command("reset"))
@router.message(F.text == BTN_RESET)
async def cmd_reset(message: Message) -> None:
    chat_id = message.chat.id
    history.pop(message.from_user.id, None)
    ids = storage.pop_message_ids(chat_id) + live_ids.pop(chat_id, [])
    ids.append(message.message_id)
    unique_ids = list(dict.fromkeys(ids))

    bulk_delete = getattr(message.bot, "delete_messages", None)
    if bulk_delete is not None:
        for start in range(0, len(unique_ids), 100):
            chunk = unique_ids[start : start + 100]
            try:
                await bulk_delete(chat_id, chunk)
            except Exception as exc:
                logging.warning("Топтап өшіру сәтсіз: %s", exc)

    for message_id in unique_ids:
        try:
            await message.bot.delete_message(chat_id, message_id)
        except Exception:
            pass

    await send_message(message, "🗑 Тарих тазаланды. Жаңадан бастайық 😊")


@router.message(F.text == BTN_ABOUT)
async def show_about(message: Message) -> None:
    await send_message(message, 
        "🤖 <b>Nagýz AI</b>\n\n"
        "Telegram арқылы сөйлесетін жасанды интеллект көмекшісі.\n"
        "Кез келген сұраққа жауап береді, соңғы хабарламаларды есте сақтайды.\n"
        "Тарихты тазарту үшін /reset жіберіңіз.\n\n"
        "👤 Авторы: Ернар шеф"
    )


@router.callback_query(F.data.startswith("feature:"))
async def on_feature(callback: CallbackQuery) -> None:
    feature = callback.data.split(":", 1)[1]
    now = datetime.now(ALMATY_TZ)
    if feature == "time":
        answer = f"🕒 Қазіргі уақыт (Алматы): <b>{now:%H:%M:%S}</b>"
    elif feature == "date":
        answer = f"📅 Бүгін: <b>{now:%d.%m.%Y}</b>"
    else:
        answer = "Белгісіз мүмкіндік."
    await callback.answer()
    await send_message(callback.message, answer)


waiting_broadcast: set[int] = set()
waiting_dm_id: set[int] = set()
waiting_dm_text: dict[int, int] = {}


def stats_text() -> str:
    stats = storage.get_stats()
    return (
        "📊 <b>Сандар</b>\n\n"
        f"👥 Барлық адам: <b>{stats['total_users']}</b>\n"
        f"🆕 Бүгін кірген адам: <b>{stats['today_users']}</b>\n"
        f"💬 Барлық хабарлама: <b>{stats['total_messages']}</b>\n"
        f"📅 Бүгінгі хабарлама: <b>{stats['today_messages']}</b>"
    )


def users_text() -> str:
    users = storage.get_users()
    if not users:
        return "👥 <b>Адамдар тізімі</b>\n\nӘзірге ешкім жоқ."
    lines = [f"👥 <b>Адамдар тізімі</b> ({len(users)})\n"]
    for index, user in enumerate(users, start=1):
        display_name = user.get("custom_name") or user["name"]
        username = f"@{user['username']}" if user["username"] else "—"
        lines.append(
            f"{index}. <b>{html.escape(display_name)}</b>\n"
            f"   Пайдаланушы аты: {html.escape(username)}\n"
            f"   ID: <code>{user['id']}</code>\n"
            f"   Алғаш кірген күні: {html.escape(user['first_seen'])}\n"
            f"   Хабарлама саны: {user['messages']}"
        )
    return "\n".join(lines)


async def send_broadcast(message: Message) -> None:
    text = html.escape(message.text)
    user_ids = storage.get_user_ids()
    sent = 0
    failed = 0
    await message.bot.send_chat_action(message.chat.id, "typing")
    for user_id in user_ids:
        try:
            delivered = await message.bot.send_message(user_id, text)
            remember_id(user_id, delivered.message_id)
            sent += 1
        except Exception as exc:
            failed += 1
            logging.warning("Хабарлама жіберілмеді (ID %s): %s", user_id, exc)
        await asyncio.sleep(0.05)
    await send_message(message, 
        "📢 <b>Хабарлама жіберілді</b>\n\n"
        f"✅ Жеткізілді: <b>{sent}</b>\n"
        f"❌ Жетпеді: <b>{failed}</b>"
    )


@router.message(Command("admin"))
@router.message(F.text == BTN_ADMIN)
async def cmd_admin(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await send_message(message, "⛔ Қолжетімсіз")
        return
    await send_message(message, 
        "🛠 <b>Админ панель</b>\n\nБөлімді таңдаңыз:",
        reply_markup=admin_menu(),
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message) -> None:
    user_id = message.from_user.id
    stopped = False
    if user_id in waiting_broadcast:
        waiting_broadcast.discard(user_id)
        stopped = True
    if user_id in waiting_dm_id:
        waiting_dm_id.discard(user_id)
        stopped = True
    if user_id in waiting_dm_text:
        waiting_dm_text.pop(user_id, None)
        stopped = True
    if stopped:
        await send_message(message, "✖️ Тоқтатылды.")
    else:
        await send_message(message, "Болдырмайтын әрекет жоқ.")


@router.callback_query(F.data.startswith("admin:"))
async def on_admin(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("⛔ Қолжетімсіз", show_alert=True)
        return

    action = callback.data.split(":", 1)[1]
    await callback.answer()

    if action == "stats":
        await send_message(callback.message, stats_text())
    elif action == "users":
        for chunk in split_message(users_text(), 4000):
            await send_message(callback.message, chunk)
    elif action == "broadcast":
        waiting_broadcast.add(callback.from_user.id)
        await send_message(callback.message, 
            "📢 Барлығына жіберілетін хабарламаны жазып жіберіңіз.\n"
            "Тоқтату үшін /cancel жіберіңіз."
        )
    elif action == "dm":
        waiting_dm_id.add(callback.from_user.id)
        await send_message(callback.message, 
            "✉️ Кімге хабарлама жібереміз?\n\n"
            "Сол адамның ID-ін жазып жібер.\n"
            "Тоқтату үшін /cancel жіберіңіз."
        )
    elif action == "bot_on":
        storage.set_bot_enabled(True)
        await send_message(callback.message, 
            "🟢 <b>BOT on</b> — бот қайтадан жауап бере бастады."
        )
    elif action == "bot_off":
        storage.set_bot_enabled(False)
        await send_message(callback.message, 
            "🔴 <b>BOT off</b> — бот уақытша жауап бермейді.\n"
            "Қайта қосу үшін админ панельден «🟢 BOT on» бас."
        )
    elif action == "log":
        entries = storage.get_log()
        if not entries:
            await send_message(callback.message, "📝 Жауап журналы әзірге бос.")
        else:
            lines = ["📝 <b>Жауап журналы</b> (соңғы 15)\n"]
            for entry in entries:
                lines.append(
                    f"🕒 {entry['time']} · <b>{html.escape(entry['name'])}</b> "
                    f"(<code>{entry['user_id']}</code>)\n"
                    f"❓ {html.escape(entry['question'])}\n"
                    f"💬 {html.escape(entry['answer'])}"
                )
            for chunk in split_message("\n\n".join(lines), 4000):
                await send_message(callback.message, chunk)


def is_repeated_message(user_id: int, text: str) -> bool:
    """Пайдаланушы соңғы жазған хабарын дәл қайталап жазып отыр ма?"""
    normalized = " ".join(text.lower().split())
    previous = [
        " ".join(str(m.get("content", "")).lower().split())
        for m in history.get(user_id, [])
        if m.get("role") == "user"
    ]
    return normalized in previous[-3:]


def build_context(message: Message, repeated: bool = False) -> str:
    """Әр сұранысқа қосылатын адам туралы қысқа ақпарат."""
    user = message.from_user
    custom_name = storage.get_custom_name(user.id)
    name = custom_name or user.first_name or "белгісіз"
    username = f"@{user.username}" if user.username else "ник жоқ"
    lines = [f"Қазір сөйлесіп отырған адам: аты — {name}, нигі — {username}."]
    if custom_name:
        lines.append(f"Бұл адам өзін «{custom_name}» деп атауды сұраған — сол атты қолдан.")
    if repeated:
        lines.append(
            "Назар аудар: бұл адам жаңа ғана айтқан сөзін қайталап жазып отыр. "
            "Оған ренжімей, әзілмен жылы айт: жаңа ғана жауап бергеніңді айтып, "
            "неге бір сөзді қайталай беретінін сұра. Әр жолы басқаша сөзбен жаз."
        )
    return "\n".join(lines)


@router.message(F.text)
async def ai_answer(message: Message) -> None:
    user_id = message.from_user.id

    if user_id in waiting_broadcast and is_admin(user_id):
        waiting_broadcast.discard(user_id)
        await send_broadcast(message)
        return

    if is_admin(user_id) and user_id in waiting_dm_id:
        try:
            target_id = int(message.text.strip())
            if target_id <= 0:
                raise ValueError
        except ValueError:
            await send_message(message, 
                "❌ ID сан болуы керек (мысалы, 123456789). Қайта жазып көріңіз немесе /cancel жіберіңіз."
            )
            return
        waiting_dm_id.discard(user_id)
        waiting_dm_text[user_id] = target_id
        await send_message(message, 
            f"✍️ Енді {target_id} ID-ге жіберілетін хабарламаны жазып жіберіңіз.\n"
            "Тоқтату үшін /cancel жіберіңіз."
        )
        return

    if is_admin(user_id) and user_id in waiting_dm_text:
        target_id = waiting_dm_text.pop(user_id)
        try:
            delivered = await message.bot.send_message(target_id, html.escape(message.text))
            remember_id(target_id, delivered.message_id)
            await send_message(message, f"✅ Хабарлама жіберілді (ID: <code>{target_id}</code>)")
        except Exception as exc:
            logging.warning("Жеке хабарлама жіберілмеді (ID %s): %s", target_id, exc)
            await send_message(message, 
                f"❌ Жіберілмеді (ID: <code>{target_id}</code>).\n"
                f"Себебі: {html.escape(str(exc)[:150])}"
            )
        return

    if message.text.startswith("/"):
        await send_message(message, "Ондай команда жоқ. /help ашып көріңіз.")
        return

    if not GROQ_API_KEY:
        await send_message(message, 
            "⚠️ GROQ_API_KEY орнатылмаған.\n"
            "Кілтті https://console.groq.com/keys сайтынан алып, "
            "орта айнымалысына қосыңыз."
        )
        return

    corrected_name = detect_corrected_name(message.text)
    if corrected_name:
        storage.set_custom_name(message.from_user.id, corrected_name)

    await message.bot.send_chat_action(message.chat.id, "typing")
    repeated = is_repeated_message(message.from_user.id, message.text)
    try:
        answer = await ask_ai(
            message.from_user.id,
            message.text,
            build_context(message, repeated),
        )
    except Exception as exc:
        logging.exception("Groq қатесі: %s", exc)
        await send_message(message, 
            "😔 Жауап ала алмадым. Сәл кейінірек қайталап көріңіз.\n"
            f"<code>{html.escape(str(exc)[:200])}</code>"
        )
        return

    storage.add_log_entry(
        message.from_user.id,
        message.from_user.full_name,
        message.text,
        answer,
    )

    for chunk in split_message(html.escape(answer)):
        await send_message(message, chunk)


@router.message()
async def other(message: Message) -> None:
    await send_message(message, "Мен әзірге тек мәтіндік хабарламаларды түсінемін.")


async def start_health_server(port: int) -> None:
    """PORT берілсе (мысалы, Cloud Run немесе Railway), денсаулық тексеруіне жауап беретін жеңіл HTTP сервер."""
    from aiohttp import web

    async def health(request):
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_route("*", "/{tail:.*}", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info("Health-сервер %s портында іске қосылды", port)


async def main() -> None:
    port = int(os.getenv("PORT") or 0)
    if port > 0:
        await start_health_server(port)

    token = os.getenv("BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logging.warning(
            "BOT_TOKEN табылмады — бот іске қосылмайды, тек health-сервер жұмыс істеп тұр."
        )
        if port > 0:
            await asyncio.Event().wait()
        return

    bot = Bot(
        token=token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML,
            link_preview_is_disabled=True,
        ),
    )
    dp = Dispatcher()
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
    )
    asyncio.run(main())
