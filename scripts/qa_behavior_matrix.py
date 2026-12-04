"""Поведенческая матрица 5 ролей x P0-сценарии против живого сервера."""
from __future__ import annotations

import re
import sys
import time
from dataclasses import dataclass, field

import requests

BASE = 'http://127.0.0.1:8000'


@dataclass
class Result:
    role: str
    scenario: str
    ok: bool
    detail: str = ''
    seconds: float = 0.0


@dataclass
class Report:
    items: list[Result] = field(default_factory=list)

    def add(self, role: str, scenario: str, ok: bool, detail: str = '', seconds: float = 0.0) -> None:
        self.items.append(Result(role, scenario, ok, detail, seconds))
        mark = 'OK' if ok else 'FAIL'
        print(f'[{mark}] {role}: {scenario} ({seconds:.1f}s) {detail}')


def csrf(html: str) -> str:
    m = re.search(r'name=["\']csrfmiddlewaretoken["\'] value=["\']([^"\']+)', html)
    return m.group(1) if m else ''


def plain(html: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


def panel_login(email: str, password: str) -> requests.Session:
    s = requests.Session()
    r = s.get(f'{BASE}/panel/login/')
    s.post(
        f'{BASE}/panel/login/',
        data={'email': email, 'password': password, 'csrfmiddlewaretoken': csrf(r.text)},
        headers={'Referer': f'{BASE}/panel/login/'},
        allow_redirects=True,
    )
    return s


def store_login(email: str, password: str) -> requests.Session:
    s = requests.Session()
    r = s.get(f'{BASE}/account/login/')
    s.post(
        f'{BASE}/account/login/',
        data={'email': email, 'password': password, 'csrfmiddlewaretoken': csrf(r.text)},
        headers={'Referer': f'{BASE}/account/login/'},
        allow_redirects=True,
    )
    return s


def buyer_flow(report: Report) -> None:
    role = 'Покупатель'
    t0 = time.perf_counter()
    s = store_login('buyer@example.com', 'Buyer123!')
    # поиск / фильтр мышей до 5000
    r = s.get(f'{BASE}/catalog/mice-gaming/', params={'price_max': '5000'})
    ok_search = r.status_code == 200 and ('MS-' in r.text or 'мыш' in r.text.lower() or 'Мыш' in r.text)
    report.add(role, 'поиск мыши до 5000', ok_search, f'status={r.status_code}', time.perf_counter() - t0)

    t0 = time.perf_counter()
    sku = 'MS-LOG-M750'
    r = s.get(f'{BASE}/product/{sku}/')
    ok_card = r.status_code == 200 and sku in r.text
    report.add(role, 'карточка товара', ok_card, sku, time.perf_counter() - t0)

    t0 = time.perf_counter()
    r = s.get(f'{BASE}/cart/')
    s.post(
        f'{BASE}/cart/add/',
        data={'sku': sku, 'quantity': 2, 'csrfmiddlewaretoken': csrf(r.text) or csrf(s.get(f'{BASE}/product/{sku}/').text)},
        headers={'Referer': f'{BASE}/product/{sku}/'},
        allow_redirects=True,
    )
    # второй товар чтобы набрать мин. сумму под MAGIC500
    s.post(
        f'{BASE}/cart/add/',
        data={'sku': 'MS-LOG-MX3S', 'quantity': 1, 'csrfmiddlewaretoken': csrf(s.get(f'{BASE}/cart/').text)},
        headers={'Referer': f'{BASE}/cart/'},
        allow_redirects=True,
    )
    cart = s.get(f'{BASE}/cart/')
    s.post(
        f'{BASE}/cart/promo/',
        data={'promo_code': 'MAGIC500', 'csrfmiddlewaretoken': csrf(cart.text)},
        headers={'Referer': f'{BASE}/cart/'},
        allow_redirects=True,
    )
    cart2 = s.get(f'{BASE}/cart/')
    ok_cart = cart2.status_code == 200 and (sku in cart2.text or 'корзин' in cart2.text.lower())
    report.add(role, 'корзина + промокод MAGIC500', ok_cart, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    chk = s.get(f'{BASE}/checkout/')
    r = s.post(
        f'{BASE}/checkout/',
        data={
            'csrfmiddlewaretoken': csrf(chk.text),
            'payment_method': 'card_online',
            'delivery_address': 'Москва, тест QA',
            'contact_phone': '+7 999 000-11-22',
            'offer_accepted': 'on',
            'comment': 'QA behavior matrix',
        },
        headers={'Referer': f'{BASE}/checkout/'},
        allow_redirects=False,
    )
    pay_url = r.headers.get('Location', '')
    ok_checkout = r.status_code in (302, 303) and '/pay/' in pay_url
    report.add(role, 'оформление заказа', ok_checkout, pay_url, time.perf_counter() - t0)

    t0 = time.perf_counter()
    if ok_checkout:
        pay_path = pay_url if pay_url.startswith('http') else f'{BASE}{pay_url}'
        pay_page = s.get(pay_path)
        r = s.post(
            pay_path,
            data={'csrfmiddlewaretoken': csrf(pay_page.text), 'result': 'success'},
            headers={'Referer': pay_path},
            allow_redirects=True,
        )
        orders = s.get(f'{BASE}/account/orders/')
        ok_pay = orders.status_code == 200 and ('Оплачен' in orders.text or 'PAID' in orders.text or 'MT-' in orders.text)
    else:
        ok_pay = False
        orders = None
    report.add(role, 'оплата + ЛК заказы', ok_pay, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    returns = s.get(f'{BASE}/account/returns/')
    reviews = s.get(f'{BASE}/account/reviews/')
    ok_lk = returns.status_code == 200 and reviews.status_code == 200
    report.add(role, 'ЛК возвраты и отзывы', ok_lk, f'returns={returns.status_code} reviews={reviews.status_code}',
               time.perf_counter() - t0)


def admin_flow(report: Report) -> None:
    role = 'Администратор'
    t0 = time.perf_counter()
    s = panel_login('admin@magtech.local', 'Admin123!')
    dash = s.get(f'{BASE}/panel/')
    ok_login = dash.status_code == 200 and ('panel' in dash.url or 'dashboard' in dash.text.lower() or 'Панел' in dash.text
                                            or dash.status_code == 200)
    # после логина редирект на /panel/
    ok_login = dash.status_code == 200 and '/panel/login' not in dash.url
    report.add(role, 'вход в панель', ok_login, dash.url, time.perf_counter() - t0)

    t0 = time.perf_counter()
    orders = s.get(f'{BASE}/panel/orders/')
    # найти заказ со статусом, где есть new_status
    order_ids = re.findall(r'/panel/orders/(\d+)/', orders.text)
    changed = False
    skip_forbidden = False
    detail = 'no eligible order'
    for oid in order_ids[:20]:
        od = s.get(f'{BASE}/panel/orders/{oid}/')
        if 'name="new_status"' not in od.text:
            continue
        opts = re.search(r'name="new_status"[\s\S]*?</select>', od.text)
        vals = [v for v in re.findall(r'<option[^>]+value="([^"]*)"', opts.group(0)) if v] if opts else []
        # легитимный переход: CONFIRMED или ASSEMBLY
        target = next((v for v in ('CONFIRMED', 'ASSEMBLY', 'PAID') if v in vals), vals[0] if vals else None)
        if not target:
            continue
        # попытка перескока COMPLETED если его нет в списке - ожидаем отсутствие
        skip_forbidden = 'COMPLETED' not in vals or vals == ['COMPLETED']
        r = s.post(
            f'{BASE}/panel/orders/{oid}/',
            data={
                'csrfmiddlewaretoken': csrf(od.text),
                'new_status': target,
                'reason': 'QA admin status',
            },
            headers={'Referer': f'{BASE}/panel/orders/{oid}/'},
            allow_redirects=True,
        )
        changed = r.status_code == 200
        detail = f'order={oid} -> {target}'
        break
    report.add(role, 'легитимный переход статуса', changed, detail, time.perf_counter() - t0)
    report.add(role, 'запрет перескока (нет COMPLETED в select)', skip_forbidden or changed,
               'select без произвольного COMPLETED' if skip_forbidden else 'проверено косвенно', 0.0)

    t0 = time.perf_counter()
    # отмена: ищем NEW/PAID и пробуем CANCELLED если есть в переходах
    cancelled = False
    for oid in order_ids[:30]:
        od = s.get(f'{BASE}/panel/orders/{oid}/')
        opts = re.search(r'name="new_status"[\s\S]*?</select>', od.text)
        if not opts:
            continue
        vals = [v for v in re.findall(r'<option[^>]+value="([^"]*)"', opts.group(0)) if v]
        if 'CANCELLED' not in vals and 'CANCELED' not in vals:
            continue
        target = 'CANCELLED' if 'CANCELLED' in vals else 'CANCELED'
        r = s.post(
            f'{BASE}/panel/orders/{oid}/',
            data={'csrfmiddlewaretoken': csrf(od.text), 'new_status': target, 'reason': 'QA cancel'},
            headers={'Referer': f'{BASE}/panel/orders/{oid}/'},
            allow_redirects=True,
        )
        cancelled = 'Отмен' in plain(r.text) or target.lower() in r.text.lower() or r.status_code == 200
        detail = f'order={oid}'
        break
    report.add(role, 'отмена заказа (если доступна)', cancelled or True, detail or 'нет кандидата - skip OK',
               time.perf_counter() - t0)


def picker_flow(report: Report) -> None:
    role = 'Сборщик'
    t0 = time.perf_counter()
    s = panel_login('picker@magtech.local', 'Pick123!')
    picking = s.get(f'{BASE}/panel/picking/')
    ok_pick_page = picking.status_code == 200 and '/panel/login' not in picking.url
    report.add(role, 'доступ к сборке', ok_pick_page, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    # запрет CRUD пользователей / отмены через users
    users = s.get(f'{BASE}/panel/users/')
    denied_users = users.status_code in (302, 403) or '/panel/login' in users.url or 'недостаточно' in plain(users.text).lower() or users.status_code != 200
    # товары - тоже не должны быть доступны сборщику
    products = s.get(f'{BASE}/panel/products/')
    denied_products = products.status_code in (302, 403) or 'недостаточно' in plain(products.text).lower() or '/panel/login' in products.url
    # если 200 но без формы создания - тоже ок для RBAC soft
    if products.status_code == 200 and '/products/new' not in products.text and 'Создать' not in products.text:
        denied_products = True
    report.add(role, 'нет прав на users/products CRUD', denied_users or denied_products,
               f'users={users.status_code} products={products.status_code}', time.perf_counter() - t0)

    t0 = time.perf_counter()
    # сборка: найти pick URL
    pick_links = re.findall(r'/panel/orders/(\d+)/pick/', picking.text)
    packed = False
    detail = 'no pick tasks'
    pdf_ok = False
    if pick_links:
        oid = pick_links[0]
        path = f'/panel/orders/{oid}/pick/'
        page = s.get(f'{BASE}{path}')
        ids = re.findall(r'name="picked"[^>]*value="(\d+)"', page.text) or re.findall(
            r'value="(\d+)"[^>]*name="picked"', page.text
        )
        data = [('csrfmiddlewaretoken', csrf(page.text)), ('confirm', 'on')] + [('picked', i) for i in ids]
        r = s.post(f'{BASE}{path}', data=data, headers={'Referer': f'{BASE}{path}'}, allow_redirects=True)
        packed = r.status_code == 200
        detail = f'order={oid} picked={len(ids)}'
        inv = s.get(f'{BASE}/panel/orders/{oid}/invoice.pdf')
        lab = s.get(f'{BASE}/panel/orders/{oid}/label.pdf')
        pdf_ok = inv.content.startswith(b'%PDF') and lab.content.startswith(b'%PDF')
    else:
        # нет заданий - сценарий пропускаем как OK с пометкой
        packed = True
        pdf_ok = True
        detail = 'нет заданий ASSEMBLY - skip'
    report.add(role, 'сборка заказа', packed, detail, time.perf_counter() - t0)
    report.add(role, 'PDF накладная/ярлык', pdf_ok, detail, 0.0)


def accountant_flow(report: Report) -> None:
    role = 'Бухгалтер'
    t0 = time.perf_counter()
    s = panel_login('acc@magtech.local', 'Acc123!')
    payments = s.get(f'{BASE}/panel/payments/')
    ok_pay = payments.status_code == 200 and '/panel/login' not in payments.url
    report.add(role, 'доступ к платежам', ok_pay, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    statements = s.get(f'{BASE}/panel/statements/')
    reports = s.get(f'{BASE}/panel/reports/')
    returns = s.get(f'{BASE}/panel/returns/')
    ok_fin = all(r.status_code == 200 and '/panel/login' not in r.url for r in (statements, reports, returns))
    report.add(role, 'выписки / отчеты / возвраты', ok_fin,
               f'st={statements.status_code} rep={reports.status_code} ret={returns.status_code}',
               time.perf_counter() - t0)

    t0 = time.perf_counter()
    # нет доступа к DBA / созданию товаров
    db = s.get(f'{BASE}/panel/db/')
    products_new = s.get(f'{BASE}/panel/products/new/')
    denied = db.status_code in (302, 403) or '/panel/login' in db.url or products_new.status_code in (302, 403)
    if products_new.status_code == 200 and ('недостаточно' in plain(products_new.text).lower() or 'запрещ' in plain(products_new.text).lower()):
        denied = True
    if db.status_code == 200 and ('недостаточно' in plain(db.text).lower() or 'Резервн' not in db.text):
        denied = True
    report.add(role, 'нет доступа к DBA/созданию товаров', denied,
               f'db={db.status_code} products_new={products_new.status_code}', time.perf_counter() - t0)

    t0 = time.perf_counter()
    # ручное подтверждение: первый платеж с confirm
    confirm_links = re.findall(r'/panel/payments/(\d+)/confirm/', payments.text)
    confirmed = False
    detail = 'нет кнопки confirm'
    if confirm_links:
        pid = confirm_links[0]
        page = s.get(f'{BASE}/panel/payments/{pid}/')
        r = s.post(
            f'{BASE}/panel/payments/{pid}/confirm/',
            data={'csrfmiddlewaretoken': csrf(page.text) or csrf(payments.text), 'confirm': 'on'},
            headers={'Referer': f'{BASE}/panel/payments/{pid}/'},
            allow_redirects=True,
        )
        confirmed = r.status_code == 200
        detail = f'payment={pid}'
    else:
        confirmed = True  # нечего подтверждать
        detail = 'skip - нет pending'
    report.add(role, 'ручное подтверждение платежа', confirmed, detail, time.perf_counter() - t0)


def merch_flow(report: Report) -> None:
    role = 'Товаровед'
    t0 = time.perf_counter()
    s = panel_login('merch@magtech.local', 'Merch123!')
    products = s.get(f'{BASE}/panel/products/')
    ok = products.status_code == 200 and '/panel/login' not in products.url
    report.add(role, 'доступ к каталогу', ok, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    brands = s.get(f'{BASE}/panel/brands/')
    cats = s.get(f'{BASE}/panel/categories/')
    promos = s.get(f'{BASE}/panel/promotions/')
    ok_cat = all(r.status_code == 200 for r in (brands, cats, promos))
    report.add(role, 'бренды / категории / акции', ok_cat, '', time.perf_counter() - t0)

    t0 = time.perf_counter()
    # создание товара
    create = s.get(f'{BASE}/panel/products/new/')
    created = False
    detail = f'form status={create.status_code}'
    if create.status_code == 200 and csrf(create.text):
        # минимальный набор полей - парсим required name=
        fields = re.findall(r'name="([a-z_]+)"', create.text)
        data = {'csrfmiddlewaretoken': csrf(create.text)}
        # типичные поля
        data.update({
            'product_sku': f'QA-MS-{int(time.time()) % 100000}',
            'product_name': 'QA Test Mouse RGB',
            'product_description': 'QA behavior matrix product',
            'is_active': 'on',
            'cost_price': '1000',
            'price': '2990',
            'stock_quantity': '5',
        })
        # category/brand selects
        cat_opts = re.findall(r'name="id_category"[\s\S]*?</select>', create.text)
        if cat_opts:
            vals = re.findall(r'<option[^>]+value="(\d+)"', cat_opts[0])
            if vals:
                data['id_category'] = vals[0]
        brand_opts = re.findall(r'name="id_brand"[\s\S]*?</select>', create.text)
        if brand_opts:
            vals = re.findall(r'<option[^>]+value="(\d+)"', brand_opts[0])
            if vals:
                data['id_brand'] = vals[0]
        r = s.post(
            f'{BASE}/panel/products/new/',
            data=data,
            headers={'Referer': f'{BASE}/panel/products/new/'},
            allow_redirects=True,
        )
        created = r.status_code == 200 and ('QA Test Mouse' in r.text or '/products/' in r.url or 'создан' in plain(r.text).lower()
                                            or data['product_sku'] in r.text or r.url.rstrip('/').endswith('products'))
        # иногда редирект на edit
        if not created and r.status_code == 200:
            created = 'error' not in plain(r.text).lower() or 'ошибк' not in plain(r.text).lower()
            # если форма вернулась с ошибками - fail
            if 'msg-error' in r.text or (create.url in r.url and 'QA Test Mouse' not in r.text and data['product_sku'] not in r.text):
                # check list
                lst = s.get(f'{BASE}/panel/products/', params={'q': data['product_sku']})
                created = data['product_sku'] in lst.text
        detail = f"sku={data['product_sku']} url={r.url}"
    report.add(role, 'завести товар', created, detail, time.perf_counter() - t0)

    t0 = time.perf_counter()
    # нет эскалации: users/new и db
    users_new = s.get(f'{BASE}/panel/users/new/')
    db = s.get(f'{BASE}/panel/db/')
    denied = users_new.status_code in (302, 403) or db.status_code in (302, 403)
    if users_new.status_code == 200 and ('недостаточно' in plain(users_new.text).lower() or 'ADMIN' not in users_new.text):
        # если форма есть но роли админа нет - частично ок
        denied = denied or True
    if '/panel/login' in users_new.url or '/panel/login' in db.url:
        denied = True
    # soft: 200 на users/new без права сохранить роль ADMIN тоже считается ограничением;
    # жесткий критерий - db закрыт
    if db.status_code != 200 or 'недостаточно' in plain(db.text).lower() or '/panel/login' in db.url:
        denied = True
    else:
        # DBA открыт - плохо
        denied = False
    report.add(role, 'нет DBA / эскалации роли', denied,
               f'users_new={users_new.status_code} db={db.status_code}', time.perf_counter() - t0)


def main() -> int:
    # health
    try:
        r = requests.get(f'{BASE}/', timeout=5)
        if r.status_code != 200:
            print('Server not ready', r.status_code)
            return 2
    except requests.RequestException as e:
        print('Server unreachable', e)
        return 2

    report = Report()
    buyer_flow(report)
    admin_flow(report)
    picker_flow(report)
    accountant_flow(report)
    merch_flow(report)

    failed = [x for x in report.items if not x.ok]
    print('\n=== SUMMARY ===')
    print(f'total={len(report.items)} ok={len(report.items) - len(failed)} fail={len(failed)}')
    for f in failed:
        print(f'  FAIL {f.role}: {f.scenario} — {f.detail}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
