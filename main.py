import asyncio
import logging
import requests
import os
from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties

# --------------------
# НАСТРОЙКИ
# --------------------
API_URL = "https://betgames9.betgames.tv/s/web/v1/game/results/testpartner?game_id=8&page=1&timezone=0"
BOT_TOKEN = os.getenv("BOT_TOKEN")  # токен берём из переменных окружения Railway
CHECK_INTERVAL = 4
threshold = 10
repeat_step = 5
admin_id = None

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

suits = ["c", "d", "h", "s"]
no_suit_count = {s: 0 for s in suits}
last_signaled = {s: 0 for s in suits}
last_seen_code = None


def fetch_results():
    try:
        resp = requests.get(API_URL, timeout=10)
        if resp.status_code == 200:
            return resp.json().get("runs", [])
        else:
            logging.error(f"API error: {resp.status_code}")
            return []
    except Exception as e:
        logging.error(f"Ошибка получения данных API: {e}")
        return []


async def check_game():
    global no_suit_count, last_signaled, last_seen_code

    while True:
        runs = fetch_results()

        if not runs:
            await asyncio.sleep(CHECK_INTERVAL)
            continue

        runs = sorted(runs, key=lambda x: x["time"])

        for run in runs:
            code = run["code"]
            if last_seen_code == code:
                continue

            last_seen_code = code
            player_card = run["results"]["player"]
            dealer_card = run["results"]["dealer"]

            player_suit = player_card[-1].lower()
            dealer_suit = dealer_card[-1].lower()

            for suit in suits:
                if suit == player_suit or suit == dealer_suit:
                    no_suit_count[suit] = 0
                else:
                    no_suit_count[suit] += 1

            for suit in suits:
                if no_suit_count[suit] >= threshold:
                    if (last_signaled[suit] == 0 and no_suit_count[suit] == threshold) or \
                       (last_signaled[suit] != 0 and no_suit_count[suit] >= last_signaled[suit] + repeat_step):
                        last_signaled[suit] = no_suit_count[suit]
                        await send_alert(suit, no_suit_count[suit])

        await asyncio.sleep(CHECK_INTERVAL)


async def send_alert(suit, count):
    if admin_id is None:
        return
    suit_names = {
        "c": "♣️ Трефы",
        "d": "♦️ Бубны",
        "h": "♥️ Червы",
        "s": "♠️ Пики"
    }
    text = f"⚠️ Масть {suit_names[suit]} не выпадала уже {count} раундов подряд!"
    await bot.send_message(chat_id=admin_id, text=text)


@dp.message(Command("start"))
async def start_cmd(message: types.Message):
    global admin_id
    admin_id = message.from_user.id
    await message.answer(
        f"Привет! 🤖 Я бот для отслеживания мастей в War of Bet.\n"
        f"Текущий порог: {threshold} раундов.\n"
        f"Повторный сигнал каждые {repeat_step} раундов.\n\n"
        "Команды:\n"
        "/set_threshold X — изменить порог\n"
        "/set_repeat X — изменить повтор\n"
        "/status — показать статус"
    )


@dp.message(Command("set_threshold"))
async def set_threshold_cmd(message: types.Message):
    global threshold
    try:
        value = int(message.text.split()[1])
        threshold = value
        await message.answer(f"✅ Порог изменён на {threshold} раундов")
    except:
        await message.answer("❌ Укажите число, например: /set_threshold 12")


@dp.message(Command("set_repeat"))
async def set_repeat_cmd(message: types.Message):
    global repeat_step
    try:
        value = int(message.text.split()[1])
        repeat_step = value
        await message.answer(f"✅ Повторный сигнал теперь каждые {repeat_step} раундов после порога")
    except:
        await message.answer("❌ Укажите число, например: /set_repeat 5")


@dp.message(Command("status"))
async def status_cmd(message: types.Message):
    status_text = "📊 Текущее состояние:\n"
    for suit in suits:
        status_text += f"{suit} — {no_suit_count[suit]} раундов без масти\n"
    status_text += f"\nПорог: {threshold}\nПовтор: {repeat_step}"
    await message.answer(status_text)


async def main():
    asyncio.create_task(check_game())
    await dp.start_polling(bot)


if _name_ == "_main_":
    asyncio.run(main())