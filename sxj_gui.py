#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安全生产教育培训 · 本地学习控制台。

启动：
    python sxj_gui.py                  # 自动打开浏览器 http://127.0.0.1:8787
    python sxj_gui.py --port 9000      # 指定端口
    python sxj_gui.py --no-browser     # 不自动打开浏览器

界面只监听 127.0.0.1，不会暴露到局域网；核心请求逻辑复用 sxj_brush.py。
"""
import argparse
import base64
import hmac
import json
import os
import shutil
import sys
import threading
import time
import traceback
import uuid
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
IS_FROZEN = bool(getattr(sys, 'frozen', False))
# 数据目录优先级：SXJ_DATA_DIR（Docker/容器推荐挂载卷）> exe 同级目录 > 脚本目录
_ENV_DATA_DIR = (os.environ.get('SXJ_DATA_DIR') or '').strip()
if IS_FROZEN:
    # PyInstaller onefile：代码/静态资源在临时解包目录 _MEIPASS，登录态与日志放在 exe 同级目录持久保存
    APP_HOME = _ENV_DATA_DIR or os.path.dirname(os.path.abspath(sys.executable))
    RESOURCE_DIR = getattr(sys, '_MEIPASS', APP_HOME)
else:
    APP_HOME = _ENV_DATA_DIR or HERE
    RESOURCE_DIR = HERE
if _ENV_DATA_DIR:
    os.makedirs(APP_HOME, exist_ok=True)
sys.path.insert(0, HERE)
import sxj_brush as core  # noqa: E402

# 让核心模块的 .token / logs 跟随 APP_HOME（源码运行时就是脚本目录，EXE 运行时是 exe 所在目录）
core.HERE = APP_HOME
core.TOKEN_FILE = os.path.join(APP_HOME, '.token')
core.LOG_DIR = os.path.join(APP_HOME, 'logs')

HTML_FILE = os.path.join(RESOURCE_DIR, 'webui.html')
APP_NAME = '安全培训学习控制台'
APP_VERSION = '1.1.1'
_CONSOLE_LOG = None

# 可选访问保护：容器/公网部署时设置 SXJ_GATE_USER + SXJ_GATE_PASS（HTTP Basic Auth）。
# 本地默认两者均为空 => 不启用，行为与原版完全一致。
GATE_USER = os.environ.get('SXJ_GATE_USER', '')
GATE_PASS = os.environ.get('SXJ_GATE_PASS', '')


def gate_enabled():
    return bool(GATE_USER and GATE_PASS)


def ensure_streams():
    """--windowed 的 exe 没有控制台，把 stdout/stderr 重定向到日志文件，避免 print 报错。"""
    global _CONSOLE_LOG
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        os.makedirs(os.path.join(APP_HOME, 'logs'), exist_ok=True)
        _CONSOLE_LOG = open(os.path.join(APP_HOME, 'logs', 'console.log'), 'a', encoding='utf-8', buffering=1)
    except Exception:
        _CONSOLE_LOG = open(os.devnull, 'w', encoding='utf-8')
    if sys.stdout is None:
        sys.stdout = _CONSOLE_LOG
    if sys.stderr is None:
        sys.stderr = _CONSOLE_LOG


def show_message(title, message, error=True):
    """EXE 无控制台时用系统弹窗提示启动错误。"""
    if IS_FROZEN:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10 if error else 0x40)
            return
        except Exception:
            pass
    print(message)

JOBS = {}
JOBS_LOCK = threading.RLock()
ACTIVE_JOB_ID = None
LAST_JOB_ID = None


def now_iso():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def now_hm():
    return datetime.now().strftime('%H:%M:%S')


def mask_phone(value):
    s = str(value or '')
    if len(s) >= 7:
        return s[:3] + '****' + s[-4:]
    return s


def public_user(u):
    u = u or {}
    return {
        'name': u.get('name') or '',
        'dept': u.get('deptName') or '',
        'company': u.get('companyName') or '',
        'role': u.get('roleNames') or '',
        'phone': mask_phone(u.get('phone')),
    }


# ---------------------------------------------------------------------------
# 后台任务
# ---------------------------------------------------------------------------

class JobCancelled(Exception):
    pass


def new_job(kind, opts):
    global ACTIVE_JOB_ID, LAST_JOB_ID
    with JOBS_LOCK:
        if ACTIVE_JOB_ID:
            cur = JOBS.get(ACTIVE_JOB_ID)
            if cur and cur['status'] in ('queued', 'running'):
                raise RuntimeError('已有学习任务正在运行，请等待完成或先停止它。')
        jid = uuid.uuid4().hex[:10]
        job = {
            'id': jid,
            'kind': kind,
            'status': 'queued',
            'message': '',
            'created_at': now_iso(),
            'started_at': None,
            'finished_at': None,
            'logs': [],
            'stats': {'done_already': 0, 'completed_now': 0, 'failed': 0, 'skipped_courses': 0, 'planned': 0},
            'progress': {'total': 0, 'processed': 0, 'fraction': 0.0, 'percent': 0.0},
            'current': None,
            'opts': opts,
            '_cancel': threading.Event(),
        }
        JOBS[jid] = job
        ACTIVE_JOB_ID = jid
        LAST_JOB_ID = jid
        return job


def job_log(job, text, level='info'):
    with JOBS_LOCK:
        job['logs'].append({'t': now_hm(), 'level': level, 'text': text})
        if len(job['logs']) > 4000:
            del job['logs'][:1000]


def job_progress(job, processed, fraction=0.0):
    p = job['progress']
    total = p['total']
    frac = max(0.0, min(1.0, fraction))
    pct = 100.0 if total <= 0 else min(100.0, ((processed + frac) / total) * 100.0)
    p['processed'] = processed
    p['fraction'] = round(frac, 4)
    p['percent'] = round(pct, 1)


def snapshot(job):
    with JOBS_LOCK:
        return {
            'id': job['id'], 'kind': job['kind'], 'status': job['status'], 'message': job['message'],
            'created_at': job['created_at'], 'started_at': job['started_at'], 'finished_at': job['finished_at'],
            'logs': list(job['logs']), 'stats': dict(job['stats']), 'progress': dict(job['progress']),
            'current': dict(job['current']) if job['current'] else None,
            'opts': {k: v for k, v in job['opts'].items() if k not in ('verify_delay',)},
        }


def check_cancel(job):
    if job['_cancel'].is_set():
        raise JobCancelled()


def wait_or_cancel(job, seconds):
    if seconds <= 0:
        check_cancel(job)
        return
    if job['_cancel'].wait(seconds):
        raise JobCancelled()


def fetch_missions_for_job(c, opts, job):
    all_ms = core.get_missions(c)
    ids = [str(x) for x in (opts.get('mission_ids') or []) if str(x)]
    if ids:
        wanted = set(ids)
        ms = [m for m in all_ms if str(m.get('trainMissionId')) in wanted]
        missing = wanted - {str(m.get('trainMissionId')) for m in ms}
        if missing:
            job_log(job, '我的任务中找不到这些任务 ID，已忽略：' + ', '.join(sorted(missing)), 'warn')
        return ms
    return [m for m in all_ms if m.get('missionStatusName') == '进行中']


def build_plan(c, opts, job):
    """只读阶段：把所有要处理的课件列成计划。"""
    plan = []
    ms = fetch_missions_for_job(c, opts, job)
    if not ms:
        return plan
    only_courses = set(str(x) for x in (opts.get('course_ids') or []))
    for m in ms:
        mid = str(m.get('trainMissionId'))
        job_log(job, '读取任务：%s · %s' % (m.get('missionName'), m.get('missionStatusName')), 'section')
        try:
            courses = list(core.iter_courses(c, mid))
        except core.ApiError as e:
            job_log(job, '读取任务课程失败：%s' % e, 'error')
            job['stats']['failed'] += 1
            continue
        for course in courses:
            cid = str(course.get('courseId'))
            if only_courses and cid not in only_courses:
                continue
            ctype = course.get('courseTypeCode') or ''
            if ctype != 'COURSE':
                job['stats']['skipped_courses'] += 1
                job_log(job, '跳过非线上课程：%s（%s）' % (course.get('courseName'), ctype or '未知类型'), 'warn')
                continue
            try:
                wares = core.course_wares(c, cid, mid)
            except core.ApiError as e:
                job_log(job, '读取课件失败：%s · %s' % (course.get('courseName'), e), 'error')
                job['stats']['failed'] += 1
                continue
            if not wares:
                job_log(job, '该课程没有返回课件：%s' % course.get('courseName'), 'warn')
                continue
            for w in wares:
                plan.append({'mid': mid, 'mission_name': m.get('missionName'), 'mission_status': m.get('missionStatusName'),
                             'course_id': cid, 'course_name': course.get('courseName'), 'ware': w})
    return plan


def verify_ware(c, item, expected_seconds, expected_finish, attempts=3, delay=0.35):
    last = None
    for i in range(attempts):
        try:
            wares = core.course_wares(c, item['course_id'], item['mid'])
            found = next((w for w in wares if str(w.get('courseWareId')) == str(item['ware'].get('courseWareId'))), None)
            if found is not None:
                last = {'studied': int(float(found.get('studySecond') or 0)), 'finish': str(found.get('finishCourseWare'))}
                ok_sec = last['studied'] >= expected_seconds
                ok_fin = (not expected_finish) or last['finish'] == '1'
                if ok_sec and ok_fin:
                    return last, True
        except core.ApiError as e:
            last = {'error': str(e)}
        if i < attempts - 1:
            time.sleep(delay)
    return last, False


def report_add(c, item, second, finish, job):
    payload = {'courseId': item['course_id'], 'courseWareId': str(item['ware']['courseWareId']),
               'studySecond': int(second), 'finishCourseWare': int(finish),
               'businessObjName': 'MISSION', 'businessObjId': item['mid']}
    body = c.post('/api/course/addRecord', payload)
    if str(body.get('code')) != '200':
        raise core.ApiError('addRecord 被拒绝：code=%s message=%s' % (body.get('code'), body.get('message')))
    core.log_event('addRecord', mid=item['mid'], courseId=item['course_id'], courseWareId=str(item['ware']['courseWareId']),
                   studySecond=int(second), finish=int(finish), ok=True)


def report_point(c, item, second, job):
    payload = {'courseId': item['course_id'], 'courseWareId': str(item['ware']['courseWareId']),
               'maxStudySecond': int(second), 'overtCourse': '1', 'businessObjName': 'MISSION',
               'businessObjId': item['mid'], 'courseType': 'COURSE'}
    body = c.post('/api/course/overtCourseWarePoint', payload)
    if str(body.get('code')) != '200':
        raise core.ApiError('overtCourseWarePoint 被拒绝：code=%s message=%s' % (body.get('code'), body.get('message')))
    core.log_event('overtCourseWarePoint', mid=item['mid'], courseId=item['course_id'],
                   courseWareId=str(item['ware']['courseWareId']), maxStudySecond=int(second), ok=True)


def item_state(item):
    w = item['ware']
    total = int(float(w.get('courseWareSeconds') or 0))
    studied = int(float(w.get('studySecond') or 0))
    fin = str(w.get('finishCourseWare'))
    done = (fin == '1') or (total > 0 and studied >= total)
    return total, studied, fin, done


def run_job(job):
    opts = job['opts']
    dry_run = bool(opts.get('dry_run'))
    mode = opts.get('mode', 'direct')
    force = bool(opts.get('force'))
    chunk = int(opts.get('chunk') or 180)
    delay = float(opts.get('delay') if opts.get('delay') is not None else 1.0)
    realtime = (mode == 'realtime')
    incremental = mode in ('incremental', 'realtime')
    c = core.Client()
    final_status = 'done'
    try:
        check_cancel(job)
        with JOBS_LOCK:
            job['status'] = 'running'
            job['started_at'] = now_iso()
        job_log(job, '开始读取任务与课件…' if not dry_run else '预览模式：开始读取任务与课件…', 'info')
        plan = build_plan(c, opts, job)
        job['stats']['planned'] = len(plan)
        job['progress']['total'] = len(plan)
        if not plan:
            job_log(job, '没有可处理的课件（可能没有进行中任务，或所选课程没有课件）。', 'warn')
            with JOBS_LOCK:
                job['status'] = 'done'
                job['message'] = '没有可处理的课件'
            return
        done_count = sum(1 for it in plan if item_state(it)[3])
        todo_count = len(plan) if force else (len(plan) - done_count)
        job_log(job, '计划共 %d 个课件：原本已完成 %d 个，本次计划处理 %d 个。' % (len(plan), done_count, todo_count), 'section')
        if dry_run:
            for i, it in enumerate(plan):
                check_cancel(job)
                total, studied, fin, done = item_state(it)
                prefix = '[%d/%d] %s · %s' % (i + 1, len(plan), it['course_name'], str(it['ware'].get('courseWareName'))[:30])
                if done and not force:
                    job_log(job, prefix + ' → 已学完，会跳过', 'muted')
                    job['stats']['done_already'] += 1
                elif done and force:
                    job_log(job, prefix + ' → 已学完，force 将直接重报 %d 秒 + 学时点' % total, 'info')
                elif total <= 0:
                    job_log(job, prefix + ' → 非视频课件，将上报 studySecond=0, finish=1', 'info')
                elif incremental and not done:
                    steps = (max(0, total - studied) + chunk - 1) // chunk
                    if realtime:
                        wait_estimate = max(0, (steps - 1) * chunk)
                        job_log(job, prefix + ' → 每 %d 秒一片共 %d 片，按真实秒数等待，约 %s' % (chunk, steps, core.fmt_sec(wait_estimate)), 'info')
                    else:
                        job_log(job, prefix + ' → 每 %d 秒一片共 %d 片，每片间隔 %.1f 秒' % (chunk, steps, delay), 'info')
                else:
                    job_log(job, prefix + ' → addRecord(studySecond=%d, finish=1) + overtCourseWarePoint' % total, 'info')
                job_progress(job, i + 1, 0.0)
            with JOBS_LOCK:
                job['status'] = 'done'
                job['finished_at'] = now_iso()
                job['message'] = '预览完成，未写入服务器'
            job_log(job, '预览完成：以上为计划，没有发送任何写入请求。', 'success')
            return
        processed = 0
        for idx, it in enumerate(plan):
            check_cancel(job)
            total, studied, fin, done = item_state(it)
            label = '%s / %s' % (it['course_name'], str(it['ware'].get('courseWareName'))[:34])
            job['current'] = {'index': idx + 1, 'total': len(plan), 'mission_id': it['mid'], 'course_id': it['course_id'],
                              'course_name': it['course_name'], 'ware_id': str(it['ware'].get('courseWareId')),
                              'ware_name': str(it['ware'].get('courseWareName') or ''), 'seconds': total, 'studied': studied}
            if done and not force:
                job_log(job, '[%d/%d] %s → 已学完，跳过' % (idx + 1, len(plan), label), 'muted')
                job['stats']['done_already'] += 1
                processed += 1
                job_progress(job, processed, 0.0)
                continue
            try:
                job_log(job, '[%d/%d] 开始处理：%s（%s，已学 %s / 总 %s）' % (idx + 1, len(plan), label, '已完成-强制重报' if done else '待学习', core.fmt_sec(studied), core.fmt_sec(total)), 'section')
                if total <= 0:
                    report_add(c, it, 0, 1, job)
                    report_point(c, it, 0, job)
                    result, ok = verify_ware(c, it, 0, True)
                    job['stats']['completed_now'] += 1
                    job_log(job, '  ✓ 上报成功并回查：studySecond=%s finish=%s' % (result.get('studied') if isinstance(result, dict) else '?', result.get('finish') if isinstance(result, dict) else '?'), 'success')
                elif (not incremental) or done:
                    report_add(c, it, total, 1, job)
                    job_log(job, '  ✓ addRecord：studySecond=%d finishCourseWare=1' % total, 'success')
                    report_point(c, it, total, job)
                    job_log(job, '  ✓ overtCourseWarePoint：maxStudySecond=%d' % total, 'success')
                    result, ok = verify_ware(c, it, total, True)
                    if ok:
                        job['stats']['completed_now'] += 1
                        job_log(job, '  ✓ 回查确认：studySecond=%s / finishCourseWare=%s' % (result['studied'], result['finish']), 'success')
                    else:
                        job['stats']['failed'] += 1
                        job_log(job, '  ✗ 接口返回成功，但回查未确认完成：%s' % (result,), 'error')
                else:
                    cur = studied
                    while cur < total:
                        check_cancel(job)
                        prev = cur
                        step = min(total, cur + chunk)
                        is_final = step >= total
                        report_add(c, it, step, 1 if is_final else 0, job)
                        if is_final:
                            report_point(c, it, step, job)
                            job_log(job, '  ✓ 达到全时长 %d 秒并上报学时点' % step, 'success')
                        else:
                            job_log(job, '  · 已上报进度：studySecond=%d / %d' % (step, total), 'info')
                        cur = step
                        frac = (cur - studied) / max(1, total - studied)
                        job_progress(job, processed, frac)
                        if not is_final:
                            wait_s = (step - prev) if realtime else delay
                            if realtime:
                                job_log(job, '    等待 %d 秒，模拟观看节奏…' % wait_s, 'muted')
                            wait_or_cancel(job, wait_s)
                    result, ok = verify_ware(c, it, total, True)
                    if ok:
                        job['stats']['completed_now'] += 1
                        job_log(job, '  ✓ 回查确认：studySecond=%s / finishCourseWare=%s' % (result['studied'], result['finish']), 'success')
                    else:
                        job['stats']['failed'] += 1
                        job_log(job, '  ✗ 回查未确认完成：%s' % (result,), 'error')
                processed += 1
                job_progress(job, processed, 0.0)
            except JobCancelled:
                raise
            except core.ApiError as e:
                msg = str(e)
                job['stats']['failed'] += 1
                core.log_event('failed', mid=it['mid'], courseId=it['course_id'], courseWareId=str(it['ware'].get('courseWareId')), error=msg)
                job_log(job, '  ✗ 失败：%s' % msg, 'error')
                if 'code=1502' in msg:
                    job_log(job, '登录态已失效，任务中止。请重新登录后再试。', 'error')
                    final_status = 'failed'
                    with JOBS_LOCK:
                        job['message'] = '登录态已失效，请重新登录'
                    break
                processed += 1
                job_progress(job, processed, 0.0)
    except JobCancelled:
        final_status = 'cancelled'
        job_log(job, '任务已手动停止。已成功提交的进度不会回滚。', 'warn')
        with JOBS_LOCK:
            job['message'] = '已手动停止'
    except core.ApiError as e:
        final_status = 'failed'
        job_log(job, '任务失败：%s' % e, 'error')
        with JOBS_LOCK:
            job['message'] = str(e)
    except Exception as e:  # noqa: BLE001
        final_status = 'failed'
        traceback.print_exc()
        job_log(job, '任务异常：%r' % e, 'error')
        with JOBS_LOCK:
            job['message'] = '内部错误：%s' % e
    finally:
        with JOBS_LOCK:
            if job['status'] not in ('done', 'failed', 'cancelled'):
                job['status'] = final_status
            elif final_status == 'failed':
                job['status'] = 'failed'
            job['finished_at'] = job['finished_at'] or now_iso()
            job['current'] = None
            job['progress']['fraction'] = 0.0
            if job['status'] == 'done':
                job['progress']['percent'] = 100.0 if job['progress']['total'] > 0 else 0.0
            global ACTIVE_JOB_ID
            if ACTIVE_JOB_ID == job['id']:
                ACTIVE_JOB_ID = None
        s = job['stats']
        if not opts.get('dry_run') and job['status'] in ('done', 'failed', 'cancelled'):
            job_log(job, '结束：本次成功 %d 个，失败 %d 个，原本已完成跳过 %d 个。' % (s['completed_now'], s['failed'], s['done_already']),
                    'success' if job['status'] == 'done' and s['failed'] == 0 else 'warn')


def start_job_thread(job):
    t = threading.Thread(target=run_job, args=(job,), name='sxj-job-' + job['id'], daemon=True)
    t.start()


# ---------------------------------------------------------------------------
# HTTP API
# ---------------------------------------------------------------------------

def api_session():
    try:
        c = core.Client()
        u = c.api('/api/userCenter/userInfo') or {}
        return {'ok': True, 'logged_in': True, 'user': public_user(u)}
    except core.ApiError as e:
        return {'ok': True, 'logged_in': False, 'message': str(e)}


def public_mission(m):
    return {
        'id': str(m.get('trainMissionId')), 'name': m.get('missionName') or '', 'status': m.get('missionStatusName') or '',
        'complete': m.get('completeStatusName') or '', 'hours': float(m.get('totalClassHours') or 0),
        'start': m.get('startTime') or '', 'end': m.get('endTime') or '', 'typeName': m.get('typeName') or '',
        'proportion': float(m.get('missionProportion') or 0), 'describe': m.get('missionDescribe') or '',
    }


def api_missions():
    c = core.Client()
    ms = core.get_missions(c)
    return {'ok': True, 'missions': [public_mission(m) for m in ms]}


def api_mission_detail(mid):
    c = core.Client()
    courses_raw = c.api('/api/course/byMissionId/' + str(mid), {'trainMissionId': str(mid)}) or []
    courses = []
    total_w = done_w = pending_w = 0
    total_sec = remain_sec = done_sec = 0
    for course in courses_raw:
        cid = str(course.get('courseId'))
        ctype = course.get('courseTypeCode') or ''
        item = {'id': cid, 'name': course.get('courseName') or '', 'typeCode': ctype, 'typeName': course.get('courseType') or course.get('courseTypeName') or ctype,
                'point': course.get('studyPointValue'), 'wares': [], 'error': ''}
        if ctype == 'COURSE':
            try:
                wares = core.course_wares(c, cid, mid)
            except core.ApiError as e:
                wares = []
                item['error'] = str(e)
            for w in wares:
                sec = int(float(w.get('courseWareSeconds') or 0))
                studied = int(float(w.get('studySecond') or 0))
                fin = str(w.get('finishCourseWare')) == '1'
                done = fin or (sec > 0 and studied >= sec)
                total_w += 1
                total_sec += max(0, sec)
                done_sec += min(max(0, studied), max(0, sec))
                if done:
                    done_w += 1
                else:
                    pending_w += 1
                    remain_sec += max(0, sec - studied)
                item['wares'].append({
                    'id': str(w.get('courseWareId')), 'name': w.get('courseWareName') or '', 'seconds': sec, 'studied': studied,
                    'finish': fin, 'done': done, 'type': str(w.get('courseWareType') or ''), 'suffix': w.get('courseWareSuffix') or '',
                    'randomPop': int(float(w.get('randomPop') or 0)), 'point': w.get('courseWarePoint'), 'size': w.get('courseWareFileSize') or '',
                })
        courses.append(item)
    return {'ok': True, 'detail': {'id': str(mid), 'courses': courses, 'summary': {
        'totalWares': total_w, 'doneWares': done_w, 'pendingWares': pending_w, 'totalSeconds': total_sec,
        'doneSeconds': done_sec, 'remainingSeconds': remain_sec,
        'percent': round((done_w / total_w * 100.0) if total_w else 0.0, 1)}}}


def api_login(data):
    username = str(data.get('username') or '').strip()
    password = str(data.get('password') or '')
    if not username or not password:
        return 400, {'ok': False, 'message': '请输入账号和密码'}
    try:
        c = core.Client(token='-')
        body = c.post('/api/auth', {'username': username, 'password': password}, auth=False)
    except core.ApiError as e:
        code = str(getattr(e, 'code', '') or '')
        if code == '1402':
            return 401, {'ok': False, 'message': '账号或密码错误，请检查手机号（账号）和密码是否正确。'}
        if code == '1407':
            return 401, {'ok': False, 'message': '密码已过期，请先在培训平台网页端或小程序修改密码后再登录。'}
        detail = getattr(e, 'body', None)
        msg = detail.get('message') if isinstance(detail, dict) and detail.get('message') else str(e)
        return 400, {'ok': False, 'message': '登录失败：' + msg}
    if str(body.get('code')) != '200' or not body.get('data'):
        code = str(body.get('code') or '')
        msg = body.get('message') or '账号或密码错误'
        if code == '1402':
            msg = '账号或密码错误，请检查手机号（账号）和密码是否正确。'
        elif code == '1407':
            msg = '密码已过期，请先在培训平台网页端或小程序修改密码后再登录。'
        return 401, {'ok': False, 'message': msg}
    token = body['data'] if isinstance(body['data'], str) else (body['data'] or {}).get('token')
    if not token:
        return 401, {'ok': False, 'message': '登录响应中没有 token'}
    try:
        if os.path.exists(core.TOKEN_FILE) and os.path.getsize(core.TOKEN_FILE) > 20:
            shutil.copyfile(core.TOKEN_FILE, core.TOKEN_FILE + '.prev')
        with open(core.TOKEN_FILE, 'w', encoding='utf-8') as f:
            f.write(token)
    except OSError as e:
        return 500, {'ok': False, 'message': '保存登录态失败：%s' % e}
    c.token = token
    try:
        u = c.api('/api/userCenter/userInfo') or {}
    except core.ApiError as e:
        return 500, {'ok': False, 'message': '登录成功但读取账号信息失败：%s' % e}
    core.log_event('login', user=username)
    return 200, {'ok': True, 'logged_in': True, 'user': public_user(u)}


def api_logout():
    global LAST_JOB_ID
    LAST_JOB_ID = None
    try:
        if os.path.exists(core.TOKEN_FILE):
            os.remove(core.TOKEN_FILE)
    except OSError as e:
        return {'ok': False, 'message': '清除登录态失败：%s' % e}
    return {'ok': True}


def api_start_study(data):
    mode = str(data.get('mode') or 'direct')
    if mode not in ('direct', 'incremental', 'realtime'):
        return 400, {'ok': False, 'message': '未知的学习模式'}
    try:
        chunk = int(data.get('chunk') or 180)
        delay = float(data.get('delay') if data.get('delay') is not None else 1.0)
    except (TypeError, ValueError):
        return 400, {'ok': False, 'message': '分片秒数或间隔格式不正确'}
    chunk = max(5, min(3600, chunk))
    delay = max(0.0, min(60.0, delay))
    dry_run = bool(data.get('dry_run'))
    opts = {
        'mode': mode, 'chunk': chunk, 'delay': delay, 'force': bool(data.get('force')), 'dry_run': dry_run,
        'mission_ids': [str(x) for x in (data.get('mission_ids') or []) if str(x)][:50],
        'course_ids': [str(x) for x in (data.get('course_ids') or []) if str(x)][:500],
        'verify_delay': 0.35,
    }
    try:
        job = new_job('preview' if dry_run else 'study', opts)
    except RuntimeError as e:
        return 409, {'ok': False, 'message': str(e)}
    start_job_thread(job)
    return 200, {'ok': True, 'job': snapshot(job)}


def api_get_job(jid=None):
    with JOBS_LOCK:
        target = jid or LAST_JOB_ID
        if not target or target not in JOBS:
            return 404, {'ok': False, 'message': '没有找到任务记录'}
        return 200, {'ok': True, 'job': snapshot(JOBS[target])}


def api_cancel_job(data):
    jid = data.get('id') or LAST_JOB_ID
    with JOBS_LOCK:
        job = JOBS.get(jid)
        if not job:
            return 404, {'ok': False, 'message': '没有找到任务记录'}
        if job['status'] not in ('queued', 'running'):
            return 200, {'ok': True, 'job': snapshot(job)}
        job['_cancel'].set()
        return 200, {'ok': True, 'job': snapshot(job)}


class Handler(BaseHTTPRequestHandler):
    server_version = 'SxjStudyConsole/' + APP_VERSION
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        return

    def _send_bytes(self, code, data, ctype):
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _json(self, code, obj):
        self._send_bytes(code, json.dumps(obj, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8')

    def _gate_ok(self, path):
        if not gate_enabled() or path == '/healthz':
            return True
        auth = self.headers.get('Authorization') or ''
        if not auth.lower().startswith('basic '):
            return False
        try:
            raw = base64.b64decode(auth.split(None, 1)[1].strip()).decode('utf-8')
        except Exception:
            return False
        if ':' not in raw:
            return False
        user, pwd = raw.split(':', 1)
        return hmac.compare_digest(user, GATE_USER) and hmac.compare_digest(pwd, GATE_PASS)

    def _unauthorized(self):
        body = json.dumps({'ok': False, 'message': '需要访问授权：请输入部署时配置的用户名和密码。'}, ensure_ascii=False).encode('utf-8')
        self.send_response(401)
        self.send_header('WWW-Authenticate', 'Basic realm="SxjStudyConsole", charset="UTF-8"')
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _read_json(self):
        try:
            n = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            n = 0
        if n <= 0:
            return {}
        if n > 2 * 1024 * 1024:
            raise ValueError('请求体过大')
        raw = self.rfile.read(n)
        try:
            val = json.loads(raw.decode('utf-8'))
            return val if isinstance(val, dict) else {}
        except Exception:
            raise ValueError('请求体不是合法 JSON')

    def _dispatch(self, fn):
        try:
            fn()
        except core.ApiError as e:
            self._json(400, {'ok': False, 'message': str(e)})
        except ValueError as e:
            self._json(400, {'ok': False, 'message': str(e)})
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._json(500, {'ok': False, 'message': '服务器内部错误：%s' % e})

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        if not self._gate_ok(path):
            self._unauthorized()
            return

        def go():
            if path == '/healthz':
                self._send_bytes(200, b'ok', 'text/plain; charset=utf-8')
            elif path in ('/', '/index.html'):
                try:
                    with open(HTML_FILE, 'rb') as f:
                        data = f.read()
                except OSError:
                    self._json(500, {'ok': False, 'message': '找不到界面文件 webui.html'})
                    return
                self._send_bytes(200, data, 'text/html; charset=utf-8')
            elif path == '/api/ping':
                self._json(200, {'ok': True, 'app': APP_NAME, 'version': APP_VERSION, 'time': now_iso()})
            elif path == '/api/session':
                self._json(200, api_session())
            elif path == '/api/missions':
                self._json(200, api_missions())
            elif path == '/api/mission_detail':
                mid = (qs.get('id') or [''])[0].strip()
                if not mid:
                    raise ValueError('缺少任务 ID')
                self._json(200, api_mission_detail(mid))
            elif path == '/api/job':
                jid = (qs.get('id') or [''])[0].strip() or None
                code, obj = api_get_job(jid)
                self._json(code, obj)
            elif path == '/favicon.ico':
                self._send_bytes(204, b'', 'image/x-icon')
            else:
                self._json(404, {'ok': False, 'message': '接口不存在'})
        self._dispatch(go)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if not self._gate_ok(path):
            self._unauthorized()
            return

        def go():
            try:
                data = self._read_json()
            except ValueError as e:
                self._json(400, {'ok': False, 'message': str(e)})
                return
            if path == '/api/login':
                code, obj = api_login(data)
                self._json(code, obj)
            elif path == '/api/logout':
                self._json(200, api_logout())
            elif path == '/api/study':
                code, obj = api_start_study(data)
                self._json(code, obj)
            elif path == '/api/job/cancel':
                code, obj = api_cancel_job(data)
                self._json(code, obj)
            else:
                self._json(404, {'ok': False, 'message': '接口不存在'})
        self._dispatch(go)


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        # 浏览器关闭标签页/长连接被重置属于正常现象，不把 traceback 写进日志
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def existing_console(host, port):
    """该端口是否已经跑着本控制台。"""
    probe_host = '127.0.0.1' if host in ('0.0.0.0', '', '::') else host
    try:
        with urllib.request.urlopen('http://%s:%d/api/ping' % (probe_host, port), timeout=0.8) as r:
            data = json.loads(r.read().decode('utf-8'))
            return data.get('app') == APP_NAME
    except Exception:
        return False


def run_control_window(httpd, url, no_browser=False):
    """EXE 窗口模式：一个小型本地控制窗口，可打开界面或退出服务。"""
    import tkinter as tk
    root = tk.Tk()
    root.title('%s v%s' % (APP_NAME, APP_VERSION))
    root.configure(bg='#0b1f3a')
    root.resizable(False, False)
    w, h = 448, 286
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry('%dx%d+%d+%d' % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 2)))
    try:
        ico = os.path.join(RESOURCE_DIR, 'app.ico')
        if os.path.exists(ico):
            root.iconbitmap(ico)
    except Exception:
        pass
    try:
        root.attributes('-topmost', True)
        root.after(900, lambda: root.attributes('-topmost', False))
    except Exception:
        pass

    tk.Label(root, text=APP_NAME, bg='#0b1f3a', fg='#ffffff', font=('Microsoft YaHei UI', 16, 'bold')).pack(anchor='w', padx=26, pady=(20, 2))
    tk.Label(root, text='山西省交通运输安全生产教育培训平台 · 本地版', bg='#0b1f3a', fg='#8fb6d6', font=('Microsoft YaHei UI', 9)).pack(anchor='w', padx=27, pady=(0, 15))

    body = tk.Frame(root, bg='#f4f8fc')
    body.pack(fill='both', expand=True)
    row = tk.Frame(body, bg='#f4f8fc')
    row.pack(fill='x', padx=24, pady=(20, 4))
    tk.Label(row, text='●', bg='#f4f8fc', fg='#10b981', font=('Segoe UI', 11)).pack(side='left')
    tk.Label(row, text='本地服务运行中', bg='#f4f8fc', fg='#0b1f3a', font=('Microsoft YaHei UI', 11, 'bold')).pack(side='left', padx=(6, 0))
    url_lbl = tk.Label(body, text=url, bg='#f4f8fc', fg='#1d5fe0', font=('Consolas', 11), cursor='hand2')
    url_lbl.pack(anchor='w', padx=27, pady=(2, 4))
    url_lbl.bind('<Button-1>', lambda _e: webbrowser.open(url))
    tk.Label(body, text='关闭浏览器不会退出服务；需要完全退出时请点“退出服务”。', bg='#f4f8fc', fg='#6b7c93', font=('Microsoft YaHei UI', 9)).pack(anchor='w', padx=27)

    btns = tk.Frame(body, bg='#f4f8fc')
    btns.pack(fill='x', padx=24, pady=(17, 0))

    def on_close():
        try:
            httpd.shutdown()
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass

    def open_ui():
        webbrowser.open(url)

    open_btn = tk.Button(btns, text='打开控制台', command=open_ui, bg='#1d5fe0', fg='#ffffff', activebackground='#174fc2', activeforeground='#ffffff', relief='flat', bd=0, highlightthickness=0, font=('Microsoft YaHei UI', 10, 'bold'), padx=24, pady=9, cursor='hand2')
    open_btn.pack(side='left')
    exit_btn = tk.Button(btns, text='退出服务', command=on_close, bg='#e3ebf4', fg='#334155', activebackground='#cfdbe8', activeforeground='#0b1f3a', relief='flat', bd=0, highlightthickness=0, font=('Microsoft YaHei UI', 10), padx=24, pady=9, cursor='hand2')
    exit_btn.pack(side='left', padx=(10, 0))
    root.protocol('WM_DELETE_WINDOW', on_close)
    if not no_browser:
        root.after(550, open_ui)
    root.mainloop()


def main():
    ensure_streams()
    parser = argparse.ArgumentParser(description='安全培训 · 本地学习控制台')
    parser.add_argument('--host', default=os.environ.get('SXJ_HOST', '127.0.0.1'), help='监听地址，默认仅本机 127.0.0.1；容器内用 0.0.0.0')
    parser.add_argument('--port', type=int, default=None, help='监听端口，默认取环境变量 PORT 或 8787；被其它程序占用时自动尝试后续端口')
    parser.add_argument('--no-browser', action='store_true', help='启动后不自动打开浏览器')
    parser.add_argument('--no-window', action='store_true', help='EXE 模式不显示小型控制窗口（后台运行）')
    args = parser.parse_args()
    try:
        default_port = int(os.environ.get('PORT') or 8787)
    except ValueError:
        default_port = 8787
    if not (1 <= default_port <= 65535):
        default_port = 8787
    if not os.path.exists(HTML_FILE):
        show_message('启动失败', '找不到界面文件：' + HTML_FILE)
        return 1
    display_host = '127.0.0.1' if args.host in ('0.0.0.0', '', '::') else args.host
    candidates = [args.port] if args.port else [p for p in range(default_port, min(65535, default_port + 20) + 1)]
    httpd = None
    last_err = None
    bound_port = None
    for port in candidates:
        if existing_console(args.host, port):
            url = 'http://%s:%d/' % (display_host, port)
            print('检测到控制台已经在运行：' + url)
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        try:
            httpd = Server((args.host, port), Handler)
            bound_port = port
            break
        except OSError as e:
            last_err = e
            continue
    if httpd is None:
        msg = '启动失败：%s\n端口 %s 可能被其它程序占用，可用 --port 换一个端口。' % (last_err, candidates[0] if len(candidates) == 1 else '%d-%d' % (candidates[0], candidates[-1]))
        print(msg)
        if IS_FROZEN and not args.no_window:
            show_message('启动失败', msg)
        return 1
    url = 'http://%s:%d/' % (display_host, bound_port)
    print('=' * 56)
    print('  %s v%s 已启动' % (APP_NAME, APP_VERSION))
    print('  浏览器打开：' + url)
    print('  监听地址：%s:%d' % (args.host, bound_port))
    print('  访问保护：' + ('已启用 HTTP Basic Auth（用户 %s）' % GATE_USER if gate_enabled() else '未启用'))
    print('  退出方式：' + ('关闭控制窗口或按 Ctrl+C' if IS_FROZEN else '按 Ctrl+C'))
    print('  数据目录：' + APP_HOME)
    print('=' * 56, flush=True)
    if IS_FROZEN and not args.no_window:
        # 窗口模式：HTTP 服务在后台线程，前台是一个可打开界面/退出的小窗口
        threading.Thread(target=httpd.serve_forever, name='sxj-http', daemon=True).start()
        try:
            run_control_window(httpd, url, args.no_browser)
        finally:
            try:
                httpd.shutdown()
            except Exception:
                pass
            httpd.server_close()
        print('服务已退出', flush=True)
        return 0
    if not args.no_browser:
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\n正在关闭…')
    finally:
        httpd.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
