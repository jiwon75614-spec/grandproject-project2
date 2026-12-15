#!/usr/bin/env python3
"""Wander to Wonder visibility client/test console. Python 3.9+, standard library only."""
import argparse
import getpass
import json
import os
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, HTTPRedirectHandler, build_opener

DEFAULT_URL = 'https://wander-to-wonder-seoul.gladswift1024.chatgpt.site'
ANIMALS = {
    'african_porcupine': '아프리카포큐파인',
    'japanese_macaque': '일본원숭이',
    'rock_hyrax': '바위너구리',
}
STATES = ('VISIBLE', 'HIDDEN', 'UNKNOWN')


class VisibilityError(RuntimeError):
    pass


class SameOriginRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlparse(req.full_url), urlparse(newurl)
        if (old.scheme, old.netloc) != (new.scheme, new.netloc):
            raise VisibilityError('다른 사이트로의 리디렉션을 거부했습니다. 사이트 주소를 확인하세요.')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class WanderVisibilityClient:
    def __init__(self, token, base_url=DEFAULT_URL):
        self.base_url = base_url.rstrip('/')
        parsed = urlparse(self.base_url)
        if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')):
            raise ValueError('HTTPS 사이트 주소를 사용하세요.')
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('사이트 origin만 입력하세요. 인증정보를 주소에 넣지 마세요.')
        self._site_token = os.environ.get('WANDER_SITE_ACCESS_TOKEN')
        if token and token.startswith('{'):
            try:
                credentials = json.loads(token)
                expected_origin = credentials.get('site_url')
                if expected_origin and self.base_url != expected_origin.rstrip('/'):
                    raise ValueError('연결 키와 사이트 주소가 다릅니다. 키를 다른 사이트로 보내지 않습니다.')
                self._site_token = credentials.get('site_access_token') or self._site_token
                token = credentials['token']
            except (KeyError, TypeError, json.JSONDecodeError):
                raise ValueError('복사한 연결 키 전체를 그대로 붙여 넣으세요.') from None
        if not isinstance(token, str) or not token or '\n' in token or '\r' in token:
            raise ValueError('전송 키가 비어 있거나 올바르지 않습니다.')
        self._token = token
        self._opener = build_opener(SameOriginRedirect())

    def _request(self, path, payload=None):
        headers = {'Accept': 'application/json', 'Cache-Control': 'no-cache'}
        if self._site_token:
            headers['OAI-Sites-Authorization'] = 'Bearer ' + self._site_token
        body = None
        if payload is not None:
            headers.update({'Authorization': 'Bearer ' + self._token, 'Content-Type': 'application/json'})
            body = json.dumps(payload).encode('utf-8')
        req = Request(self.base_url + path, data=body, headers=headers, method='POST' if payload is not None else 'GET')
        try:
            with self._opener.open(req, timeout=15) as response:
                if 'application/json' not in response.headers.get('Content-Type', ''):
                    raise VisibilityError('JSON API가 아닌 응답을 받았습니다. 사이트 로그인/주소를 확인하세요.')
                return json.load(response)
        except HTTPError as exc:
            try:
                detail = json.load(exc).get('error', 'REQUEST_FAILED')
            except (ValueError, AttributeError):
                detail = 'REQUEST_FAILED'
            hints = {401: '전송 키를 다시 복사해 주세요.', 403: '사이트 접근 권한을 확인하세요.',
                     409: '더 최신 데이터가 이미 저장됐습니다. 현재 시각으로 다시 보내세요.',
                     503: '서버 저장소/전송 키 설정 또는 연결을 확인하세요.'}
            raise VisibilityError('HTTP %s · %s · %s' % (exc.code, str(detail)[:120], hints.get(exc.code, '입력값을 확인하세요.'))) from None
        except (URLError, TimeoutError) as exc:
            raise VisibilityError('서버에 연결하지 못했습니다. 인터넷 연결을 확인하고 다시 시도하세요.') from None

    def send_visibility(self, animal_id, state, mode='test', confidence=None, observed_at=None):
        if animal_id not in ANIMALS:
            raise ValueError('지원하지 않는 animal_id입니다.')
        state = state.upper()
        if state == 'INVISIBLE':
            state = 'HIDDEN'
        if state not in STATES or mode not in ('test', 'live'):
            raise ValueError('상태는 VISIBLE/HIDDEN/UNKNOWN, mode는 test/live를 사용하세요.')
        payload = {'animal_id': animal_id, 'visibility': state, 'mode': mode,
                   'observed_at': observed_at or datetime.now(timezone.utc).isoformat()}
        if confidence is not None:
            payload['confidence'] = confidence
        return self._request('/api/visibility', payload)

    def read_states(self):
        data = self._request('/api/animals')
        return {a['animal_id']: a for a in data['animals'] if a['animal_id'] in ANIMALS}


