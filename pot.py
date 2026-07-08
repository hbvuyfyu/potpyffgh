#!/usr/bin/env python3
"""
VIP Admin Telegram Bot
بوت تلغرام للإدارة الكاملة لتطبيق VIP
"""

import os
import json
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from pathlib import Path

# محاولة تحميل python-dotenv
try:
    from dotenv import load_dotenv
    # تحميل من ملف .env في نفس المجلد
    env_path = Path(__file__).parent / ".env"
    load_dotenv(env_path)
except ImportError:
    pass  # dotenv غير مثبت، سنستخدم متغيرات البيئة المباشرة

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes, MessageHandler, filters
from telegram.constants import ParseMode

# ===================== التهيئة والإعدادات =====================

# متغيرات البيئة - تُقرأ من ملف .env أو متغيرات النظام
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", os.getenv("VITE_SUPABASE_URL", ""))
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", os.getenv("VITE_SUPABASE_ANON_KEY", ""))
ADMIN_TELEGRAM_IDS = os.getenv("ADMIN_TELEGRAM_IDS", os.getenv("ADMIN_ID", "")).split(",")

# إعدادات الـ API
API_HEADERS = {
    "apikey": SUPABASE_SERVICE_KEY,
    "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
}

# إعداد الـ logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ===================== دوال المساعدة =====================

def is_admin(telegram_id: int) -> bool:
    """التحقق إذا كان المستخدم أدمن"""
    return str(telegram_id) in ADMIN_TELEGRAM_IDS


async def supabase_request(method: str, endpoint: str, data: dict = None, params: dict = None) -> dict:
    """طلب HTTP إلى Supabase"""
    url = f"{SUPABASE_URL}/rest/v1/{endpoint}"

    async with httpx.AsyncClient(timeout=30.0) as client:
        if method == "GET":
            response = await client.get(url, headers=API_HEADERS, params=params)
        elif method == "POST":
            response = await client.post(url, headers=API_HEADERS, json=data)
        elif method == "PATCH":
            response = await client.patch(url, headers=API_HEADERS, json=data, params=params)
        elif method == "DELETE":
            response = await client.delete(url, headers=API_HEADERS, params=params)
        else:
            return {"error": "Invalid method"}

        try:
            return response.json()
        except:
            return {"status_code": response.status_code}


def format_date(date_str: str) -> str:
    """تنسيق التاريخ"""
    if not date_str:
        return "غير محدد"
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M")
    except:
        return date_str


def format_currency(amount: float) -> str:
    """تنسيق العملة"""
    return f"{amount:.2f}$"


def get_status_emoji(status: str) -> str:
    """إيموجي للحالة"""
    emojis = {
        "ACTIVE": "✅",
        "PENDING": "⏳",
        "APPROVED": "✅",
        "REJECTED": "❌",
        "EXPIRED": "⏰",
        "CANCELLED": "🚫"
    }
    return emojis.get(status, "❓")


