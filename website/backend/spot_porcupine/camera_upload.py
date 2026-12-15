#!/usr/bin/env python3
"""Send live_state.json written by the camera program to the site or the Python API (no detection changes)."""
import argparse
import datetime as dt
import getpass
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoCrossOrigin(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a, b = urlparse(req.full_url), urlparse(newurl)
        if (a.scheme, a.netloc) != (b.scheme, b.netloc):
            raise ValueError('CROSS_ORIGIN_REDIRECT')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def log(message):
    print(dt.datetime.now().strftime('%H:%M:%S'), message, flush=True)


def signature(doc):
    st = doc.get('state') or {}
    an = doc.get('analysis') or {}
    tr = doc.get('tracking') or {}
    return json.dumps([
        doc.get('visible'), st.get('zone_A'), st.get('zone_B'), st.get('prev_zone_A'), st.get('dwell_A'),
        [a.get('visible') for a in doc.get('animals') or []], an.get('status'), an.get('demo_holding'), tr.get('uncertain'),
        tr.get('visibility_basis'), (doc.get('source') or {}).get('type'),
    ], ensure_ascii=False)


def read_state(path):
    for _ in range(5):
        try:
            data = Path(path).read_bytes()
            return data, json.loads(data)
        except ValueError:
            time.sleep(0.1)
    raise ValueError('LIVE_STATE_UNREADABLE')


def main():
    p = argparse.ArgumentParser(description='live_camera.py가 기록한 live_state.json 전송')
    p.add_argument('--file', required=True)
    p.add_argument('--site', help='사이트에 직접 전송 (Python API 서버 불필요)')
    p.add_argument('--url', default='http://127.0.0.1:8000')
    p.add_argument('--once', action='store_true')
    p.add_argument('--interval', type=float, default=1, help='파일 확인 간격(초)')
    p.add_argument('--heartbeat', type=float, default=10, help='상태 변화가 없어도 최신 상태를 보내는 간격(초)')
    a = p.parse_args()
    url = (a.site or a.url).rstrip('/')
    u = urlparse(url)
    if u.path or u.query or u.fragment or u.username:
        p.error('사이트 origin만 입력하세요.')
    if not (u.scheme == 'https' or u.scheme == 'http' and u.hostname in {'127.0.0.1', 'localhost', '::1'}):
        p.error('외부 서버에는 HTTPS 주소를 사용하세요.')
    secret = os.environ.get('PORCUPINE_API_TOKEN') or getpass.getpass('Python API 키 (숨김): ').strip()
    keys = json.loads(secret) if secret.startswith('{') else {'token': secret}
    token = keys['token']
    if a.site and keys.get('site_url') and keys['site_url'].rstrip('/') != url:
        p.error('키의 사이트 주소가 다릅니다.')
    headers = {'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'}
    if a.site and keys.get('site_access_token'):
        headers['OAI-Sites-Authorization'] = 'Bearer ' + keys['site_access_token']
    endpoint = url + ('/api/porcupine/live-state' if a.site else '/api/live-state')
    http = build_opener(NoCrossOrigin())
    last_data, last_sig, last_sent = None, None, 0.0
    failures, sent = 0, 0
    waiting_logged = False
    wait = max(0.2, a.interval)
    while True:
        try:
            wait = max(0.2, a.interval)
            data, doc = read_state(a.file)
            due = time.monotonic() - last_sent >= a.heartbeat
            changed = signature(doc) != last_sig
            if data != last_data and (changed or due or a.once):
                req = Request(endpoint, data=data, headers=headers, method='POST')
                accepted = True
                try:
                    with http.open(req, timeout=10) as r:
                        json.load(r)
                    sent += 1
                    if failures or sent == 1 or changed:
                        log('전송 완료 · seq %s · %s · %s' % (doc.get('seq'), '보임' if doc.get('visible') else '안 보임', (doc.get('analysis') or {}).get('status', '-')))
                    failures = 0
                except HTTPError as e:
                    if e.code == 409:
                        log('이미 저장됐거나 더 오래된 상태라 서버가 거절함(409) · 다음 상태를 기다림')
                    elif e.code in (400, 413):
                        log('서버가 상태 형식을 거절함(%d) · 카메라 프로그램 출력 확인 필요' % e.code)
                        if a.once:
                            raise SystemExit(1)
                    elif e.code in (401, 403):
                        failures += 1
                        accepted = False
                        wait = 30.0
                        log('전송 키 인증 실패(%d) · /connect에서 키를 다시 확인하세요 · 30초 뒤 재시도' % e.code)
                        if a.once:
                            raise SystemExit(1)
                    else:
                        raise
                if accepted:
                    last_data, last_sig, last_sent = data, signature(doc), time.monotonic()
            if a.once:
                return
        except KeyboardInterrupt:
            raise
        except FileNotFoundError:
            if not waiting_logged:
                log('상태 파일이 아직 없어요 · 영상 분석 프로그램이 첫 상태를 만들 때까지 기다림')
                waiting_logged = True
            if a.once:
                raise SystemExit(1)
            wait = max(0.2, a.interval)
        except (OSError, ValueError, URLError, HTTPError) as e:
            failures += 1
            wait = min(30.0, max(0.2, a.interval) * (2 ** min(failures, 5)))
            log('파일 또는 API 연결 확인 필요 · %s · %.0f초 뒤 재시도' % ('HTTP %d' % e.code if isinstance(e, HTTPError) else type(e).__name__, wait))
            if a.once:
                raise SystemExit(1)
        except Exception as e:
            failures += 1
            wait = 5.0
            log('예상하지 못한 오류 · %s · 계속 실행' % type(e).__name__)
            if a.once:
                raise SystemExit(1)
        time.sleep(wait)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
