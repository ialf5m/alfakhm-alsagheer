# -*- coding: utf-8 -*-
"""مدرّب مذاكرة محلي يفهم سياق الجلسة بدون مفتاح API."""
import brain


def _remaining(context):
    return max(0, int(context.get('remaining_min', 0) or 0))


def study_plan(context):
    remaining = _remaining(context)
    if remaining <= 0:
        return ('ابدأ مؤقت 25 دقيقة، وقسّمها هكذا:\n'
                '1) 5 دقائق مراجعة سريعة.\n'
                '2) 15 دقيقة حلّ وتطبيق.\n'
                '3) 5 دقائق استرجاع من الذاكرة بدون النظر.')
    review = min(5, max(1, remaining // 5))
    practice = max(1, remaining - review - 2)
    return ('خطة الوقت المتبقي (%d دقيقة):\n'
            '• %d دقائق مراجعة النقاط الأساسية.\n'
            '• %d دقائق تطبيق وحلّ تمارين.\n'
            '• دقيقتان اختبار نفسك وتصحيح الأخطاء.' % (remaining, review, practice))


def session_analysis(context):
    minutes = int(context.get('today_min', 0) or 0)
    goal = int(context.get('daily_goal', 90) or 90)
    distractions = int(context.get('distractions', 0) or 0)
    active = context.get('active_title') or context.get('active_exe') or 'لا شيء'
    if context.get('mode') == 'focus':
        verdict = 'الجلسة شغالة؛ خلّك فيها ولا تفتح مشتتًا.'
    elif minutes >= goal:
        verdict = 'وصلت هدف اليوم. خذ استراحة تستاهها.'
    else:
        verdict = 'ما عندك جلسة نشطة؛ ابدأ مؤقتًا الآن.'
    return ('تحليل جلستك:\n'
            '• مذاكرة اليوم: %d من %d دقيقة.\n'
            '• مرات التشتيت في الجلسة: %d.\n'
            '• النافذة الحالية: %s.\n'
            '%s' % (minutes, goal, distractions, active[:70], verdict))


def respond(question, context):
    q = brain.norm(question or '')
    mode = context.get('mode')
    remaining = _remaining(context)
    today = int(context.get('today_min', 0) or 0)
    goal = int(context.get('daily_goal', 90) or 90)

    if context.get('is_distraction'):
        subject = context.get('active_title') or context.get('active_exe') or 'هذا التطبيق'
        return 'هذا مشتّت الآن، مو وقته. سكّر «%s» وارجع فورًا.' % subject[:70]
    if brain.has(q, brain.W('خطه', 'خطة', 'وش اذاكر', 'ماذا اذاكر', 'study plan')):
        return study_plan(context)
    if brain.has(q, brain.W('حلل', 'تحليل', 'جلستي', 'session analysis')):
        return session_analysis(context)
    if mode == 'break':
        return 'أنت في استراحة. قف، اشرب ماء، وبعدها ارجع بذهن صافٍ.'
    if brain.has(q, brain.W('تعب', 'مرهق', 'مو قادر', 'ما اقدر', 'exhausted')):
        return 'خذ استراحة 5 دقائق الآن، وبعدها ابدأ بمهمة صغيرة لمدة 10 دقائق.'
    if brain.has(q, brain.W('خايف', 'صعب', 'ما افهم', 'lost')):
        return 'قسّمه: اكتب أصعب نقطة، ثم حاول حلها وحدك 10 دقائق. الخطأ جزء من التعلّم.'
    if brain.has(q, brain.W('كم باقي', 'باقي', 'remaining')):
        if mode == 'focus' and remaining:
            return 'باقي %d دقيقة. نفّذ خطوة صغيرة الآن ولا تنتظر الحماس.' % remaining
        return 'ما عندك مؤقت شغّال. اكتب «مؤقت 25» ونبدأ.'
    if mode == 'focus':
        if remaining <= 1:
            return 'بقيت دقيقة. راجع أهم نقطة وتذكّرها بصوت عالٍ.'
        suffix = ' باقي %d دقيقة.' % remaining if remaining else ''
        return ('تركيزك الآن على مهمة واحدة.%s '
                'حدّد واجبًا واحدًا، ونفّذه بدون هاتف.' % suffix)
    if today >= goal:
        return 'خلصت هدف اليوم (%d دقيقة). استرح أو ذاكر اختياريًا بدون ضغط.' % goal
    return ('أنت واقف، مو رايح. ابدأ «مؤقت 25» واختر مادة واحدة. '
            'أول 5 دقائق فقط، وبعدها تقدر تكمل.')
