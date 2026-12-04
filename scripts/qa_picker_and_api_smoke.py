"""Добить сборку ASSEMBLY->PACKED+PDF и smoke API/docs + RBAC scopes."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import django
import requests
from dotenv import load_dotenv

load_dotenv(ROOT / '.env')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'magictech_project.settings')
django.setup()

from users.models import ApiToken, AuthCredentials  # noqa: E402

BASE = 'http://127.0.0.1:8000'


def csrf(html: str) -> str:
    m = re.search(r'name=["\']csrfmiddlewaretoken["\'] value=["\']([^"\']+)', html)
    return m.group(1) if m else ''


def panel_login(email: str, password: str) -> requests.Session:
    s = requests.Session()
    r = s.get(f'{BASE}/panel/login/')
    s.post(
        f'{BASE}/panel/login/',
        data={'email': email, 'password': password, 'csrfmiddlewaretoken': csrf(r.text)},
        headers={'Referer': f'{BASE}/panel/login/'},
    )
    return s


def picker_complete() -> bool:
    admin = panel_login('admin@magtech.local', 'Admin123!')
    orders = admin.get(f'{BASE}/panel/orders/')
    oids = re.findall(r'/panel/orders/(\d+)/', orders.text)
    moved = None
    for oid in oids[:50]:
        od = admin.get(f'{BASE}/panel/orders/{oid}/')
        m = re.search(r'name="new_status"[\s\S]*?</select>', od.text)
        if not m:
            continue
        vals = [v for v in re.findall(r'<option[^>]+value="([^"]*)"', m.group(0)) if v]
        if 'ASSEMBLY' not in vals:
            continue
        admin.post(
            f'{BASE}/panel/orders/{oid}/',
            data={'csrfmiddlewaretoken': csrf(od.text), 'new_status': 'ASSEMBLY', 'reason': 'QA pick prep'},
            headers={'Referer': f'{BASE}/panel/orders/{oid}/'},
        )
        moved = oid
        break
    print('MOVED_ASSEMBLY', moved)
    if not moved:
        print('FAIL no order could move to ASSEMBLY')
        return False

    picker = panel_login('picker@magtech.local', 'Pick123!')
    picking = picker.get(f'{BASE}/panel/picking/')
    links = re.findall(r'/panel/orders/(\d+)/pick/', picking.text)
    print('PICK_LINKS', links[:5])
    if not links:
        print('FAIL picking empty after ASSEMBLY')
        return False
    oid = links[0]
    path = f'/panel/orders/{oid}/pick/'
    page = picker.get(f'{BASE}{path}')
    ids = re.findall(r'name="picked"[^>]*value="(\d+)"', page.text) or re.findall(
        r'value="(\d+)"[^>]*name="picked"', page.text
    )
    data = [('csrfmiddlewaretoken', csrf(page.text)), ('confirm', 'on')] + [('picked', i) for i in ids]
    r = picker.post(f'{BASE}{path}', data=data, headers={'Referer': f'{BASE}{path}'}, allow_redirects=True)
    inv = picker.get(f'{BASE}/panel/orders/{oid}/invoice.pdf')
    lab = picker.get(f'{BASE}/panel/orders/{oid}/label.pdf')
    ok = inv.content.startswith(b'%PDF') and lab.content.startswith(b'%PDF')
    print('PICK_RESULT', oid, 'items', len(ids), 'pdf_ok', ok, 'url', r.url)
    return ok


def api_smoke() -> bool:
    ok = True
    docs = requests.get(f'{BASE}/api/docs/', timeout=10)
    schema = requests.get(f'{BASE}/api/schema/', timeout=10)
    print('API_DOCS', docs.status_code, 'SCHEMA', schema.status_code, 'len', len(schema.content))
    if docs.status_code != 200 or schema.status_code != 200:
        ok = False

    # без токена - 401
    r = requests.get(f'{BASE}/api/v1/marketplace/stock/')
    print('NO_TOKEN', r.status_code)
    if r.status_code != 401:
        ok = False

    admin = AuthCredentials.objects.get(email='admin@magtech.local')
    picker = AuthCredentials.objects.get(email='picker@magtech.local')
    _, mp_key = ApiToken.issue(admin, 'qa-mp', ['marketplace', 'internal'])
    _, picker_key = ApiToken.issue(picker, 'qa-picker', ['internal'])

    # picker без marketplace scope - 403
    r = requests.get(
        f'{BASE}/api/v1/marketplace/stock/',
        headers={'Authorization': f'Token {picker_key}'},
    )
    print('PICKER_SCOPE', r.status_code, r.text[:120])
    if r.status_code != 403:
        ok = False

    # marketplace token - 200
    r = requests.get(
        f'{BASE}/api/v1/marketplace/stock/',
        headers={'Authorization': f'Token {mp_key}'},
    )
    print('MP_STOCK', r.status_code, 'count', len(r.json().get('results', [])) if r.status_code == 200 else None)
    if r.status_code != 200:
        ok = False

    # mobile token + catalog public
    cats = requests.get(f'{BASE}/api/v1/mobile/catalog/categories/')
    print('MOBILE_CATS', cats.status_code)
    if cats.status_code != 200:
        ok = False

    tok = requests.post(
        f'{BASE}/api/v1/mobile/auth/token/',
        json={'email': 'buyer@example.com', 'password': 'Buyer123!'},
    )
    print('MOBILE_AUTH', tok.status_code)
    if tok.status_code != 200:
        ok = False
    else:
        key = tok.json()['token']
        cart = requests.get(f'{BASE}/api/v1/mobile/cart/', headers={'Authorization': f'Token {key}'})
        print('MOBILE_CART', cart.status_code)
        if cart.status_code != 200:
            ok = False

    # webhook без подписи - 401/403
    body = json.dumps({'event': 'payment.succeeded', 'object': {'id': 'qa-fake', 'status': 'succeeded'}})
    wh = requests.post(
        f'{BASE}/api/v1/payments/yookassa/webhook/',
        data=body,
        headers={'Content-Type': 'application/json'},
    )
    print('WEBHOOK_NOSIG', wh.status_code)
    if wh.status_code not in (400, 401, 403):
        ok = False

    secret = os.getenv('YOOKASSA_WEBHOOK_SECRET', '')
    if secret:
        sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
        wh2 = requests.post(
            f'{BASE}/api/v1/payments/yookassa/webhook/',
            data=body,
            headers={'Content-Type': 'application/json', 'X-Signature': sig},
        )
        print('WEBHOOK_SIGNED_UNKNOWN', wh2.status_code, wh2.text[:160])
        # неизвестный платеж -> 4xx, не 500
        if wh2.status_code >= 500:
            ok = False

    # security suite уже покрыт manage.py test; здесь сверка ключевых HTTP-кодов
    return ok


def main() -> int:
    pick_ok = picker_complete()
    api_ok = api_smoke()
    print('SUMMARY', 'picker', pick_ok, 'api', api_ok)
    return 0 if pick_ok and api_ok else 1


if __name__ == '__main__':
    sys.exit(main())