def send_and_check(client, ids, state, mode):
    for animal_id in ids:
        result = client.send_visibility(animal_id, state, mode=mode)
        print('%s → %s · 서버 저장 완료 (%s)' % (ANIMALS[animal_id], result['state'], result['last_updated']), flush=True)
    shared = client.read_states()
    expected = 'INVISIBLE' if state == 'HIDDEN' else state
    for animal_id in ids:
        if shared[animal_id]['visibility'] != expected:
            raise VisibilityError('서버 재조회 결과가 다릅니다. 더 최신 데이터나 live 데이터 만료 여부를 확인하세요.')
    print('독립 GET 재조회 일치 · 열어둔 지도에 약 2초 이내 반영됩니다.', flush=True)


def interactive(client, mode):
    keys = list(ANIMALS)
    print('\n1 아프리카포큐파인 / 2 일본원숭이 / 3 바위너구리 / A 전체 / Q 종료')
    while True:
        choice = input('\n동물 선택: ').strip().lower()
        if choice in ('q', 'quit', 'exit'):
            return
        ids = keys if choice in ('a', 'all') else [keys[int(choice)-1]] if choice in ('1', '2', '3') else [choice] if choice in ANIMALS else None
        if not ids:
            print('1, 2, 3 또는 A를 입력하세요.')
            continue
        value = input('상태 (1 VISIBLE / 2 HIDDEN / 3 UNKNOWN): ').strip().upper()
        state = {'1': 'VISIBLE', '2': 'HIDDEN', '3': 'UNKNOWN', 'INVISIBLE': 'HIDDEN'}.get(value, value)
        if state not in STATES:
            print('VISIBLE, HIDDEN 또는 UNKNOWN을 입력하세요.')
            continue
        try:
            send_and_check(client, ids, state, mode)
        except VisibilityError as exc:
            print(str(exc), file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description='외부 Python → Wander to Wonder 가시성 업데이트 시험')
    parser.add_argument('--url', default=os.environ.get('WANDER_SITE_URL', DEFAULT_URL))
    parser.add_argument('--animal', choices=ANIMALS)
    parser.add_argument('--all', action='store_true', help='세 동물 모두 변경')
    parser.add_argument('--state', choices=STATES)
    parser.add_argument('--mode', choices=('test', 'live'), default='test', help='test: 다음 변경까지 유지 / live: 90초 후 관측 만료')
    parser.add_argument('--cycle', action='store_true', help='VISIBLE → HIDDEN → UNKNOWN 반복')
    parser.add_argument('--cycles', type=int, default=0, help='반복 횟수, 0이면 Ctrl+C까지 반복')
    parser.add_argument('--interval', type=float, default=8, help='순환 상태 사이 간격(초), 2 이상')
    args = parser.parse_args(argv)
    if args.interval < 2 or args.cycles < 0:
        parser.error('--interval은 2 이상, --cycles는 0 이상이어야 합니다.')
    if args.animal and args.all:
        parser.error('--animal과 --all 중 하나만 사용하세요.')
    if not args.cycle and (bool(args.state) != bool(args.animal or args.all)):
        parser.error('--state와 --animal 또는 --all을 함께 입력하세요.')
    if args.cycle and args.state:
        parser.error('--cycle과 --state는 함께 사용하지 마세요.')
    print('사이트: ' + args.url, flush=True)
    token = os.environ.get('WANDER_API_TOKEN') or os.environ.get('AI_WRITE_TOKEN')
    if not token:
        print('전송 키 복사: ' + args.url.rstrip('/') + '/connect', flush=True)
        token = getpass.getpass('전송 키 붙여넣기 (입력 내용은 표시되지 않음): ').strip()
    client = WanderVisibilityClient(token, args.url)
    ids = [args.animal] if args.animal else list(ANIMALS)
    if args.cycle:
        cycle = 0
        while args.cycles == 0 or cycle < args.cycles:
            for index, state in enumerate(STATES):
                send_and_check(client, ids, state, args.mode)
                if index < 2 or args.cycles == 0 or cycle + 1 < args.cycles:
                    time.sleep(args.interval)
            cycle += 1
    elif args.state:
        send_and_check(client, ids, args.state, args.mode)
    else:
        interactive(client, args.mode)


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\n종료했습니다. 마지막 test 상태는 서버에 유지됩니다.')
    except (VisibilityError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
