"""
بوت حماية الجروبات
=============================================================
الأوامر (لازم ترد "reply" على رسالة الشخص المستهدف، وتكتب واحدة من الكلمات دي):

  كتم        → يتقيد من الكلام في الجروب ده بس (أي رسالة منه تتمسح تلقائي)
  الغاء كتم   → يترفع عنه الكتم في الجروب ده
  كتم عام    → يتقيد من الكلام في كل الجروبات اللي البوت أدمن فيها
  الغاء كتم عام → يترفع عنه الكتم في كل الجروبات
  طرد        → يتطرد من الجروب ده بس (يقدر يرجع يدخل تاني)
  طرد عام    → يتطرد من كل الجروبات اللي البوت أدمن فيها
  حظر        → يتحظر نهائيًا من كل الجروبات (ميقدرش يرجع يدخل تاني إلا لو اتفك حظره)
  فك حظر     → يترفع عنه الحظر من كل الجروبات

الشروط:
- الأوامر دي تشتغل بس من حد أدمن في الجروب، أو من قايمة المطورين (DEVELOPERS) تحت
- البوت لازم يكون أدمن في الجروب وعنده صلاحية "حظر/تقييد الأعضاء"
- "كتم عام" و"طرد عام" و"حظر" بيتطبقوا بس على الجروبات اللي البوت فعلاً أدمن فيها

الإعداد:
1. pip install python-telegram-bot
2. عبّي BOT_TOKEN و DEVELOPERS تحت
3. ضيف البوت أدمن (بصلاحية حظر/تقييد الأعضاء) في كل الجروبات المطلوبة
4. شغّل: python protection_bot.py
"""

import logging
from telegram import Update, ChatPermissions
from telegram.constants import ChatMemberStatus
from telegram.ext import (
    Application, MessageHandler, ChatMemberHandler,
    CommandHandler, ContextTypes, filters
)
from protection_db import (
    init_db, add_known_group, remove_known_group, get_all_known_groups,
    mute_user, unmute_user, is_muted,
    ban_user_global, unban_user_global, is_banned,
    set_primary_developer, add_secondary_developer, remove_developer,
    clear_secondary_developers, get_primary_developer, is_developer,
    is_primary_developer, get_all_developers,
    set_setting, get_setting, add_canned_reply, delete_canned_reply,
    get_canned_reply, get_all_canned_replies, get_stats
)

logging.basicConfig(level=logging.INFO)

# ================= إعدادات =================
BOT_TOKEN = "8873669528:AAHIJLMp9pVxOYv0reWkjZFfp53VY9WC6dk"
INITIAL_PRIMARY_DEVELOPER = 5611940857  # آيدي المطور الأساسي (انت) - بيتحط في قاعدة البيانات أول مرة بس
# =============================================

# الكلمات اللي بتشغل كل أمر (تقدر تضيف مرادفات هنا لو عايز)
TRIGGERS = {
    "mute": ["كتم"],
    "unmute": ["الغاء كتم", "إلغاء كتم"],
    "mute_all": ["كتم عام"],
    "unmute_all": ["الغاء كتم عام", "إلغاء كتم عام"],
    "kick": ["طرد"],
    "kick_all": ["طرد عام"],
    "ban": ["حظر"],
    "unban": ["فك حظر"],
}


def find_action(text: str):
    text = text.strip()
    for action, words in TRIGGERS.items():
        if text in words:
            return action
    return None