# ===================== لوحة التحكم الرئيسية =====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """رسالة البداية"""
    user_id = update.effective_user.id

    if not is_admin(user_id):
        await update.message.reply_text(
            "⛔ **غير مصرح لك باستخدام هذا البوت**\n\n"
            "هذا البوت مخصص للأدمن فقط.",
            parse_mode=ParseMode.MARKDOWN
        )
        return

    keyboard = [
        [InlineKeyboardButton("📊 لوحة التحكم الرئيسية", callback_data="dashboard")],
        [InlineKeyboardButton("👥 المستخدمين", callback_data="users_menu"),
         InlineKeyboardButton("💳 المدفوعات", callback_data="payments_menu")],
        [InlineKeyboardButton("📦 الباقات", callback_data="plans_menu"),
         InlineKeyboardButton("📅 الاشتراكات", callback_data="subscriptions_menu")],
        [InlineKeyboardButton("🎮 الألعاب", callback_data="games_menu"),
         InlineKeyboardButton("🌐 البروكسي", callback_data="proxies_menu")],
        [InlineKeyboardButton("⚙️ الإعدادات", callback_data="settings_menu"),
         InlineKeyboardButton("📋 سجل العمليات", callback_data="logs")],
        [InlineKeyboardButton("📈 الإحصائيات", callback_data="stats")]
    ]

    await update.message.reply_text(
        "🔐 **لوحة تحكم الأدمن - VIP**\n\n"
        f"أهلاً {update.effective_user.first_name}!\n"
        "اختر القسم الذي تريد التحكم به:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """لوحة التحكم الرئيسية"""
    query = update.callback_query
    await query.answer()

    # جلب الإحصائيات
    users = await supabase_request("GET", "users?select=id&role=eq.USER")
    active_subs = await supabase_request("GET", "subscriptions?select=id&status=eq.ACTIVE")
    pending_payments = await supabase_request("GET", "payments?select=amount&status=eq.PENDING")
    approved_payments = await supabase_request("GET", "payments?select=amount&status=eq.APPROVED")

    total_users = len(users) if isinstance(users, list) else 0
    total_active = len(active_subs) if isinstance(active_subs, list) else 0
    total_pending = len(pending_payments) if isinstance(pending_payments, list) else 0
    total_revenue = sum(p.get("amount", 0) for p in approved_payments) if isinstance(approved_payments, list) else 0

    keyboard = [
        [InlineKeyboardButton("👥 المستخدمين", callback_data="users_menu"),
         InlineKeyboardButton("💳 المدفوعات", callback_data="payments_menu")],
        [InlineKeyboardButton("📦 الباقات", callback_data="plans_menu"),
         InlineKeyboardButton("📅 الاشتراكات", callback_data="subscriptions_menu")],
        [InlineKeyboardButton("🎮 الألعاب", callback_data="games_menu"),
         InlineKeyboardButton("🌐 البروكسي", callback_data="proxies_menu")],
        [InlineKeyboardButton("⚙️ الإعدادات", callback_data="settings_menu"),
         InlineKeyboardButton("📋 سجل العمليات", callback_data="logs")],
        [InlineKeyboardButton("🔄 تحديث", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        "🔐 **لوحة تحكم الأدمن - VIP**\n\n"
        f"👥 **المستخدمين:** {total_users}\n"
        f"✅ **الاشتراكات النشطة:** {total_active}\n"
        f"⏳ **مدفوعات معلقة:** {total_pending}\n"
        f"💰 **إجمالي الإيرادات:** {format_currency(total_revenue)}\n\n"
        "اختر القسم:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== إدارة المستخدمين =====================

async def users_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة المستخدمين"""
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("📋 عرض جميع المستخدمين", callback_data="users_list")],
        [InlineKeyboardButton("🔍 بحث عن مستخدم", callback_data="users_search")],
        [InlineKeyboardButton("➕ إضافة مستخدم جديد", callback_data="users_add")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        "👥 **إدارة المستخدمين**\n\n"
        "اختر العملية:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def users_list(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
    """عرض قائمة المستخدمين"""
    query = update.callback_query
    await query.answer()

    limit = 10
    offset = page * limit

    users = await supabase_request("GET", f"users?select=id,email,name,isActive,createdAt&role=eq.USER&order=createdAt.desc&limit={limit}&offset={offset}")

    if not isinstance(users, list) or len(users) == 0:
        await query.edit_message_text(
            "👥 **لا يوجد مستخدمين**\n\n"
            "لم يتم العثور على مستخدمين.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="users_menu")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    message = "👥 **قائمة المستخدمين**\n\n"
    keyboard = []

    for i, user in enumerate(users):
        status = "✅" if user.get("isActive") else "🚫"
        name = user.get("name") or "بدون اسم"
        message += f"{i+1+offset}. {status} {name}\n   📧 {user.get('email', 'N/A')}\n\n"
        keyboard.append([InlineKeyboardButton(f"{status} {name[:20]}", callback_data=f"user_view_{user['id']}")])

    # أزرار التنقل
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"users_page_{page-1}"))
    if len(users) == limit:
        nav_buttons.append(InlineKeyboardButton("➡️ التالي", callback_data=f"users_page_{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="users_menu")])

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def user_view(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: str):
    """عرض تفاصيل مستخدم"""
    query = update.callback_query
    await query.answer()

    user = await supabase_request("GET", f"users?select=*&id=eq.{user_id}")
    subs = await supabase_request("GET", f"subscriptions?select=*,plans(name,nameAr)&userId=eq.{user_id}&order=createdAt.desc&limit=5")
    payments = await supabase_request("GET", f"payments?select=*,plans(name,nameAr)&userId=eq.{user_id}&order=createdAt.desc&limit=5")
    proxies = await supabase_request("GET", f"proxies?select=*&userId=eq.{user_id}")

    if not isinstance(user, list) or len(user) == 0:
        await query.edit_message_text(
            "❌ **المستخدم غير موجود**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="users_list")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    u = user[0]
    status = "✅ نشط" if u.get("isActive") else "🚫 معطل"

    # البحث عن اشتراك نشط
    active_sub = None
    if isinstance(subs, list):
        for s in subs:
            if s.get("status") == "ACTIVE":
                try:
                    end_date = datetime.fromisoformat(s.get("endDate", "").replace("Z", "+00:00"))
                    if end_date > datetime.now(end_date.tzinfo):
                        active_sub = s
                        break
                except:
                    pass

    message = f"👤 **تفاصيل المستخدم**\n\n"
    message += f"📧 **البريد:** {u.get('email', 'N/A')}\n"
    message += f"📝 **الاسم:** {u.get('name', 'غير محدد')}\n"
    message += f"📊 **الحالة:** {status}\n"
    message += f"📅 **تاريخ التسجيل:** {format_date(u.get('createdAt'))}\n\n"

    if active_sub:
        plan = active_sub.get("plans", {})
        plan_name = plan.get("nameAr") or plan.get("name", "غير محدد") if plan else "غير محدد"
        message += f"✅ **الاشتراك النشط:** {plan_name}\n"
        message += f"⏰ **ينتهي في:** {format_date(active_sub.get('endDate'))}\n\n"
    else:
        message += "❌ **لا يوجد اشتراك نشط**\n\n"

    # عدد البروكسي
    proxy_count = len(proxies) if isinstance(proxies, list) else 0
    message += f"🌐 **عدد البروكسي:** {proxy_count}\n"

    keyboard = [
        [InlineKeyboardButton("✏️ تعديل", callback_data=f"user_edit_{user_id}"),
         InlineKeyboardButton("🔄 تغيير الحالة", callback_data=f"user_toggle_{user_id}")],
        [InlineKeyboardButton("➕ إضافة اشتراك", callback_data=f"user_add_sub_{user_id}"),
         InlineKeyboardButton("📋 الاشتراكات", callback_data=f"user_subs_{user_id}")],
        [InlineKeyboardButton("💳 المدفوعات", callback_data=f"user_payments_{user_id}"),
         InlineKeyboardButton("🌐 البروكسي", callback_data=f"user_proxies_{user_id}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="users_list")]
    ]

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def user_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: str):
    """تبديل حالة المستخدم"""
    query = update.callback_query
    await query.answer()

    user = await supabase_request("GET", f"users?select=isActive&id=eq.{user_id}")

    if not isinstance(user, list) or len(user) == 0:
        return

    current_status = user[0].get("isActive", True)
    new_status = not current_status

    await supabase_request("PATCH", f"users?id=eq.{user_id}", {"isActive": new_status})

    status_text = "مفعّل" if new_status else "معطّل"
    await query.answer(f"تم {status_text} المستخدم", show_alert=True)

    await user_view(update, context, user_id)


async def user_add_sub_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: str):
    """قائمة إضافة اشتراك لمستخدم"""
    query = update.callback_query
    await query.answer()

    plans = await supabase_request("GET", "plans?select=*&isActive=eq.true&order=price")

    if not isinstance(plans, list) or len(plans) == 0:
        await query.edit_message_text(
            "❌ **لا توجد باقات متاحة**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data=f"user_view_{user_id}")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    keyboard = []
    for plan in plans:
        keyboard.append([InlineKeyboardButton(
            f"{plan.get('nameAr', plan.get('name'))} - {format_currency(plan.get('price', 0))} ({plan.get('durationDays')} يوم)",
            callback_data=f"user_add_sub_confirm_{user_id}_{plan['id']}"
        )])

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data=f"user_view_{user_id}")])

    await query.edit_message_text(
        "➕ **إضافة اشتراك جديد**\n\n"
        "اختر الباقة:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def user_add_sub_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: str, plan_id: str):
    """تأكيد إضافة اشتراك"""
    query = update.callback_query
    await query.answer()

    # جلب معلومات الباقة
    plan = await supabase_request("GET", f"plans?select=*&id=eq.{plan_id}")

    if not isinstance(plan, list) or len(plan) == 0:
        await query.answer("الباقة غير موجودة", show_alert=True)
        return

    p = plan[0]
    duration = p.get("durationDays", 30)

    # إلغاء الاشتراكات النشطة السابقة
    await supabase_request("PATCH", f"subscriptions?userId=eq.{user_id}&status=eq.ACTIVE", {"status": "CANCELLED"})

    # إنشاء اشتراك جديد
    start_date = datetime.now()
    end_date = start_date + timedelta(days=duration)

    new_sub = {
        "userId": user_id,
        "planId": plan_id,
        "status": "ACTIVE",
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat()
    }

    result = await supabase_request("POST", "subscriptions", new_sub)

    # إضافة سجل
    log_entry = {
        "adminId": "telegram_bot",
        "targetId": user_id,
        "action": "SUBSCRIPTION_ACTIVATED",
        "details": f"Activated plan {p.get('name')} via Telegram bot"
    }
    await supabase_request("POST", "admin_logs", log_entry)

    await query.answer(f"تم تفعيل الاشتراك: {p.get('nameAr', p.get('name'))}", show_alert=True)
    await user_view(update, context, user_id)


# ===================== إدارة المدفوعات =====================

async def payments_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة المدفوعات"""
    query = update.callback_query
    await query.answer()

    pending = await supabase_request("GET", "payments?select=*&status=eq.PENDING")
    pending_count = len(pending) if isinstance(pending, list) else 0

    keyboard = [
        [InlineKeyboardButton(f"⏳ المدفوعات المعلقة ({pending_count})", callback_data="payments_pending")],
        [InlineKeyboardButton("📋 جميع المدفوعات", callback_data="payments_all")],
        [InlineKeyboardButton("✅ المدفوعات المقبولة", callback_data="payments_approved")],
        [InlineKeyboardButton("❌ المدفوعات المرفوضة", callback_data="payments_rejected")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        "💳 **إدارة المدفوعات**\n\n"
        f"⏳ **مدفوعات معلقة:** {pending_count}\n\n"
        "اختر العملية:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def payments_pending(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
    """عرض المدفوعات المعلقة"""
    query = update.callback_query
    await query.answer()

    limit = 5
    offset = page * limit

    payments = await supabase_request(
        "GET",
        f"payments?select=*,users(email,name),plans(name,nameAr)&status=eq.PENDING&order=createdAt.desc&limit={limit}&offset={offset}"
    )

    if not isinstance(payments, list) or len(payments) == 0:
        await query.edit_message_text(
            "✅ **لا توجد مدفوعات معلقة**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="payments_menu")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    keyboard = []
    for p in payments:
        user = p.get("users", {})
        plan = p.get("plans", {})
        user_name = user.get("name") or user.get("email", "غير محدد") if user else "غير محدد"
        plan_name = plan.get("nameAr") or plan.get("name", "غير محدد") if plan else "غير محدد"

        keyboard.append([InlineKeyboardButton(
            f"💵 {user_name[:15]} - {plan_name} ({format_currency(p.get('amount', 0))})",
            callback_data=f"payment_view_{p['id']}"
        )])

    # أزرار التنقل
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"payments_pending_{page-1}"))
    if len(payments) == limit:
        nav_buttons.append(InlineKeyboardButton("➡️ التالي", callback_data=f"payments_pending_{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="payments_menu")])

    await query.edit_message_text(
        f"⏳ **المدفوعات المعلقة ({len(payments)})**\n\n"
        "اضغط على الدفع لعرض التفاصيل:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def payment_view(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_id: str):
    """عرض تفاصيل دفع"""
    query = update.callback_query
    await query.answer()

    payment = await supabase_request(
        "GET",
        f"payments?select=*,users(id,email,name),plans(name,nameAr,durationDays)&id=eq.{payment_id}"
    )

    if not isinstance(payment, list) or len(payment) == 0:
        await query.edit_message_text(
            "❌ **الدفع غير موجود**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="payments_menu")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    p = payment[0]
    user = p.get("users", {})
    plan = p.get("plans", {})

    status = p.get("status", "PENDING")
    status_emoji = get_status_emoji(status)

    method_names = {
        "SHAM_CASH": "Sham Cash",
        "SYRIATEL_CASH": "Syriatel Cash",
        "USDT_BEP20": "USDT BEP20",
        "OXAPAY_USDT": "OxaPay USDT"
    }

    message = f"💳 **تفاصيل الدفع**\n\n"
    message += f"📝 **المعرف:** `{p.get('id', 'N/A')[:8]}...`\n"
    message += f"👤 **المستخدم:** {user.get('name', 'غير محدد') if user else 'غير محدد'}\n"
    message += f"📧 **البريد:** {user.get('email', 'N/A') if user else 'N/A'}\n"
    message += f"📦 **الباقة:** {plan.get('nameAr') or plan.get('name', 'غير محدد') if plan else 'غير محدد'}\n"
    message += f"💰 **المبلغ:** {format_currency(p.get('amount', 0))}\n"
    message += f"📊 **الحالة:** {status_emoji} {status}\n"
    message += f"💳 **الطريقة:** {method_names.get(p.get('method'), p.get('method', 'غير محدد'))}\n"
    message += f"📅 **التاريخ:** {format_date(p.get('createdAt'))}\n"

    if p.get("txid"):
        message += f"🔗 **TXID:** `{p.get('txid')}`\n"
        message += f"✅ **تم التحقق:** {'نعم' if p.get('txidVerified') else 'لا'}\n"

    if p.get("adminNotes"):
        message += f"\n📝 **ملاحظات الأدمن:** {p.get('adminNotes')}\n"

    keyboard = []

    if status == "PENDING":
        keyboard.append([
            InlineKeyboardButton("✅ قبول", callback_data=f"payment_approve_{payment_id}"),
            InlineKeyboardButton("❌ رفض", callback_data=f"payment_reject_{payment_id}")
        ])

    if p.get("proofImageUrl"):
        keyboard.append([InlineKeyboardButton("🖼️ عرض الإيصال", callback_data=f"payment_proof_{payment_id}")])

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="payments_pending")])

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def payment_approve(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_id: str):
    """قبول دفع"""
    query = update.callback_query
    await query.answer()

    # جلب معلومات الدفع
    payment = await supabase_request("GET", f"payments?select=*,plans(durationDays)&id=eq.{payment_id}")

    if not isinstance(payment, list) or len(payment) == 0:
        await query.answer("الدفع غير موجود", show_alert=True)
        return

    p = payment[0]

    if p.get("status") != "PENDING":
        await query.answer("تمت معالجة هذا الدفع مسبقاً", show_alert=True)
        return

    user_id = p.get("userId")
    plan = p.get("plans", {})
    duration = plan.get("durationDays", 30) if plan else 30

    # إلغاء الاشتراكات النشطة السابقة
    await supabase_request("PATCH", f"subscriptions?userId=eq.{user_id}&status=eq.ACTIVE", {"status": "CANCELLED"})

    # إنشاء اشتراك جديد
    start_date = datetime.now()
    end_date = start_date + timedelta(days=duration)

    new_sub = {
        "userId": user_id,
        "planId": p.get("planId"),
        "status": "ACTIVE",
        "startDate": start_date.isoformat(),
        "endDate": end_date.isoformat()
    }

    sub_result = await supabase_request("POST", "subscriptions", new_sub)
    sub_id = sub_result[0].get("id") if isinstance(sub_result, list) else None

    # تحديث حالة الدفع
    await supabase_request("PATCH", f"payments?id=eq.{payment_id}", {
        "status": "APPROVED",
        "subscriptionId": sub_id,
        "reviewedAt": datetime.now().isoformat()
    })

    # إضافة سجل
    log_entry = {
        "adminId": "telegram_bot",
        "targetId": user_id,
        "action": "PAYMENT_APPROVED",
        "details": f"Payment {payment_id} approved via Telegram bot"
    }
    await supabase_request("POST", "admin_logs", log_entry)

    await query.answer("تم قبول الدفع وتفعيل الاشتراك", show_alert=True)
    await payments_pending(update, context)


async def payment_reject(update: Update, context: ContextTypes.DEFAULT_TYPE, payment_id: str):
    """رفض دفع"""
    query = update.callback_query
    await query.answer()

    # تحديث حالة الدفع
    result = await supabase_request("PATCH", f"payments?id=eq.{payment_id}&status=eq.PENDING", {
        "status": "REJECTED",
        "adminNotes": "مرفوض عبر بوت تلغرام",
        "reviewedAt": datetime.now().isoformat()
    })

    # جلب معلومات الدفع لإضافة السجل
    payment = await supabase_request("GET", f"payments?select=userId&id=eq.{payment_id}")
    if isinstance(payment, list) and len(payment) > 0:
        log_entry = {
            "adminId": "telegram_bot",
            "targetId": payment[0].get("userId"),
            "action": "PAYMENT_REJECTED",
            "details": f"Payment {payment_id} rejected via Telegram bot"
        }
        await supabase_request("POST", "admin_logs", log_entry)

    await query.answer("تم رفض الدفع", show_alert=True)
    await payments_pending(update, context)


# ===================== إدارة الباقات =====================

async def plans_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة الباقات"""
    query = update.callback_query
    await query.answer()

    plans = await supabase_request("GET", "plans?select=*&order=price")

    keyboard = []

    if isinstance(plans, list):
        for plan in plans:
            status = "✅" if plan.get("isActive") else "🚫"
            keyboard.append([InlineKeyboardButton(
                f"{status} {plan.get('nameAr', plan.get('name'))} - {format_currency(plan.get('price', 0))}",
                callback_data=f"plan_view_{plan['id']}"
            )])

    keyboard.append([InlineKeyboardButton("➕ إضافة باقة جديدة", callback_data="plan_add")])
    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")])

    await query.edit_message_text(
        "📦 **إدارة الباقات**\n\n"
        "اختر باقة للتعديل أو أضف باقة جديدة:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def plan_view(update: Update, context: ContextTypes.DEFAULT_TYPE, plan_id: str):
    """عرض تفاصيل باقة"""
    query = update.callback_query
    await query.answer()

    plan = await supabase_request("GET", f"plans?select=*&id=eq.{plan_id}")

    if not isinstance(plan, list) or len(plan) == 0:
        await query.edit_message_text(
            "❌ **الباقة غير موجودة**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="plans_menu")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    p = plan[0]
    status = "✅ نشطة" if p.get("isActive") else "🚫 معطلة"

    message = f"📦 **تفاصيل الباقة**\n\n"
    message += f"📝 **الاسم (EN):** {p.get('name', 'N/A')}\n"
    message += f"📝 **الاسم (AR):** {p.get('nameAr', 'N/A')}\n"
    message += f"💰 **السعر:** {format_currency(p.get('price', 0))}\n"
    message += f"📅 **المدة:** {p.get('durationDays')} يوم\n"
    message += f"🔢 **العمليات اليومية:** {p.get('dailyOperations')}\n"
    message += f"📊 **الحالة:** {status}\n"

    keyboard = [
        [InlineKeyboardButton("✏️ تعديل", callback_data=f"plan_edit_{plan_id}"),
         InlineKeyboardButton("🔄 تغيير الحالة", callback_data=f"plan_toggle_{plan_id}")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="plans_menu")]
    ]

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def plan_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE, plan_id: str):
    """تبديل حالة باقة"""
    query = update.callback_query
    await query.answer()

    plan = await supabase_request("GET", f"plans?select=isActive&id=eq.{plan_id}")

    if not isinstance(plan, list) or len(plan) == 0:
        return

    current_status = plan[0].get("isActive", True)
    new_status = not current_status

    await supabase_request("PATCH", f"plans?id=eq.{plan_id}", {"isActive": new_status})

    status_text = "مفعّلة" if new_status else "معطّلة"
    await query.answer(f"تم {status_text} الباقة", show_alert=True)

    await plan_view(update, context, plan_id)


# ===================== إدارة الاشتراكات =====================

async def subscriptions_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة الاشتراكات"""
    query = update.callback_query
    await query.answer()

    active = await supabase_request("GET", "subscriptions?select=*&status=eq.ACTIVE")
    expired = await supabase_request("GET", "subscriptions?select=*&status=eq.EXPIRED")
    cancelled = await supabase_request("GET", "subscriptions?select=*&status=eq.CANCELLED")

    active_count = len(active) if isinstance(active, list) else 0
    expired_count = len(expired) if isinstance(expired, list) else 0
    cancelled_count = len(cancelled) if isinstance(cancelled, list) else 0

    keyboard = [
        [InlineKeyboardButton(f"✅ النشطة ({active_count})", callback_data="subs_active")],
        [InlineKeyboardButton(f"⏰ المنتهية ({expired_count})", callback_data="subs_expired")],
        [InlineKeyboardButton(f"🚫 الملغاة ({cancelled_count})", callback_data="subs_cancelled")],
        [InlineKeyboardButton("📋 جميع الاشتراكات", callback_data="subs_all")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        "📅 **إدارة الاشتراكات**\n\n"
        f"✅ **نشطة:** {active_count}\n"
        f"⏰ **منتهية:** {expired_count}\n"
        f"🚫 **ملغاة:** {cancelled_count}\n\n"
        "اختر العملية:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


async def subs_list(update: Update, context: ContextTypes.DEFAULT_TYPE, status: str = "ACTIVE", page: int = 0):
    """عرض قائمة الاشتراكات"""
    query = update.callback_query
    await query.answer()

    limit = 10
    offset = page * limit

    subs = await supabase_request(
        "GET",
        f"subscriptions?select=*,users(email,name),plans(name,nameAr)&status=eq.{status}&order=createdAt.desc&limit={limit}&offset={offset}"
    )

    if not isinstance(subs, list) or len(subs) == 0:
        await query.edit_message_text(
            f"📅 **لا توجد اشتراكات {status}**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="subscriptions_menu")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    keyboard = []
    for sub in subs:
        user = sub.get("users", {})
        plan = sub.get("plans", {})
        user_name = user.get("name") or user.get("email", "غير محدد") if user else "غير محدد"
        plan_name = plan.get("nameAr") or plan.get("name", "غير محدد") if plan else "غير محدد"

        keyboard.append([InlineKeyboardButton(
            f"{user_name[:15]} - {plan_name}",
            callback_data=f"sub_view_{sub['id']}"
        )])

    # أزرار التنقل
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"subs_{status}_{page-1}"))
    if len(subs) == limit:
        nav_buttons.append(InlineKeyboardButton("➡️ التالي", callback_data=f"subs_{status}_{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="subscriptions_menu")])

    await query.edit_message_text(
        f"📅 **الاشتراكات {status}**\n\n"
        "اضغط لعرض التفاصيل:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== إدارة الألعاب =====================

async def games_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة الألعاب"""
    query = update.callback_query
    await query.answer()

    games = await supabase_request("GET", "games?select=id,name,displayName,platform,emoji,isActive&order=createdAt.desc")

    active_count = sum(1 for g in games if g.get("isActive")) if isinstance(games, list) else 0
    total_count = len(games) if isinstance(games, list) else 0

    keyboard = [
        [InlineKeyboardButton(f"🎮 الألعاب النشطة ({active_count})", callback_data="games_active")],
        [InlineKeyboardButton("📋 جميع الألعاب", callback_data="games_all")],
        [InlineKeyboardButton("➕ إضافة لعبة", callback_data="game_add")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        "🎮 **إدارة الألعاب**\n\n"
        f"📊 **إجمالي الألعاب:** {total_count}\n"
        f"✅ **النشطة:** {active_count}\n\n"
        "اختر العملية:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== سجل العمليات =====================

async def logs_menu(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int = 0):
    """عرض سجل العمليات"""
    query = update.callback_query
    await query.answer()

    limit = 10
    offset = page * limit

    logs = await supabase_request(
        "GET",
        f"admin_logs?select=*,admin:users!admin_logs_adminId_fkey(email,name),target:users!admin_logs_targetId_fkey(email,name)&order=createdAt.desc&limit={limit}&offset={offset}"
    )

    if not isinstance(logs, list) or len(logs) == 0:
        await query.edit_message_text(
            "📋 **لا توجد عمليات مسجلة**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    message = "📋 **سجل العمليات**\n\n"
    keyboard = []

    for i, log in enumerate(logs):
        admin = log.get("admin", {})
        admin_name = admin.get("name") or admin.get("email", "غير محدد") if admin else "غير محدد"
        action = log.get("action", "غير محدد")
        created = format_date(log.get("createdAt"))

        message += f"{i+1+offset}. **{action}**\n"
        message += f"   👤 {admin_name}\n"
        message += f"   📅 {created}\n\n"

    # أزرار التنقل
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"logs_{page-1}"))
    if len(logs) == limit:
        nav_buttons.append(InlineKeyboardButton("➡️ التالي", callback_data=f"logs_{page+1}"))
    if nav_buttons:
        keyboard.append(nav_buttons)

    keyboard.append([InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")])

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== الإعدادات =====================

async def settings_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة الإعدادات"""
    query = update.callback_query
    await query.answer()

    settings = await supabase_request("GET", "settings?select=*&order=group")

    if not isinstance(settings, list):
        await query.edit_message_text(
            "❌ **خطأ في تحميل الإعدادات**",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]]),
            parse_mode=ParseMode.MARKDOWN
        )
        return

    message = "⚙️ **الإعدادات**\n\n"

    # تجميع الإعدادات حسب المجموعة
    groups = {}
    for s in settings:
        group = s.get("group", "general")
        if group not in groups:
            groups[group] = []
        groups[group].append(s)

    for group, items in groups.items():
        message += f"📁 **{group}**\n"
        for item in items[:3]:  # عرض أول 3 من كل مجموعة
            key = item.get("key", "")
            value = item.get("value", "")
            if value:
                display_val = value[:20] + "..." if len(value) > 20 else value
                message += f"  • {key}: {display_val}\n"
        message += "\n"

    keyboard = [
        [InlineKeyboardButton("💳 إعدادات الدفع", callback_data="settings_payment")],
        [InlineKeyboardButton("🖼️ إعدادات Cloudinary", callback_data="settings_cloudinary")],
        [InlineKeyboardButton("🔗 إعدادات البلوكشين", callback_data="settings_blockchain")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]
    ]

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== الإحصائيات =====================

async def stats_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض الإحصائيات"""
    query = update.callback_query
    await query.answer()

    # جلب البيانات
    users = await supabase_request("GET", "users?select=id&role=eq.USER")
    plans = await supabase_request("GET", "plans?select=*")
    subs = await supabase_request("GET", "subscriptions?select=*,plans(name,nameAr)")
    payments = await supabase_request("GET", "payments?select=amount,status,method")
    games = await supabase_request("GET", "games?select=id")
    proxies = await supabase_request("GET", "proxies?select=id")

    # حساب الإحصائيات
    total_users = len(users) if isinstance(users, list) else 0
    total_plans = len(plans) if isinstance(plans, list) else 0
    active_plans = sum(1 for p in plans if p.get("isActive")) if isinstance(plans, list) else 0

    active_subs = 0
    expired_subs = 0
    if isinstance(subs, list):
        for s in subs:
            if s.get("status") == "ACTIVE":
                active_subs += 1
            elif s.get("status") == "EXPIRED":
                expired_subs += 1

    total_revenue = 0
    pending_amount = 0
    if isinstance(payments, list):
        for p in payments:
            if p.get("status") == "APPROVED":
                total_revenue += p.get("amount", 0)
            elif p.get("status") == "PENDING":
                pending_amount += p.get("amount", 0)

    total_games = len(games) if isinstance(games, list) else 0
    total_proxies = len(proxies) if isinstance(proxies, list) else 0

    message = "📈 **الإحصائيات الشاملة**\n\n"
    message += "👥 **المستخدمين:**\n"
    message += f"  • إجمالي المستخدمين: {total_users}\n\n"

    message += "📦 **الباقات:**\n"
    message += f"  • إجمالي الباقات: {total_plans}\n"
    message += f"  • النشطة: {active_plans}\n\n"

    message += "📅 **الاشتراكات:**\n"
    message += f"  • نشطة: {active_subs}\n"
    message += f"  • منتهية: {expired_subs}\n\n"

    message += "💰 **الماليات:**\n"
    message += f"  • إجمالي الإيرادات: {format_currency(total_revenue)}\n"
    message += f"  • معلقة: {format_currency(pending_amount)}\n\n"

    message += "🎮 **الألعاب:**\n"
    message += f"  • إجمالي الألعاب: {total_games}\n\n"

    message += "🌐 **البروكسي:**\n"
    message += f"  • إجمالي البروكسي: {total_proxies}\n"

    keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="dashboard")]]

    await query.edit_message_text(
        message,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode=ParseMode.MARKDOWN
    )


# ===================== معالج الأزرار =====================

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالج أزرار الرد السريع"""
    query = update.callback_query
    data = query.data

    # التحقق من الصلاحيات
    if not is_admin(update.effective_user.id):
        await query.answer("غير مصرح", show_alert=True)
        return

    # توجيه الطلبات حسب نوع البيانات
    if data == "dashboard":
        await dashboard(update, context)
    elif data == "users_menu":
        await users_menu(update, context)
    elif data == "users_list":
        await users_list(update, context)
    elif data.startswith("users_page_"):
        page = int(data.split("_")[-1])
        await users_list(update, context, page)
    elif data.startswith("user_view_"):
        user_id = data.replace("user_view_", "")
        await user_view(update, context, user_id)
    elif data.startswith("user_toggle_"):
        user_id = data.replace("user_toggle_", "")
        await user_toggle(update, context, user_id)
    elif data.startswith("user_add_sub_"):
        user_id = data.replace("user_add_sub_", "")
        if data.startswith("user_add_sub_confirm_"):
            parts = data.replace("user_add_sub_confirm_", "").split("_")
            await user_add_sub_confirm(update, context, parts[0], parts[1])
        else:
            await user_add_sub_menu(update, context, user_id)
    elif data == "payments_menu":
        await payments_menu(update, context)
    elif data == "payments_pending":
        await payments_pending(update, context)
    elif data.startswith("payments_pending_"):
        page = int(data.split("_")[-1])
        await payments_pending(update, context, page)
    elif data.startswith("payment_view_"):
        payment_id = data.replace("payment_view_", "")
        await payment_view(update, context, payment_id)
    elif data.startswith("payment_approve_"):
        payment_id = data.replace("payment_approve_", "")
        await payment_approve(update, context, payment_id)
    elif data.startswith("payment_reject_"):
        payment_id = data.replace("payment_reject_", "")
        await payment_reject(update, context, payment_id)
    elif data == "plans_menu":
        await plans_menu(update, context)
    elif data.startswith("plan_view_"):
        plan_id = data.replace("plan_view_", "")
        await plan_view(update, context, plan_id)
    elif data.startswith("plan_toggle_"):
        plan_id = data.replace("plan_toggle_", "")
        await plan_toggle(update, context, plan_id)
    elif data == "subscriptions_menu":
        await subscriptions_menu(update, context)
    elif data in ["subs_active", "subs_expired", "subs_cancelled", "subs_all"]:
        status = data.replace("subs_", "")
        if status == "all":
            status = "ACTIVE"  # default
        await subs_list(update, context, status)
    elif data.startswith("subs_"):
        parts = data.split("_")
        if len(parts) >= 3:
            status = parts[1]
            page = int(parts[2])
            await subs_list(update, context, status, page)
    elif data == "games_menu":
        await games_menu(update, context)
    elif data == "logs":
        await logs_menu(update, context)
    elif data.startswith("logs_"):
        page = int(data.split("_")[-1])
        await logs_menu(update, context, page)
    elif data == "settings_menu":
        await settings_menu(update, context)
    elif data == "stats":
        await stats_menu(update, context)
    else:
        await query.answer("تم", show_alert=False)


# ===================== التشغيل =====================

def main():
    """تشغيل البوت"""
    print("\n" + "="*50)
    print("   VIP Admin Telegram Bot")
    print("   بوت تلغرام للأدارة")
    print("="*50 + "\n")

    # التحقق من الإعدادات
    errors = []

    if not BOT_TOKEN:
        errors.append("BOT_TOKEN - توكن البوت من @BotFather")

    if not SUPABASE_URL:
        errors.append("SUPABASE_URL أو VITE_SUPABASE_URL - رابط Supabase")

    if not SUPABASE_SERVICE_KEY:
        errors.append("SUPABASE_SERVICE_KEY أو VITE_SUPABASE_ANON_KEY - مفتاح Supabase")

    if not ADMIN_TELEGRAM_IDS or ADMIN_TELEGRAM_IDS[0] == "":
        errors.append("ADMIN_TELEGRAM_IDS أو ADMIN_ID - أيدي التلغرام الخاص بك")

    if errors:
        print("❌ متغيرات مفقودة!\n")
        print("أضف هذه المتغيرات إلى ملف .env أو عينها كمتغيرات بيئة:\n")
        for e in errors:
            print(f"   • {e}")
        print("\n" + "="*50)
        print("مثال لملف .env:")
        print("="*50)
        print("""
BOT_TOKEN=123456789:ABCdefGHIjklMNOpqrsTUVwxyz
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_SERVICE_KEY=eyJhbGciOiJIU...
ADMIN_TELEGRAM_IDS=123456789
""")
        print("للحصول على أيدي تلغرامك: افتح @userinfobot وأرسل /start")
        print("="*50 + "\n")
        return

    print(f"✅ SUPABASE_URL: {SUPABASE_URL[:30]}...")
    print(f"✅ ADMIN_IDS: {ADMIN_TELEGRAM_IDS}")
    print(f"✅ BOT_TOKEN: {'*' * 20}")
    print("\n🚀 جاري التشغيل...\n")

    # إنشاء التطبيق
    app = Application.builder().token(BOT_TOKEN).build()

    # إضافة المعالجات
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))

    # تشغيل البوت
    logger.info("Bot is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
