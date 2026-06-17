from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes
import sqlite3
import time

# ================= DB =================
conn = sqlite3.connect("bot.db", check_same_thread=False)
c = conn.cursor()

c.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    points INTEGER DEFAULT 0
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS referrals (
    invited_id INTEGER UNIQUE,
    inviter_id INTEGER,
    timestamp INTEGER
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS redeemed (
    user_id INTEGER PRIMARY KEY
)
""")

conn.commit()

# ================= TOKEN =================
TOKEN = "8722947621:AAG2bWiImRmYJeJVvBA46b4WsnpfMbY_F7I"

# ================= MEMORY =================
last_start = {}

# ================= FUNCTIONS =================
def add_point(user_id, amount=1):
    c.execute("""
    INSERT INTO users (user_id, points)
    VALUES (?, ?)
    ON CONFLICT(user_id)
    DO UPDATE SET points = points + ?
    """, (user_id, amount, amount))
    conn.commit()


def get_points(user_id):
    c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    return row[0] if row else 0


def use_point(user_id, amount=5):
    c.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()

    if not row or row[0] < amount:
        return False

    c.execute("""
    UPDATE users
    SET points = points - ?
    WHERE user_id = ?
    """, (amount, user_id))

    conn.commit()
    return True


def get_leaderboard():
    c.execute("""
    SELECT user_id, points
    FROM users
    ORDER BY points DESC
    LIMIT 10
    """)
    return c.fetchall()

# ================= START =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    # anti spam start
    now = time.time()
    if user_id in last_start and now - last_start[user_id] < 3:
        return
    last_start[user_id] = now

    c.execute("INSERT OR IGNORE INTO users (user_id, points) VALUES (?, 0)", (user_id,))
    conn.commit()

    # referral
    if context.args:
        try:
            ref = context.args[0]

            if ref.startswith("ref_"):
                inviter_id = int(ref.replace("ref_", ""))

                if inviter_id != user_id:

                    c.execute("SELECT 1 FROM referrals WHERE invited_id=?", (user_id,))
                    already = c.fetchone()

                    if not already:
                        c.execute(
                            "INSERT INTO referrals (invited_id, inviter_id, timestamp) VALUES (?, ?, ?)",
                            (user_id, inviter_id, int(time.time()))
                        )
                        conn.commit()

                        add_point(inviter_id, 1)

                        # bonus viral
                        c.execute("SELECT COUNT(*) FROM referrals WHERE inviter_id=?", (inviter_id,))
                        count = c.fetchone()[0]

                        if count in [5, 10, 20]:
                            add_point(inviter_id, 3)

        except:
            pass

    keyboard = [
        [InlineKeyboardButton("🔗 Invite", callback_data="invite")],
        [InlineKeyboardButton("⭐ แต้ม", callback_data="points")],
        [InlineKeyboardButton("🎁 แลกโค้ด", callback_data="redeem")],
        [InlineKeyboardButton("🏆 Leaderboard", callback_data="leaderboard")]
    ]

    await update.message.reply_text(
        "🚀 ยินดีต้อนรับ สู่อาณาจักร MAFIA989",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ================= BUTTONS =================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "invite":
        user_id = query.from_user.id
        link = f"https://t.me/mafia989_bot?start=ref_{user_id}"
        await query.message.reply_text(f"🔗 ลิงก์เชิญแนะนำเพื่อน:\n{link}")

    elif query.data == "points":
        p = get_points(query.from_user.id)
        await query.message.reply_text(f"⭐ คุณมี {p} แต้ม")

    elif query.data == "redeem":
        user_id = query.from_user.id

        c.execute("SELECT 1 FROM redeemed WHERE user_id=?", (user_id,))
        used = c.fetchone()

        if used:
            await query.message.reply_text("❌ แลกไปแล้ว")
            return

        if use_point(user_id, 5):
            c.execute("INSERT INTO redeemed (user_id) VALUES (?)", (user_id,))
            conn.commit()
            await query.message.reply_text("🎁 แลกสำเร็จ: VIP2026")
        else:
            p = get_points(user_id)
            await query.message.reply_text(f"❌ แต้มไม่พอ ต้องใช้10แต้ม ({p})")

    elif query.data == "leaderboard":
        data = get_leaderboard()

        text = "🏆 TOP 10\n\n"

        for i, (uid, pts) in enumerate(data, start=1):
            try:
                user = await context.bot.get_chat(uid)
                name = user.first_name
            except:
                name = str(uid)

            text += f"{i}. {name} — ⭐ {pts}\n"

        await query.message.reply_text(text)

# ================= RUN =================
app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(CallbackQueryHandler(button_handler))

app.run_polling()