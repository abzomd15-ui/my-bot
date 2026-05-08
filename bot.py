import logging
import json
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes, ConversationHandler
)

# ========== الإعدادات ==========
TOKEN = "8648863068:AAFhwc27LR5x-xzzCWOoa6NqY5S0TpTK89c"
ADMIN_ID = 6290804092
ADMIN_USERNAME = "@Abdo151000"

# ========== حالات المحادثة ==========
CHOOSE_TEAM, SEND_USERNAME = range(2)

# ========== ملف البيانات ==========
DATA_FILE = "data.json"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "teams": {
            "content": {"name": "✍️ صناعة المحتوى", "open": True, "members": []},
            "design": {"name": "🎨 فريق الرسم", "open": True, "members": []}
        },
        "pending": []
    }

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# ========== /start ==========
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = load_data()
    keyboard = []
    for team_id, team in data["teams"].items():
        status = "🟢 مفتوح" if team["open"] else "🔴 مغلق"
        keyboard.append([InlineKeyboardButton(
            f"{team['name']} - {status}",
            callback_data=f"join_{team_id}"
        )])
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "👋 أهلاً بك!\n\nاختار الفريق اللي عايز تنضم إليه:",
        reply_markup=reply_markup
    )
    return CHOOSE_TEAM

# ========== اختيار الفريق ==========
async def choose_team(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = load_data()
    team_id = query.data.replace("join_", "")

    if team_id not in data["teams"]:
        await query.edit_message_text("❌ فريق غير موجود!")
        return ConversationHandler.END

    team = data["teams"][team_id]
    if not team["open"]:
        await query.edit_message_text(f"❌ {team['name']} مغلق حالياً.\n\nجرب تاني بعدين!")
        return ConversationHandler.END

    context.user_data["selected_team"] = team_id
    await query.edit_message_text(
        f"✅ اخترت: {team['name']}\n\n"
        f"دلوقتي ابعت الـ username بتاعك\n"
        f"(مثال: @YourUsername)"
    )
    return SEND_USERNAME

# ========== استلام اليوزرنيم ==========
async def receive_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.message.text.strip()
    user = update.effective_user
    team_id = context.user_data.get("selected_team")
    data = load_data()

    if team_id not in data["teams"]:
        await update.message.reply_text("❌ حصل خطأ، ابدأ من أول بـ /start")
        return ConversationHandler.END

    team = data["teams"][team_id]

    # تحقق لو مسجل قبل كده
    for member in team["members"]:
        if member["user_id"] == user.id:
            await update.message.reply_text("⚠️ إنت مسجل بالفعل في هذا الفريق!")
            return ConversationHandler.END

    # تحقق لو في pending
    for p in data["pending"]:
        if p["user_id"] == user.id:
            await update.message.reply_text("⏳ طلبك بالفعل قيد المراجعة، استنى الموافقة!")
            return ConversationHandler.END

    # حفظ الطلب
    pending_entry = {
        "user_id": user.id,
        "full_name": user.full_name,
        "username": username,
        "team_id": team_id,
        "team_name": team["name"]
    }
    data["pending"].append(pending_entry)
    save_data(data)

    # إرسال إشعار للأدمن
    keyboard = [
        [
            InlineKeyboardButton("✅ قبول", callback_data=f"approve_{user.id}"),
            InlineKeyboardButton("❌ رفض", callback_data=f"reject_{user.id}")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            f"🔔 طلب انضمام جديد!\n\n"
            f"👤 الاسم: {user.full_name}\n"
            f"📱 اليوزر: {username}\n"
            f"👥 الفريق: {team['name']}\n"
            f"🆔 ID: {user.id}"
        ),
        reply_markup=reply_markup
    )

    await update.message.reply_text(
        "✅ تم إرسال طلبك!\n\nهيتم مراجعته من الأدمن وهيوصلك رد قريباً 🙏"
    )
    return ConversationHandler.END

# ========== قبول الطلب ==========
async def approve_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("❌ مش مسموحلك!", show_alert=True)
        return

    user_id = int(query.data.replace("approve_", ""))
    data = load_data()

    pending = None
    for p in data["pending"]:
        if p["user_id"] == user_id:
            pending = p
            break

    if not pending:
        await query.edit_message_text("⚠️ الطلب مش موجود أو اتعالج قبل كده.")
        return

    # إضافة للفريق
    data["teams"][pending["team_id"]]["members"].append({
        "user_id": pending["user_id"],
        "full_name": pending["full_name"],
        "username": pending["username"]
    })
    data["pending"].remove(pending)
    save_data(data)

    await query.edit_message_text(
        f"✅ تم قبول {pending['full_name']} في {pending['team_name']}"
    )

    # إشعار المستخدم
    try:
        await context.bot.send_message(
            chat_id=user_id,
            text=(
                f"🎉 مبروك! تم قبولك في {pending['team_name']}\n\n"
                f"أهلاً بيك في الفريق! 💪"
            )
        )
    except:
        pass

# ========== رفض الطلب ==========
async def reject_member(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("❌ مش مسموحلك!", show_alert=True)
        return

    user_id = int(query.data.replace("reject_", ""))
    data = load_data()

    pending = None
    for p in data["pending"]:
        if p["user_id"] == user_id:
            pending = p
            break

    if not pending:
        await query.edit_message_text("⚠️ الطلب مش موجود أو اتعالج قبل كده.")
        return

    data["pending"].remove(pending)
    save_data(data)

    await query.edit_message_text(
        f"❌ تم رفض {pending['full_name']} من {pending['team_name']}"
    )

    try:
        await context.bot.send_message(
            chat_id=user_id,
            text="😔 للأسف تم رفض طلبك.\n\nتقدر تتواصل مع الأدمن لمعرفة السبب."
        )
    except:
        pass

# ========== لوحة تحكم الأدمن ==========
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ مش مسموحلك!")
        return

    keyboard = [
        [InlineKeyboardButton("👥 عرض الأعضاء", callback_data="admin_members")],
        [
            InlineKeyboardButton("🟢 فتح فريق", callback_data="admin_open"),
            InlineKeyboardButton("🔴 قفل فريق", callback_data="admin_close")
        ],
        [InlineKeyboardButton("🗑️ حذف عضو", callback_data="admin_remove")],
        [InlineKeyboardButton("⏳ الطلبات المعلقة", callback_data="admin_pending")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("🎛️ لوحة التحكم:", reply_markup=reply_markup)

# ========== عرض الأعضاء ==========
async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("❌ مش مسموحلك!", show_alert=True)
        return

    data = load_data()
    action = query.data

    # ===== عرض الأعضاء =====
    if action == "admin_members":
        text = "👥 **قائمة الأعضاء:**\n\n"
        for team_id, team in data["teams"].items():
            status = "🟢" if team["open"] else "🔴"
            text += f"{status} **{team['name']}** ({len(team['members'])} عضو):\n"
            if team["members"]:
                for m in team["members"]:
                    text += f"  • {m['full_name']} - {m['username']}\n"
            else:
                text += "  (لا يوجد أعضاء)\n"
            text += "\n"
        keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    # ===== فتح فريق =====
    elif action == "admin_open":
        keyboard = []
        for team_id, team in data["teams"].items():
            if not team["open"]:
                keyboard.append([InlineKeyboardButton(team["name"], callback_data=f"open_{team_id}")])
        if not keyboard:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("✅ كل الفرق مفتوحة بالفعل!", reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
            await query.edit_message_text("اختار الفريق اللي عايز تفتحه:", reply_markup=InlineKeyboardMarkup(keyboard))

    # ===== قفل فريق =====
    elif action == "admin_close":
        keyboard = []
        for team_id, team in data["teams"].items():
            if team["open"]:
                keyboard.append([InlineKeyboardButton(team["name"], callback_data=f"close_{team_id}")])
        if not keyboard:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("🔴 كل الفرق مغلقة بالفعل!", reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
            await query.edit_message_text("اختار الفريق اللي عايز تقفله:", reply_markup=InlineKeyboardMarkup(keyboard))

    # ===== فتح فريق معين =====
    elif action.startswith("open_"):
        team_id = action.replace("open_", "")
        if team_id in data["teams"]:
            data["teams"][team_id]["open"] = True
            save_data(data)
            await query.edit_message_text(f"✅ تم فتح {data['teams'][team_id]['name']} بنجاح!")

    # ===== قفل فريق معين =====
    elif action.startswith("close_"):
        team_id = action.replace("close_", "")
        if team_id in data["teams"]:
            data["teams"][team_id]["open"] = False
            save_data(data)
            await query.edit_message_text(f"🔴 تم قفل {data['teams'][team_id]['name']} بنجاح!")

    # ===== حذف عضو =====
    elif action == "admin_remove":
        keyboard = []
        for team_id, team in data["teams"].items():
            for member in team["members"]:
                keyboard.append([InlineKeyboardButton(
                    f"{member['full_name']} ({team['name']})",
                    callback_data=f"remove_{team_id}_{member['user_id']}"
                )])
        if not keyboard:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("لا يوجد أعضاء لحذفهم!", reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
            await query.edit_message_text("اختار العضو اللي عايز تحذفه:", reply_markup=InlineKeyboardMarkup(keyboard))

    # ===== تأكيد حذف عضو =====
    elif action.startswith("remove_"):
        parts = action.split("_")
        team_id = parts[1]
        user_id = int(parts[2])
        data["teams"][team_id]["members"] = [
            m for m in data["teams"][team_id]["members"] if m["user_id"] != user_id
        ]
        save_data(data)
        await query.edit_message_text("✅ تم حذف العضو بنجاح!")

    # ===== الطلبات المعلقة =====
    elif action == "admin_pending":
        if not data["pending"]:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("لا يوجد طلبات معلقة ✅", reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            text = "⏳ **الطلبات المعلقة:**\n\n"
            keyboard = []
            for p in data["pending"]:
                text += f"• {p['full_name']} - {p['username']} ({p['team_name']})\n"
                keyboard.append([
                    InlineKeyboardButton(f"✅ قبول {p['full_name']}", callback_data=f"approve_{p['user_id']}"),
                    InlineKeyboardButton("❌ رفض", callback_data=f"reject_{p['user_id']}")
                ])
            keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
            await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")

    # ===== رجوع =====
    elif action == "admin_back":
        keyboard = [
            [InlineKeyboardButton("👥 عرض الأعضاء", callback_data="admin_members")],
            [
                InlineKeyboardButton("🟢 فتح فريق", callback_data="admin_open"),
                InlineKeyboardButton("🔴 قفل فريق", callback_data="admin_close")
            ],
            [InlineKeyboardButton("🗑️ حذف عضو", callback_data="admin_remove")],
            [InlineKeyboardButton("⏳ الطلبات المعلقة", callback_data="admin_pending")]
        ]
        await query.edit_message_text("🎛️ لوحة التحكم:", reply_markup=InlineKeyboardMarkup(keyboard))

# ========== تشغيل البوت ==========
def main():
    logging.basicConfig(level=logging.INFO)
    app = Application.builder().token(TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            CHOOSE_TEAM: [CallbackQueryHandler(choose_team, pattern="^join_")],
            SEND_USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_username)],
        },
        fallbacks=[CommandHandler("start", start)],
    )

    app.add_handler(conv_handler)
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CallbackQueryHandler(approve_member, pattern="^approve_"))
    app.add_handler(CallbackQueryHandler(reject_member, pattern="^reject_"))
    app.add_handler(CallbackQueryHandler(admin_callback, pattern="^admin_|^open_|^close_|^remove_"))

    print("✅ البوت شغال!")
    app.run_polling()

if __name__ == "__main__":
    main()
