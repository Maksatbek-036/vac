import sqlite3
from aiogram import Bot, Dispatcher, executor, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.dispatcher.filters.state import State, StatesGroup

API_TOKEN = "7955600133:AAGjZn2VA0ENGiGdjraCHAouIYdAHDxtJ0Q"

bot = Bot(token=API_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)

# --- База данных ---
conn = sqlite3.connect("jobs.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    city TEXT,
    salary INTEGER,
    category TEXT,
    remote INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS subscriptions (
    user_id INTEGER,
    category TEXT
)
""")
conn.commit()

# --- FSM ---
class JobForm(StatesGroup):
    title = State()
    city = State()
    salary = State()
    category = State()
    remote = State()

# --- Список категорий ---
CATEGORIES = ["IT", "HR", "Marketing", "Sales", "Design", "Finance", "Education", "Healthcare"]

def category_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    buttons = [InlineKeyboardButton(text=cat, callback_data=f"cat_{cat}") for cat in CATEGORIES]
    kb.add(*buttons)
    return kb

def remote_keyboard():
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton(text="Да", callback_data="remote_yes"),
        InlineKeyboardButton(text="Нет", callback_data="remote_no")
    )
    return kb

# --- Команды ---
@dp.message_handler(commands=["start"])
async def start(message: types.Message):
    await message.answer("Привет! Я бот-агрегатор вакансий.\n"
                         "Команды:\n"
                         "/add - добавить вакансию\n"
                         "/jobs - посмотреть вакансии\n"
                         "/subscribe - подписаться на категорию")

@dp.message_handler(commands=["add"])
async def add_job(message: types.Message):
    await JobForm.title.set()
    await message.answer("Введите название вакансии:")

@dp.message_handler(state=JobForm.title)
async def process_title(message: types.Message, state: FSMContext):
    await state.update_data(title=message.text)
    await JobForm.next()
    await message.answer("Введите город:")

@dp.message_handler(state=JobForm.city)
async def process_city(message: types.Message, state: FSMContext):
    await state.update_data(city=message.text)
    await JobForm.next()
    await message.answer("Введите зарплату (число):")

@dp.message_handler(state=JobForm.salary)
async def process_salary(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ Введите число для зарплаты!")
        return
    await state.update_data(salary=message.text)
    await JobForm.next()
    await message.answer("Выберите категорию:", reply_markup=category_keyboard())

@dp.callback_query_handler(lambda c: c.data.startswith("cat_"), state=JobForm.category)
async def process_category_callback(callback_query: types.CallbackQuery, state: FSMContext):
    category = callback_query.data.replace("cat_", "")
    await state.update_data(category=category)
    await JobForm.next()
    await bot.send_message(callback_query.from_user.id, "Удалёнка?", reply_markup=remote_keyboard())

@dp.callback_query_handler(lambda c: c.data.startswith("remote_"), state=JobForm.remote)
async def process_remote_callback(callback_query: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    remote_val = 1 if callback_query.data == "remote_yes" else 0

    cursor.execute("INSERT INTO jobs (title, city, salary, category, remote) VALUES (?, ?, ?, ?, ?)",
                   (data["title"], data["city"], int(data["salary"]), data["category"], remote_val))
    conn.commit()

    # --- Рассылка подписчикам ---
    cursor.execute("SELECT user_id FROM subscriptions WHERE category=?", (data["category"],))
    subscribers = cursor.fetchall()
    for sub in subscribers:
        await bot.send_message(sub[0],
            f"📢 Новая вакансия!\n\n💼 {data['title']}\n🏙️ {data['city']}\n💰 Зарплата: {data['salary']}\n📂 Категория: {data['category']}\n🌍 Удалёнка: {'Да' if remote_val else 'Нет'}"
        )

    await bot.send_message(callback_query.from_user.id, "✅ Вакансия добавлена и разослана подписчикам!")
    await state.finish()

# --- Просмотр вакансий ---
@dp.message_handler(commands=["jobs"])
async def list_jobs(message: types.Message):
    cursor.execute("SELECT title, city, salary, category, remote FROM jobs")
    jobs = cursor.fetchall()
    if not jobs:
        await message.answer("Вакансий пока нет.")
    else:
        text = "\n\n".join([f"💼 {j[0]}\n🏙️ {j[1]}\n💰 {j[2]}\n📂 {j[3]}\n🌍 {'Удалёнка' if j[4] else 'Офис'}"
                            for j in jobs])
        await message.answer(text)

# --- Подписка ---
@dp.message_handler(commands=["subscribe"])
async def subscribe(message: types.Message):
    await message.answer("Введите категорию для подписки:")

@dp.message_handler(lambda m: not m.text.startswith("/") and len(m.text) < 30)
async def save_subscription(message: types.Message):
    cursor.execute("INSERT INTO subscriptions (user_id, category) VALUES (?, ?)",
                   (message.from_user.id, message.text))
    conn.commit()
    await message.answer(f"Вы подписались на категорию: {message.text}")

if __name__ == "__main__":
    executor.start_polling(dp, skip_updates=True)
