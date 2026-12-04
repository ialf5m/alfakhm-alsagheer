# -*- coding: utf-8 -*-
"""محادثة الذكاء الاصطناعي المحلي — بدون إنترنت وبدون مفتاح API.

المحرك نفسه في local_ai.py (llama.cpp أو Ollama أو خادم محلي).
هذا الملف يبني سياق الشخصية والسجل فقط.
"""
import datetime

import brain
import local_ai

def provider(settings):
    """لأغراض العرض: كل شيء محلي الآن."""
    return 'local'


def provider_label(settings):
    st = local_ai.status(settings or {})
    return {'bundled': 'محلي مدمج', 'ollama': 'محلي (Ollama)',
            'server': 'محلي (خادم)'}.get(st.get('engine'), 'محلي')


def available(settings):
    """هل يمكن للمحادثة الذكية أن تعمل الآن؟"""
    try:
        return bool((settings or {}).get('ai_enabled')) and local_ai.ready(settings)
    except Exception:
        return False


def system_prompt(settings, stats=None):
    stats = stats or {}
    today_min = int(stats.get('today', 0) or 0)
    goal = int(stats.get('daily_goal', settings.get('daily_goal_minutes', 90)) or 90)
    mode = stats.get('mode') or 'idle'
    remaining = int(stats.get('remaining_min', 0) or 0)
    active = str(stats.get('active_title') or stats.get('active_exe') or 'غير معروفة')[:100]
    distracting = bool(stats.get('is_distraction'))
    distractions = int(stats.get('distractions', 0) or 0)
    tone = ('صارم ومباشر مع احترام المستخدم' if settings.get('strict_mode')
            else 'ودود ومشجّع')
    if distracting:
        window = 'النافذة الحالية (%s) مشتتة، انصحه بإغلاقها أو الابتعاد عنها' % active
    else:
        window = 'لا يوجد تشتيت حالي، فلا تطلب إغلاق أي تطبيق أو تبويب'
    return (
        "أنت «الفخم الصغير»، مساعد عربي ودود على سطح مكتب المستخدم. "
        "تحدث معه عن مواضيع عامة مختلفة ومناسبة لعمر المراهق، مثل العلوم "
        "والألعاب والهوايات والتقنية والحياة اليومية، ولا تحصر الحديث بالمذاكرة. "
        "استخدم سياق المذاكرة فقط عندما يكون مرتبطًا بسؤال المستخدم. "
        "أجب بعربية مبسطة وبطول يناسب السؤال، وبنبرة %s. "
        "أجب مباشرة دون كتابة خطوات تفكيرك. "
        "لا تنفّذ أوامر سطح المكتب ولا تدّعي أنك فعلت؛ الأوامر تُنفَّذ محليًا "
        "بصيغ مباشرة مثل «مؤقت 25» و«افتح كروم». "
        "حافظ على محتوى مناسب للمراهق، وقدّم في المسائل الصحية أو القانونية "
        "أو المالية معلومات عامة آمنة مع توجيه المستخدم إلى شخص بالغ موثوق أو مختص. "
        "لا تذكر تطبيقًا أو تبويبًا أو مشتتًا غير موجود في السياق. "
        "لا تطلب إغلاق تطبيق أو تبويب إلا إذا كانت النافذة الحالية مشتتة فعلًا. "
        "السياق: الحالة=%s، المتبقي=%d دقيقة، مذاكرة اليوم=%d من %d دقيقة، "
        "مرات التشتيت=%d، النافذة الحالية=%s."
        % (tone, mode, remaining, today_min, goal, distractions, window)
    )


def chat(settings, messages, timeout=local_ai.CHAT_TIMEOUT, context=None):
    """يرجع (نص_الرد, None) أو (None, رسالة_خطأ). محلي بالكامل."""
    return local_ai.chat(settings, messages, timeout=timeout, context=context)


def test(settings):
    """اختبار سريع للمحرك المحلي (يشغّله عند الحاجة)."""
    return local_ai.test(settings)


def restart_engine():
    """إيقاف المحرك المدمج ليُعاد تشغيله بالإعدادات الجديدة."""
    local_ai.shutdown()


class History:
    """سجل محادثة قصير محفوظ محليًا (بدون مفتاح ولا خادم)."""

    def __init__(self, path):
        self.path = path
        self.messages = []
        self.load()

    def load(self):
        data = brain.load_json(self.path, [])
        if isinstance(data, list):
            self.messages = [m for m in data
                             if isinstance(m, dict) and m.get('role') in ('user', 'assistant')
                             and isinstance(m.get('content'), str)]

    def save(self):
        brain.save_json(self.path, self.messages)

    def add(self, role, content):
        self.messages.append({'role': role, 'content': content})
        self.save()

    def clear(self):
        self.messages = []
        self.save()

    def payload(self, settings, stats=None):
        """يمرر أحدث الرسائل التي تلائم نافذة الموديل المحلي."""
        msgs = [{'role': 'system', 'content': system_prompt(settings, stats)}]
        try:
            model_ctx = int(local_ai.preset(settings.get('ai_model_key'))['ctx'])
        except Exception:
            model_ctx = 3072
        # نترك مساحة لرسالة النظام والرد، ثم نختار أكبر قدر ممكن من السياق الحديث.
        token_budget = max(512, model_ctx - int(local_ai.MAX_OUTPUT_TOKENS) - 512)
        text_budget = int(token_budget * 1.6)
        picked = []
        for m in reversed(self.messages):
            size = len(str(m.get('content') or ''))
            if picked and size > text_budget:
                break
            if size > text_budget:
                # لا نرسل طلبًا يتجاوز ما يتسع له الموديل، مع إبقاء نصه كاملًا في السجل.
                m = dict(m, content=str(m.get('content') or '')[-max(1, text_budget):])
                size = len(m['content'])
            text_budget = max(0, text_budget - size)
            picked.append(m)
            if text_budget <= 0:
                break
        picked.reverse()
        msgs.extend(picked)
        return msgs


def greeting(settings):
    h = datetime.datetime.now().hour
    if h < 12:
        return 'صباح الخير!'
    if h < 17:
        return 'هلا!'
    return 'مساء الخير!'
