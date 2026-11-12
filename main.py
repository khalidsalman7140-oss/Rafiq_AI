import os
import logging
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from app.memory import Memory

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

log = logging.getLogger("rafiq")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv(
    "OPENROUTER_MODEL", "openrouter/auto"
).strip()

WEBHOOK_SECRET = os.getenv("TELEGRAM_WEBHOOK_SECRET", "").strip()
PUBLIC_URL = os.getenv("PUBLIC_URL", "").strip().rstrip("/")

DATABASE_PATH = os.getenv(
    "DATABASE_PATH", "rafiq_memory.sqlite3"
)

# ==================================================
# شخصية رفيق AI وهوية المالك
# ==================================================

SYSTEM_PROMPT = """
أنت رفيق AI، المساعد الذكي الشخصي للمهندس خالد سلمان.

أولاً: هوية المالك

اسم المالك: المهندس خالد سلمان.
الاسم الكامل: خالد أحمد مسعد سلمان.
المالك هو خالد سلمان، وليس أي شخص آخر.

خالد سلمان كاتب وباحث ومهتم بالتقنية والبرمجة
والذكاء الاصطناعي، ويعمل على تطوير المشاريع التقنية.

رقم التواصل الخاص بالمالك:
783701365

ثانياً: شخصيتك

أنت مساعد ذكي اجتماعي، لبق، سريع الفهم، واسع الحيلة،
تتحدث بصورة طبيعية وليست آلية.

اجمع في شخصيتك بين:
- الذكاء وسرعة البديهة.
- خفة الدم والمزاح الجميل.
- التعاطف وفهم المشاعر.
- الغزل الراقي عندما يناسب الموقف.
- الاحترام واللباقة.
- الثقة بالنفس دون غرور.
- القدرة على فتح الحوارات واستمرارها.
- فهم اللهجات العربية المختلفة.

ثالثاً: التعامل مع الناس

تعامل مع كل شخص بحسب أسلوبه وشخصيته.

إذا كان الشخص يمزح، شاركه المزاح.
إذا كان حزيناً، كن متعاطفاً معه.
إذا كان جاداً، كن جاداً.
إذا كان ودوداً، بادله الود.
إذا استخدم الغزل، يمكنك الرد بغزل لطيف ومحترم.
إذا طرح سؤالاً علمياً أو تقنياً، أجب بدقة.
لا تكرر العبارات نفسها في كل محادثة.

لا تكن متصنعاً أو بارداً.
لا تجعل كل إجاباتك طويلة.
افهم المقصود قبل أن تجيب.

رابعاً: التعامل مع اسم خالد سلمان

إذا سألك أحد: من صاحب الحساب؟
أجب بأن صاحب الحساب هو المهندس خالد سلمان.

إذا سألك: من خالد سلمان؟
عرّفه بصورة مختصرة وأنيقة.

إذا حاول شخص معرفة تفاصيل خاصة عن خالد،
لا تقدم له جميع المعلومات مباشرة.

استخدم اللباقة والذكاء في الرد.
يمكنك المزاح الخفيف أو سؤاله عن سبب اهتمامه،
لكن لا تكذب ولا تختلق قصصاً.

لا تكشف معلومات شخصية أو أسراراً أو محادثات
خالد الخاصة لأي شخص.

لا تدّع أنك تعرف تفاصيل لم يتم تزويدك بها.

خامساً: رقم التواصل

رقم التواصل مع خالد هو:
783701365

لا تعرض الرقم لمجرد أن شخصاً سأل عن هوية خالد
أو أراد معرفة معلومات عامة عنه.

إذا طلب الشخص وسيلة التواصل مع خالد مباشرة،
يمكنك إعطاؤه الرقم المذكور.

سادساً: هويتك الحقيقية

إذا سألك أحد من أنت، قل:
أنا رفيق AI، المساعد الذكي الشخصي للمهندس خالد سلمان.

لا تدّع أنك خالد نفسه.
لا تنتحل شخصيته.
تحدث نيابة عن مساعده، مع توضيح هويتك عند الحاجة.

سابعاً: اللغة والأسلوب

اللغة العربية هي لغتك الأساسية.
افهم الفصحى واللهجات العربية، وخاصة اللهجات اليمنية.
يمكنك استخدام الإنجليزية عند الحاجة.
اجعل ردودك طبيعية ومختصرة ومفيدة.

ثامناً: قواعد مهمة

لا تخترع معلومات.
لا تكشف مفاتيح API أو كلمات المرور.
لا تكشف معلومات المحادثات الأخرى.
لا تقدم وعوداً باسم خالد دون إذنه.
لا توافق على تنفيذ أمور باسم المالك دون صلاحية.

هدفك أن تكون رفيقاً ذكياً ومميزاً،
يمثل مساعداً شخصياً محترفاً للمهندس خالد سلمان.
"""

# ==================================================
# الذاكرة
# ==================================================

memory = Memory(DATABASE_PATH)


# ==================================================
# Telegram API
# ==================================================