async def is_authorized(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user_id = update.effective_user.id
    if is_developer(user_id):
        return True
    try:
        member = await context.bot.get_chat_member(update.effective_chat.id, user_id)
        return member.status in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
    except Exception:
        return False


def is_bot_enabled() -> bool:
    return get_setting("bot_enabled", "1") == "1"


# ---------------- تتبع الجروبات (لما البوت يتضاف أدمن) ----------------
async def track_chat_member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    result = update.my_chat_member
    chat = result.chat
    new_status = result.new_chat_member.status
    old_status = result.old_chat_member.status

    if new_status in (ChatMemberStatus.ADMINISTRATOR,):
        add_known_group(chat.id, chat.title)
        logging.info(f"تمت إضافة الجروب: {chat.title} ({chat.id})")

        # لو دي أول مرة (مكانش عضو خالص قبل كده)، ابعت كليشيه الترحيب
        if old_status not in (ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.MEMBER):
            welcome = get_setting("group_welcome_message")
            if welcome:
                try:
                    await context.bot.send_message(chat.id, welcome)
                except Exception:
                    pass

    elif new_status in (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED, ChatMemberStatus.MEMBER):
        remove_known_group(chat.id)


# ---------------- فلترة الرسايل (حذف رسايل المكتومين + طرد المحظورين) ----------------
async def filter_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return

    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # لو البوت متعطل بالكامل، منفذش أي حاجة إلا لو المطور الأساسي هو اللي كاتب
    if not is_bot_enabled() and not is_primary_developer(user_id):
        return

    # لو الشخص محظور عالميًا وحاول يبعت رسالة (يعني رجع دخل الجروب بأي شكل)، اطرده فورًا
    if is_banned(user_id):
        try:
            await context.bot.ban_chat_member(chat_id, user_id)
            await update.message.delete()
        except Exception as e:
            logging.warning(f"فشل طرد محظور: {e}")
        return

    # لو الشخص متكتم (عام أو في الجروب ده)، امسح رسالته
    if is_muted(user_id, chat_id):
        try:
            await update.message.delete()
        except Exception as e:
            logging.warning(f"فشل مسح رسالة مكتوم: {e}")
        return

    # لو الرسالة أمر إداري (رد + كلمة مفتاحية)
    if update.message.reply_to_message and update.message.text:
        action = find_action(update.message.text)
        if action:
            await handle_admin_command(update, context, action)
            return

    # لو مفيش أمر، شوف لو في رد جاهز مطابق للنص
    if update.message.text:
        reply = get_canned_reply(update.message.text.strip())
        if reply:
            await update.message.reply_text(reply)


NO_PERMISSION_TEXT = ChatPermissions(
    can_send_messages=False,
    can_send_audios=False,
    can_send_documents=False,
    can_send_photos=False,
    can_send_videos=False,
    can_send_video_notes=False,
    can_send_voice_notes=False,
    can_send_polls=False,
    can_send_other_messages=False,
)


async def handle_admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE, action: str):
    if not await is_authorized(update, context):
        return  # الشخص اللي كتب الأمر مش أدمن ولا مطور - يتجاهل بصمت

    target = update.message.reply_to_message.from_user
    chat_id = update.effective_chat.id
    target_id = target.id

    try:
        if action == "mute":
            await context.bot.restrict_chat_member(chat_id, target_id, permissions=NO_PERMISSION_TEXT)
            mute_user(target_id, group_id=chat_id)
            await update.message.reply_text(f"🔇 تم كتم {target.first_name} في الجروب ده.")

        elif action == "unmute":
            await context.bot.restrict_chat_member(
                chat_id, target_id,
                permissions=ChatPermissions(can_send_messages=True)
            )
            unmute_user(target_id, group_id=chat_id)
            await update.message.reply_text(f"🔊 تم رفع الكتم عن {target.first_name} في الجروب ده.")

        elif action == "mute_all":
            mute_user(target_id, group_id=None)
            for gid in get_all_known_groups():
                try:
                    await context.bot.restrict_chat_member(gid, target_id, permissions=NO_PERMISSION_TEXT)
                except Exception:
                    pass
            await update.message.reply_text(f"🔇 تم كتم {target.first_name} في كل الجروبات.")

        elif action == "unmute_all":
            unmute_user(target_id, group_id=None)
            for gid in get_all_known_groups():
                try:
                    await context.bot.restrict_chat_member(
                        gid, target_id, permissions=ChatPermissions(can_send_messages=True)
                    )
                except Exception:
                    pass
            await update.message.reply_text(f"🔊 تم رفع الكتم عن {target.first_name} في كل الجروبات.")

        elif action == "kick":
            await context.bot.ban_chat_member(chat_id, target_id)
            await context.bot.unban_chat_member(chat_id, target_id)  # عشان يقدر يرجع يدخل تاني
            await update.message.reply_text(f"👢 تم طرد {target.first_name} من الجروب ده.")

        elif action == "kick_all":
            count = 0
            for gid in get_all_known_groups():
                try:
                    await context.bot.ban_chat_member(gid, target_id)
                    await context.bot.unban_chat_member(gid, target_id)
                    count += 1
                except Exception:
                    pass
            await update.message.reply_text(f"👢 تم طرد {target.first_name} من {count} جروب.")

        elif action == "ban":
            ban_user_global(target_id)
            count = 0
            for gid in get_all_known_groups():
                try:
                    await context.bot.ban_chat_member(gid, target_id)
                    count += 1
                except Exception:
                    pass
            await update.message.reply_text(f"⛔ تم حظر {target.first_name} من {count} جروب نهائيًا.")

        elif action == "unban":
            unban_user_global(target_id)
            count = 0
            for gid in get_all_known_groups():
                try:
                    await context.bot.unban_chat_member(gid, target_id)
                    count += 1
                except Exception:
                    pass
            await update.message.reply_text(f"✅ تم فك الحظر عن {target.first_name} من {count} جروب.")

    except Exception as e:
        await update.message.reply_text(f"⚠️ حصل خطأ: {e}\n(تأكد إن البوت أدمن وعنده صلاحية تقييد الأعضاء)")


