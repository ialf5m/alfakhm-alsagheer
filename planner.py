# -*- coding: utf-8 -*-
"""بيانات المهام والتقويم ونقاط التشجيع، محفوظة محليًا."""
import datetime
import os
import threading
import uuid

import brain

_LOCK = threading.RLock()


def _path(base, name):
    return os.path.join(base, name)


def load_data(base):
    data = brain.load_json(_path(base, 'planner.json'), {})
    if not isinstance(data, dict):
        data = {}
    tasks = data.get('tasks') if isinstance(data.get('tasks'), list) else []
    events = data.get('events') if isinstance(data.get('events'), list) else []
    return {
        'tasks': [x for x in tasks if isinstance(x, dict) and x.get('id')],
        'events': [x for x in events if isinstance(x, dict) and x.get('id')],
    }


def _save_data(base, data):
    return brain.save_json(_path(base, 'planner.json'), data)


def add_task(base, title, due=''):
    title = str(title or '').strip()
    if not title:
        raise ValueError('اكتب اسم المهمة أولًا.')
    if due:
        datetime.date.fromisoformat(due)
    with _LOCK:
        data = load_data(base)
        task = {'id': uuid.uuid4().hex, 'title': title, 'due': due,
                'done': False, 'created': datetime.datetime.now().isoformat(timespec='seconds')}
        data['tasks'].append(task)
        _save_data(base, data)
        return task


def set_task_done(base, task_id, done):
    with _LOCK:
        data = load_data(base)
        task = next((x for x in data['tasks'] if x['id'] == task_id), None)
        if not task:
            return None
        was_done = bool(task.get('done'))
        task['done'] = bool(done)
        _save_data(base, data)
    if done and not was_done:
        award(base, 'task:' + task_id, 10, task=True)
    return task


def delete_task(base, task_id):
    with _LOCK:
        data = load_data(base)
        before = len(data['tasks'])
        data['tasks'] = [x for x in data['tasks'] if x['id'] != task_id]
        if len(data['tasks']) != before:
            _save_data(base, data)
            return True
    return False


def add_event(base, title, day, at=''):
    title = str(title or '').strip()
    if not title:
        raise ValueError('اكتب اسم الموعد أولًا.')
    datetime.date.fromisoformat(day)
    if at:
        datetime.time.fromisoformat(at)
    event = {'id': uuid.uuid4().hex, 'title': title, 'date': day, 'time': at}
    with _LOCK:
        data = load_data(base)
        data['events'].append(event)
        _save_data(base, data)
    return event


def delete_event(base, event_id):
    with _LOCK:
        data = load_data(base)
        before = len(data['events'])
        data['events'] = [x for x in data['events'] if x['id'] != event_id]
        if len(data['events']) != before:
            _save_data(base, data)
            return True
    return False


def load_rewards(base):
    state = brain.load_json(_path(base, 'rewards.json'), {})
    if not isinstance(state, dict):
        state = {}
    awards = state.get('awards') if isinstance(state.get('awards'), dict) else {}
    return {
        'xp': max(0, int(state.get('xp', 0) or 0)),
        'study_minutes': max(0, int(state.get('study_minutes', 0) or 0)),
        'sessions': max(0, int(state.get('sessions', 0) or 0)),
        'tasks_done': max(0, int(state.get('tasks_done', 0) or 0)),
        'awards': awards,
    }


def award(base, award_id, points, study_minutes=0, task=False):
    """يضيف نقاطًا مرة واحدة فقط لكل جلسة أو مهمة."""
    with _LOCK:
        state = load_rewards(base)
        if award_id in state['awards']:
            return False, state
        points = max(0, int(points))
        minutes = max(0, int(study_minutes))
        state['xp'] += points
        state['study_minutes'] += minutes
        if minutes:
            state['sessions'] += 1
        if task:
            state['tasks_done'] += 1
        state['awards'][award_id] = {
            'points': points,
            'at': datetime.datetime.now().isoformat(timespec='seconds'),
        }
        brain.save_json(_path(base, 'rewards.json'), state)
        return True, state


def award_study_session(base, session_id, minutes):
    minutes = max(1, int(minutes))
    return award(base, 'study:' + str(session_id), minutes, study_minutes=minutes)


def level_progress(xp):
    xp = max(0, int(xp))
    return xp // 100 + 1, xp % 100