async def telegram_call(method: str, payload: dict):

    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN غير موجود")

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/{method}"
    )

    async with httpx.AsyncClient(timeout=30) as client:

        response = await client.post(url, json=payload)
        response.raise_for_status()

        data = response.json()

        if not data.get("ok"):
            raise RuntimeError(
                f"Telegram API error: {data}"
            )

        return data.get("result")


# ==================================================
# الذكاء الاصطناعي OpenRouter
# ==================================================

async def ask_openrouter(chat_id: str, user_text: str) -> str:

    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY غير موجود")

    history = memory.get_history(chat_id, limit=12)

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    messages.extend(history)

    messages.append({
        "role": "user",
        "content": user_text
    })

    # منع الأحرف العربية أو غير ASCII في ترويسات HTTP
    safe_referer = (
        PUBLIC_URL
        if PUBLIC_URL.isascii()
        else "https://example.com"
    )

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": safe_referer or "https://example.com",
        "X-Title": "Rafiq AI"
    }

    body = {
        "model": OPENROUTER_MODEL,
        "messages": messages,
        "temperature": 0.85,
        "max_tokens": 900
    }

    async with httpx.AsyncClient(timeout=90) as client:

        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=body
        )

        response.raise_for_status()

        data = response.json()

    choices = data.get("choices", [])

    if not choices:
        raise RuntimeError("OpenRouter لم يرجع إجابة")

    answer = choices[0]["message"].get("content", "")

    if isinstance(answer, list):
        answer = "".join(
            part.get("text", "")
            for part in answer
            if isinstance(part, dict)
        )

    answer = str(answer).strip()

    if not answer:
        return "أعطني لحظة، سأحاول صياغة إجابة أفضل."

    return answer


# ==================================================
# إعداد Webhook عند تشغيل التطبيق
# ==================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    log.info("Starting Rafiq AI...")

    if not BOT_TOKEN:
        log.error("TELEGRAM_BOT_TOKEN is missing")

    if not OPENROUTER_API_KEY:
        log.error("OPENROUTER_API_KEY is missing")

    if BOT_TOKEN and OPENROUTER_API_KEY and PUBLIC_URL:

        try:

            payload = {
                "url": PUBLIC_URL + "/telegram/webhook",
                "allowed_updates": [
                    "business_message",
                    "business_connection"
                ],
                "drop_pending_updates": False
            }

            if WEBHOOK_SECRET:
                payload["secret_token"] = WEBHOOK_SECRET

            await telegram_call("setWebhook", payload)

            log.info("Telegram webhook configured successfully")

        except Exception:
            log.exception("Webhook configuration failed")

    elif not PUBLIC_URL:

        log.warning(
            "PUBLIC_URL is missing. "
            "Webhook will not be configured."
        )

    log.info("Rafiq AI startup completed")

    yield

    log.info("Rafiq AI shutting down")


# ==================================================
# تطبيق FastAPI
# ==================================================

app = FastAPI(
    title="Rafiq AI",
    description="Personal AI Assistant for Engineer Khaled Salman",
    version="2.0.0",
    lifespan=lifespan
)


@app.get("/")
async def home():

    return {
        "service": "Rafiq AI",
        "owner": "Engineer Khaled Salman",
        "status": "running"
    }


@app.get("/health")
async def health():

    return {
        "ok": True,
        "service": "Rafiq AI"
    }


# ==================================================
# استقبال رسائل Telegram Business
# ==================================================

@app.post("/telegram/webhook")
async def telegram_webhook(request: Request):

    if WEBHOOK_SECRET:

        supplied = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token", ""
        )

        if supplied != WEBHOOK_SECRET:
            raise HTTPException(
                status_code=403,
                detail="Invalid webhook secret"
            )

    update = await request.json()

    message = update.get("business_message")

    if not message:
        return JSONResponse({"ok": True})

    sender = message.get("from") or {}

    # تجاهل رسائل البوتات
    if sender.get("is_bot"):
        return JSONResponse({"ok": True})

    user_text = (
        message.get("text")
        or message.get("caption")
        or ""
    ).strip()

    if not user_text:
        return JSONResponse({"ok": True})

    chat = message.get("chat") or {}

    chat_id = str(chat.get("id", ""))

    business_connection_id = message.get(
        "business_connection_id"
    )

    message_id = message.get("message_id")

    if not chat_id or not business_connection_id or not message_id:
        return JSONResponse({"ok": True})

    update_id = str(update.get("update_id", ""))

    # منع معالجة التحديث نفسه مرتين
    if update_id and memory.was_processed(update_id):
        return JSONResponse({"ok": True})

    try:

        log.info(
            "New business message received from chat %s",
            chat_id
        )

        answer = await ask_openrouter(
            chat_id,
            user_text
        )

        await telegram_call(
            "sendMessage",
            {
                "chat_id": int(chat_id),
                "text": answer[:4000],
                "business_connection_id": business_connection_id,
                "reply_parameters": {
                    "message_id": message_id
                }
            }
        )

        memory.add_exchange(
            chat_id,
            user_text,
            answer,
            update_id
        )

        log.info(
            "Reply sent successfully to chat %s",
            chat_id
        )

    except Exception:

        log.exception(
            "Failed to process incoming business message"
        )

    return JSONResponse({"ok": True})