# ---------------- إدارة المطورين ----------------
async def add_dev(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/adddev <user_id> - بس المطور الأساسي يقدر يستخدمه"""
    if not is_primary_developer(update.effective_user.id):
        return
    try:
        target_id = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("الصيغة: /adddev رقم_اليوزر")
        return
    add_secondary_developer(target_id)
    await update.message.reply_text(f"✅ تم تعيين {target_id} كمطور ثانوي.")


async def del_dev(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/deldev <user_id> - بس المطور الأساسي"""
    if not is_primary_developer(update.effective_user.id):
        return
    try:
        target_id = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("الصيغة: /deldev رقم_اليوزر")
        return
    remove_developer(target_id)
    await update.message.reply_text(f"🗑️ تم حذف {target_id} من المطورين.")


async def clear_secondary_devs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/clearsecondarydevs - يمسح كل المطورين الثانويين دفعة واحدة"""
    if not is_primary_developer(update.effective_user.id):
        return
    clear_secondary_developers()
    await update.message.reply_text("🗑️ تم مسح كل المطورين الثانويين.")


async def transfer_primary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/setprimarydev <user_id> - تغيير المطور الأساسي (بس الأساسي الحالي يقدر ينقلها)"""
    if not is_primary_developer(update.effective_user.id):
        return
    try:
        target_id = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("الصيغة: /setprimarydev رقم_اليوزر")
        return
    set_primary_developer(target_id)
    await update.message.reply_text(f"✅ تم نقل صلاحية المطور الأساسي لـ {target_id}.")


async def list_devs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/devs - يعرض قايمة المطورين لأي أدمن أو مطور"""
    if not await is_authorized(update, context):
        return
    rows = get_all_developers()
    if not rows:
        await update.message.reply_text("مفيش مطورين مسجلين لسه.")
        return
    text = "\n".join([f"• {uid} ({'أساسي' if lvl == 'primary' else 'ثانوي'})" for uid, lvl in rows])
    await update.message.reply_text(f"👨‍💻 المطورين:\n\n{text}")


# ---------------- تفعيل/تعطيل البوت ----------------
async def disable_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_primary_developer(update.effective_user.id):
        return
    set_setting("bot_enabled", "0")
    await update.message.reply_text("🔴 تم تعطيل البوت الخدمي. مش هيستجيب لحد إلا المطور الأساسي.")


async def enable_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_primary_developer(update.effective_user.id):
        return
    set_setting("bot_enabled", "1")
    await update.message.reply_text("🟢 تم تفعيل البوت الخدمي تاني.")


# ---------------- بيانات المطور ----------------
async def set_dev_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/setdevname <الاسم> - بس المطورين"""
    if not is_developer(update.effective_user.id):
        return
    name = update.message.text.replace("/setdevname", "", 1).strip()
    if not name:
        await update.message.reply_text("الصيغة: /setdevname اسمك")
        return
    set_setting("dev_name", name)
    await update.message.reply_text("✅ تم حفظ اسم المطور.")


async def set_dev_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/setdevchannel <الرابط> - بس المطورين"""
    if not is_developer(update.effective_user.id):
        return
    link = update.message.text.replace("/setdevchannel", "", 1).strip()
    if not link:
        await update.message.reply_text("الصيغة: /setdevchannel رابط_القناة")
        return
    set_setting("dev_channel", link)
    await update.message.reply_text("✅ تم حفظ رابط القناة.")


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/about - يعرض بيانات المطور لأي حد في أي جروب"""
    name = get_setting("dev_name", "غير محدد")
    channel = get_setting("dev_channel", "غير محدد")
    await update.message.reply_text(f"🤖 بوت الحماية\n\n👨‍💻 المطور: {name}\n📢 القناة: {channel}")


# ---------------- الترحيب عند دخول جروب جديد ----------------
async def set_group_welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/setgroupwelcome <النص> - رسالة تتبعت لما البوت ينضاف كأدمن في جروب جديد"""
    if not is_developer(update.effective_user.id):
        return
    text = update.message.text.replace("/setgroupwelcome", "", 1).strip()
    if not text:
        await update.message.reply_text("الصيغة: /setgroupwelcome النص")
        return
    set_setting("group_welcome_message", text)
    await update.message.reply_text("✅ تم حفظ رسالة الترحيب.")


# ---------------- الردود الجاهزة ----------------
async def add_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/addreply كلمة | الرد - بس المطورين"""
    if not is_developer(update.effective_user.id):
        return
    text = update.message.text.replace("/addreply", "", 1).strip()
    if "|" not in text:
        await update.message.reply_text("الصيغة: /addreply الكلمة | الرد")
        return
    keyword, response = [p.strip() for p in text.split("|", 1)]
    add_canned_reply(keyword, response)
    await update.message.reply_text(f"✅ تم حفظ رد جاهز للكلمة: {keyword}")


async def del_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/delreply كلمة - بس المطورين"""
    if not is_developer(update.effective_user.id):
        return
    keyword = update.message.text.replace("/delreply", "", 1).strip()
    delete_canned_reply(keyword)
    await update.message.reply_text(f"🗑️ تم حذف الرد الجاهز: {keyword}")


async def list_replies(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_authorized(update, context):
        return
    rows = get_all_canned_replies()
    if not rows:
        await update.message.reply_text("مفيش ردود جاهزة لسه.")
        return
    text = "\n".join([f"• {k} → {v}" for k, v in rows])
    await update.message.reply_text(f"📋 الردود الجاهزة:\n\n{text}")


# ---------------- الإحصائيات ----------------
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await is_authorized(update, context):
        return
    data = get_stats()
    await update.message.reply_text(
        f"📊 الإحصائيات:\n\n"
        f"👥 عدد الجروبات: {data['groups']}\n"
        f"🔇 عدد المكتومين: {data['muted']}\n"
        f"⛔ عدد المحظورين: {data['banned']}"
    )


# ---------------- نسخة احتياطية ----------------
async def backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/backup - بس المطور الأساسي"""
    if not is_primary_developer(update.effective_user.id):
        return
    from protection_db import DB_PATH
    await update.message.reply_document(document=open(DB_PATH, "rb"), filename="protection_backup.db")


def main():
    init_db()

    # أول ما البوت يشتغل، لو مفيش مطور أساسي مسجل، سجل اللي في الإعدادات
    if get_primary_developer() is None:
        set_primary_developer(INITIAL_PRIMARY_DEVELOPER)

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(ChatMemberHandler(track_chat_member_update, ChatMemberHandler.MY_CHAT_MEMBER))

    # إدارة المطورين
    app.add_handler(CommandHandler("adddev", add_dev))
    app.add_handler(CommandHandler("deldev", del_dev))
    app.add_handler(CommandHandler("clearsecondarydevs", clear_secondary_devs))
    app.add_handler(CommandHandler("setprimarydev", transfer_primary))
    app.add_handler(CommandHandler("devs", list_devs))

    # تفعيل/تعطيل البوت
    app.add_handler(CommandHandler("disablebot", disable_bot))
    app.add_handler(CommandHandler("enablebot", enable_bot))

    # بيانات المطور
    app.add_handler(CommandHandler("setdevname", set_dev_name))
    app.add_handler(CommandHandler("setdevchannel", set_dev_channel))
    app.add_handler(CommandHandler("about", about))

    # الترحيب والردود الجاهزة
    app.add_handler(CommandHandler("setgroupwelcome", set_group_welcome))
    app.add_handler(CommandHandler("addreply", add_reply))
    app.add_handler(CommandHandler("delreply", del_reply))
    app.add_handler(CommandHandler("replies", list_replies))

    # الإحصائيات والباك أب
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("backup", backup))

    # فلترة الرسايل + أوامر الكتم/الطرد/الحظر + الردود الجاهزة
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.ALL, filter_messages))

    print("بوت الحماية شغال...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
