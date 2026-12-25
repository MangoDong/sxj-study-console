#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""山西省交通运输安全培训平台（www.sxjkaqjypx.com:88）任务课程自动学习脚本。

用法:
    python sxj_brush.py login --username 账号 --password 密码
    python sxj_brush.py missions
    python sxj_brush.py status
    python sxj_brush.py study --dry-run
    python sxj_brush.py study                  # 默认：当前进行中的任务，直接补满未完成课件
    python sxj_brush.py study --incremental --chunk 60 --delay 1   # 分片上报，节奏更像正常观看

说明:
  * 仅使用 Python 标准库，只请求站点自己的接口，不修改页面脚本、不碰其他人的账号。
  * token 保存在脚本同目录 .token（或环境变量 SXJ_TOKEN），日志不会打印密码/token。
  * 只对“培训任务(MISSION)”下的线上课程(COURSE)生效。
"""
import argparse, getpass, json, os, ssl, sys, time, urllib.error, urllib.request
from datetime import datetime

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.environ.get('SXJ_BASE', 'https://www.sxjkaqjypx.com:88').rstrip('/')
TOKEN_FILE = os.path.join(HERE, '.token')
LOG_DIR = os.path.join(HERE, 'logs')
CTX = ssl._create_unverified_context()
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36'


class ApiError(RuntimeError):
    pass


class Client:
    def __init__(self, token=None):
        self.token = token

    def _load_token(self):
        t = self.token or os.environ.get('SXJ_TOKEN') or ''
        if not t and os.path.exists(TOKEN_FILE):
            t = open(TOKEN_FILE, encoding='utf-8').read().strip()
        if not t:
            raise ApiError('没有登录态：先运行 login，或把浏览器 localStorage 里的 api-token 写进 .token')
        return t

    def post(self, path, payload=None, auth=True, timeout=30):
        data = b'' if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
        headers = {'Accept': 'application/json', 'Content-Type': 'application/json; charset=utf-8',
                   'Origin': BASE, 'Referer': BASE + '/', 'User-Agent': UA}
        if auth:
            headers['Authorization'] = self._load_token()
        req = urllib.request.Request(BASE + path, data=data, method='POST', headers=headers)
        try:
            with urllib.request.urlopen(req, context=CTX, timeout=timeout) as f:
                text = f.read().decode('utf-8', 'replace')
                status = f.status
        except urllib.error.HTTPError as e:
            text = e.read().decode('utf-8', 'replace')
            parsed, server_msg = None, None
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    server_msg = parsed.get('message')
            except Exception:
                pass
            err = ApiError('HTTP %s %s: %s' % (e.code, path, server_msg or text[:200]))
            err.http_status = e.code
            err.body = parsed if parsed is not None else text
            err.code = parsed.get('code') if isinstance(parsed, dict) else None
            raise err
        except Exception as e:
            raise ApiError('请求失败 %s: %r' % (path, e))
        try:
            body = json.loads(text)
        except Exception:
            raise ApiError('非 JSON 响应 HTTP %s %s: %s' % (status, path, text[:160]))
        return body

    def api(self, path, payload=None):
        body = self.post(path, payload)
        code = body.get('code') if isinstance(body, dict) else None
        if str(code) != '200':
            msg = body.get('message') if isinstance(body, dict) else body
            if str(code) == '1502':
                msg = '登录态已失效，请重新运行 login 或更新 .token'
            raise ApiError('%s -> code=%s message=%s' % (path, code, msg))
        return body.get('data')


def log_event(event, **kw):
    os.makedirs(LOG_DIR, exist_ok=True)
    kw.update(event=event, ts=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    with open(os.path.join(LOG_DIR, 'brush.log'), 'a', encoding='utf-8') as f:
        f.write(json.dumps(kw, ensure_ascii=False) + '\n')


def get_missions(c):
    data = c.api('/api/mission/myList', {'pageNo': 1, 'pageSize': 100, 'tertiaryEducation': '', 'missionStatus': '', 'completeStatus': ''})
    return data.get('missionResponseList') or []


def select_missions(c, ids=None, include_ended=False):
    ms = get_missions(c)
    if ids:
        wanted = set(ids)
        picked = [m for m in ms if str(m.get('trainMissionId')) in wanted]
        missing = wanted - {str(m.get('trainMissionId')) for m in picked}
        if missing: print('  [警告] 我的任务里找不到: ' + ', '.join(sorted(missing)))
        return picked
    active = [m for m in ms if m.get('missionStatusName') == '进行中']
    return ms if include_ended else active


def cmd_login(args):
    username = args.username or os.environ.get('SXJ_USERNAME') or input('账号: ').strip()
    password = args.password or os.environ.get('SXJ_PASSWORD') or getpass.getpass('密码: ')
    c = Client(token='-')
    body = c.post('/api/auth', {'username': username, 'password': password}, auth=False)
    if str(body.get('code')) != '200' or not body.get('data'):
        print('登录失败:', body.get('message') or body.get('code'))
        return 1
    token = body['data'] if isinstance(body['data'], str) else body['data'].get('token')
    with open(TOKEN_FILE, 'w', encoding='utf-8') as f:
        f.write(token)
    c.token = token
    try:
        u = c.api('/api/userCenter/userInfo') or {}
        print('登录成功，已保存登录态。当前账号: %s | %s' % (u.get('name', ''), u.get('deptName', '')))
    except ApiError as e:
        print('拿到 token 但校验失败:', e)
        return 1
    log_event('login', user=username)
    return 0


def cmd_missions(args):
    c = Client()
    for i, m in enumerate(select_missions(c, None, include_ended=True), 1):
        print('%2d. %s | %s | 完成:%s | 进度:%s%% | %.1f学时 | 截止 %s' % (i, m.get('trainMissionId'), m.get('missionName'),
              m.get('completeStatusName') or '-', m.get('missionProportion'), float(m.get('totalClassHours') or 0), m.get('endTime')))
        print('      状态:%s 类型:%s' % (m.get('missionStatusName'), m.get('typeName')))
    return 0


def fmt_sec(n):
    try: n = int(n)
    except Exception: n = 0
    return '%d:%02d' % (n // 60, n % 60)


def iter_courses(c, mid):
    courses = c.api('/api/course/byMissionId/' + str(mid), {'trainMissionId': mid}) or []
    for course in courses:
        yield course


def course_wares(c, cid, mid):
    means = c.api('/api/course/means', {'courseId': cid, 'businessObjId': str(mid), 'businessObjName': 'MISSION'}) or {}
    return means.get('courseWareDetailList') or []


def cmd_status(args):
    c = Client()
    ms = select_missions(c, args.mission, include_ended=args.all)
    if not ms:
        print('没有匹配的任务。用 missions 查看全部，或加 --all / --mission ID。')
        return 0
    for m in ms:
        mid = m.get('trainMissionId')
        print('\n■ %s | %s | %s | 任务进度 %s%%' % (mid, m.get('missionName'), m.get('missionStatusName'), m.get('missionProportion')))
        try:
            for course in iter_courses(c, mid):
                cid = course.get('courseId')
                print('  课程 %s | %s | %s' % (cid, course.get('courseTypeName') or course.get('courseTypeCode'), str(course.get('courseName'))[:46]))
                if (course.get('courseTypeCode') or '') != 'COURSE':
                    print('     (非 COURSE，本脚本不处理)')
                    continue
                for w in course_wares(c, cid, mid):
                    total = int(float(w.get('courseWareSeconds') or 0)); studied = int(float(w.get('studySecond') or 0)); fin = str(w.get('finishCourseWare'))
                    print('    %s 类型:%s 时长:%s 已学:%s 完成:%s randomPop:%s | %s' % (w.get('courseWareId'), w.get('courseWareType'), fmt_sec(total), fmt_sec(studied), fin, w.get('randomPop'), str(w.get('courseWareName'))[:28]))
        except ApiError as e:
            print('  [错误]', e)
    return 0


def report_one(c, mid, course, ware, second, finish, dry_run=False):
    cid = str(course['courseId']); wid = str(ware['courseWareId'])
    payload = {'courseId': cid, 'courseWareId': wid, 'studySecond': int(second), 'finishCourseWare': int(finish),
               'businessObjName': 'MISSION', 'businessObjId': str(mid)}
    if dry_run:
        print('      [dry-run] addRecord', json.dumps(payload, ensure_ascii=False))
        return True
    body = c.post('/api/course/addRecord', payload)
    if str(body.get('code')) != '200':
        raise ApiError('addRecord 被拒绝: code=%s message=%s' % (body.get('code'), body.get('message')))
    log_event('addRecord', mid=str(mid), courseId=cid, courseWareId=wid, studySecond=int(second), finish=int(finish), ok=True)
    if int(finish) == 1:
        p2 = {'courseId': cid, 'courseWareId': wid, 'maxStudySecond': int(second), 'overtCourse': '1',
              'businessObjName': 'MISSION', 'businessObjId': str(mid), 'courseType': 'COURSE'}
        body2 = c.post('/api/course/overtCourseWarePoint', p2)
        if str(body2.get('code')) != '200':
            raise ApiError('overtCourseWarePoint 被拒绝: code=%s message=%s' % (body2.get('code'), body2.get('message')))
        log_event('overtCourseWarePoint', mid=str(mid), courseId=cid, courseWareId=wid, maxStudySecond=int(second), ok=True)
        print('      [完成] 已上报 addRecord + overtCourseWarePoint，studySecond=%d' % int(second))
    else:
        print('      [进度] studySecond=%d (+%d)' % (int(second), int(second)))
    return True


def cmd_study(args):
    c = Client()
    ms = select_missions(c, args.mission, include_ended=args.include_ended)
    if not ms:
        print('没有选中的任务（默认只处理“进行中”的任务）；用 missions 查看任务，用 --mission ID 指定，或加 --include-ended。')
        return 0
    only_courses = set(args.course or [])
    stats = {'done_already': 0, 'completed_now': 0, 'failed': 0, 'skipped_course': 0}
    for m in ms:
        mid = str(m.get('trainMissionId'))
        print('\n■ 任务 %s | %s | %s' % (mid, m.get('missionName'), m.get('missionStatusName')))
        try:
            courses = list(iter_courses(c, mid))
        except ApiError as e:
            print('  [错误] 读取课程失败:', e); stats['failed'] += 1; continue
        for course in courses:
            cid = str(course.get('courseId'))
            if only_courses and cid not in only_courses: continue
            ctype = course.get('courseTypeCode') or ''
            print('\n  课程 %s | %s | %s' % (cid, ctype, course.get('courseName')))
            if ctype != 'COURSE':
                print('    跳过：不是线上课程(COURSE)'); stats['skipped_course'] += 1; continue
            try:
                wares = course_wares(c, cid, mid)
            except ApiError as e:
                print('    [错误] 读取课件失败:', e); stats['failed'] += 1; continue
            if not wares:
                print('    [警告] 这门课没有返回课件'); stats['failed'] += 1; continue
            for w in wares:
                wid = str(w.get('courseWareId')); total = int(float(w.get('courseWareSeconds') or 0)); studied = int(float(w.get('studySecond') or 0)); fin = str(w.get('finishCourseWare'))
                print('    课件 %s | %s | 总%d秒(%s) 已学%d秒(%s) finish=%s randomPop=%s' % (wid, str(w.get('courseWareName'))[:26], total, fmt_sec(total), studied, fmt_sec(studied), fin, w.get('randomPop')))
                already = (fin == '1') or (total > 0 and studied >= total)
                if already and not args.force:
                    print('      已学完，跳过'); stats['done_already'] += 1; continue
                try:
                    if total <= 0:
                        # PDF/图文类课件：播放器读完直接 recordProgress(0, 1)
                        report_one(c, mid, course, w, 0, 1, args.dry_run); stats['completed_now'] += (0 if args.dry_run else 1)
                        continue
                    if args.incremental and not already:
                        cur = studied
                        while cur < total:
                            step = min(total, cur + max(1, args.chunk))
                            fin_flag = 1 if step >= total else 0
                            report_one(c, mid, course, w, step, fin_flag, args.dry_run)
                            if not args.dry_run:
                                if args.realtime:
                                    time.sleep(max(1, step - cur))
                                elif args.delay > 0:
                                    time.sleep(args.delay)
                            cur = step
                        stats['completed_now'] += (0 if args.dry_run else 1)
                    else:
                        report_one(c, mid, course, w, total, 1, args.dry_run)
                        stats['completed_now'] += (0 if args.dry_run else 1)
                    if not args.dry_run and not args.quiet:
                        time.sleep(max(0.0, args.verify_delay))
                        for ww in course_wares(c, cid, mid):
                            if str(ww.get('courseWareId')) == wid:
                                print('      回查: studySecond=%s finishCourseWare=%s' % (ww.get('studySecond'), ww.get('finishCourseWare')))
                except ApiError as e:
                    print('      [失败]', e); stats['failed'] += 1
                    log_event('failed', mid=mid, courseId=cid, courseWareId=wid, error=str(e))
    print('\n===== 汇总 =====')
    print('原本已完成 %d 个课件；本次处理成功 %d 个；失败 %d 个；跳过非线上课程 %d 门。' % (stats['done_already'], stats['completed_now'], stats['failed'], stats['skipped_course']))
    if args.dry_run: print('（dry-run：以上只是计划，没有发送任何写入请求）')
    return 1 if stats['failed'] else 0


def build_parser():
    p = argparse.ArgumentParser(description='山西省交通运输安全培训平台 · 任务课程自动学习脚本', formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('login', help='账号密码登录并把 api-token 保存到 .token'); q.add_argument('--username'); q.add_argument('--password'); q.set_defaults(func=cmd_login)
    q = sub.add_parser('missions', help='列出我的全部培训任务'); q.set_defaults(func=cmd_missions)
    q = sub.add_parser('status', help='查看任务/课程/课件进度'); q.add_argument('--mission', action='append', help='任务ID，可重复；默认只看进行中'); q.add_argument('--all', action='store_true', help='包含已结束任务'); q.set_defaults(func=cmd_status)
    q = sub.add_parser('study', help='补满未完成课件（默认直接模式；先加 --dry-run 看计划）'); q.add_argument('--mission', action='append', help='任务ID，可重复；默认处理所有进行中任务'); q.add_argument('--course', action='append', help='只处理指定课程ID，可重复'); q.add_argument('--include-ended', action='store_true', help='也处理已结束任务（可能不计学时）'); q.add_argument('--force', action='store_true', help='已完成的课件也重新上报（幂等，用于补记学时点）'); q.add_argument('--dry-run', action='store_true', help='只打印计划，不写服务器'); q.add_argument('--incremental', action='store_true', help='按 --chunk 分片累计上报，而不是一次性报满'); q.add_argument('--chunk', type=int, default=60, help='分片模式每次推进的秒数，默认60'); q.add_argument('--delay', type=float, default=1.0, help='分片模式每次请求间隔秒数，默认1.0'); q.add_argument('--realtime', action='store_true', help='分片模式按真实秒数等待（每片等于观看时长）'); q.add_argument('--verify-delay', type=float, default=0.3, help='完成后回查前等待秒数，默认0.3'); q.add_argument('--quiet', action='store_true', help='不做完成后回查'); q.set_defaults(func=cmd_study)
    return p


def main():
    args = build_parser().parse_args()
    try:
        return args.func(args)
    except ApiError as e:
        print('[错误]', e)
        return 2
    except KeyboardInterrupt:
        print('\n已中断')
        return 130


if __name__ == '__main__':
    sys.exit(main())
