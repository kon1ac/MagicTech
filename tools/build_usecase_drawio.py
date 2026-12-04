# -*- coding: utf-8 -*-
"""Диаграмма прецедентов MagicTech: 5 ролей, корректные include/extend/generalization."""
from pathlib import Path

OUT = Path(
    r"C:\Users\kostu\OneDrive\Рабочий стол\чЁНАХУ\шарага\4 курс\Курсач"
    r"\Схемы\диаграмма прецедентов.drawio"
)

# 5 ролей задания
actors = [
    ("a_merch", "Товаровед", 30, 90),
    ("a_buyer", "Покупатель", 30, 320),
    ("a_pick", "Сборщик заказов", 30, 560),
    ("a_acc", "Бухгалтер", 1280, 200),
    ("a_admin", "Администратор БД", 1280, 520),
]

# Прецеденты: компактная сетка внутри границы системы (x=260..1180)
ucs = [
    # ряд 1 - общий доступ / безопасность
    ("uc_auth", "Авторизоваться", 520, 40, 170, 42),
    ("uc_rights", "Проверить права доступа", 760, 40, 200, 42),
    # ряд 2 - витрина
    ("uc_cat", "Просматривать каталог", 340, 120, 200, 42),
    ("uc_cart", "Управлять корзиной", 580, 120, 180, 42),
    ("uc_promo", "Применить промокод", 820, 120, 180, 42),
    # ряд 3 - заказ
    ("uc_checkout", "Оформить заказ", 420, 210, 180, 46),
    ("uc_total", "Рассчитать итог заказа", 660, 210, 200, 46),
    ("uc_pay", "Оплатить заказ онлайн", 920, 210, 180, 46),
    # ряд 4 - после покупки
    ("uc_orders", "Просматривать заказы", 340, 300, 190, 42),
    ("uc_review", "Оставить отзыв", 580, 300, 160, 42),
    ("uc_return", "Оформить возврат", 800, 300, 170, 42),
    # ряд 5 - каталог (generalization)
    ("uc_catalog", "Вести каталог", 560, 390, 170, 46),
    ("uc_products", "Управлять товарами", 340, 470, 190, 42),
    ("uc_prices", "Управлять ценами и акциями", 580, 470, 220, 42),
    ("uc_import", "Импортировать данные", 860, 470, 190, 42),
    # ряд 6 - склад / сборка
    ("uc_pick", "Собирать заказ", 360, 560, 170, 46),
    ("uc_writeoff", "Списать остатки", 580, 560, 170, 46),
    ("uc_docs", "Печатать документы сборки", 800, 560, 210, 46),
    ("uc_invoice", "Печатать накладную", 740, 640, 170, 40),
    ("uc_label", "Печатать ярлык", 960, 640, 150, 40),
    # ряд 7 - финансы / админ
    ("uc_finance", "Управлять платежами", 360, 730, 190, 42),
    ("uc_reports", "Формировать отчеты", 600, 730, 180, 42),
    ("uc_users", "Управлять пользователями", 360, 820, 210, 42),
    ("uc_backup", "Выполнять backup / restore", 620, 820, 210, 42),
    ("uc_audit", "Просматривать журнал аудита", 880, 820, 210, 42),
    ("uc_pii", "Расшифровывать ПДн", 880, 730, 180, 42),
]

# Ассоциации: только осмысленные для роли
assoc = [
    (
        "a_buyer",
        [
            "uc_auth",
            "uc_cat",
            "uc_cart",
            "uc_checkout",
            "uc_pay",
            "uc_orders",
            "uc_review",
            "uc_return",
        ],
    ),
    (
        "a_merch",
        [
            "uc_auth",
            "uc_cat",
            "uc_catalog",
            "uc_import",
        ],
    ),
    (
        "a_pick",
        [
            "uc_auth",
            "uc_pick",
            "uc_docs",
        ],
    ),
    (
        "a_acc",
        [
            "uc_auth",
            "uc_orders",
            "uc_finance",
            "uc_return",
            "uc_reports",
        ],
    ),
    (
        "a_admin",
        [
            "uc_auth",
            "uc_users",
            "uc_backup",
            "uc_audit",
            "uc_pii",
            "uc_reports",
            "uc_import",
        ],
    ),
]

# <<include>>: базовый --> включаемый
includes = [
    ("uc_checkout", "uc_auth"),
    ("uc_checkout", "uc_total"),
    ("uc_pick", "uc_auth"),
    ("uc_pick", "uc_writeoff"),
    ("uc_import", "uc_rights"),
    ("uc_users", "uc_rights"),
    ("uc_backup", "uc_rights"),
    ("uc_pii", "uc_rights"),
    ("uc_finance", "uc_rights"),
    ("uc_catalog", "uc_rights"),
]

# <<extend>>: расширение --> базовый
extends = [
    ("uc_promo", "uc_cart"),
    ("uc_pay", "uc_checkout"),
    ("uc_review", "uc_orders"),
    ("uc_return", "uc_orders"),
    ("uc_pii", "uc_users"),
]

# generalization: частный --> общий (стрелка к родителю)
generalizations = [
    ("uc_products", "uc_catalog"),
    ("uc_prices", "uc_catalog"),
    ("uc_invoice", "uc_docs"),
    ("uc_label", "uc_docs"),
]


def esc(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def edge(eid: int, src: str, dst: str, style: str, value: str = "") -> str:
    val = f' value="{value}"' if value else ""
    return (
        f'<mxCell id="e{eid}" edge="1" parent="1" source="{src}" target="{dst}" '
        f'style="{style}"{val}><mxGeometry relative="1" as="geometry" /></mxCell>'
    )


def main() -> None:
    cells: list[str] = []
    cells.append('<mxCell id="0" />')
    cells.append('<mxCell id="1" parent="0" />')

    cells.append(
        '<mxCell id="title" parent="1" style="text;html=1;strokeColor=none;fillColor=none;'
        'align=center;verticalAlign=middle;fontSize=16;fontStyle=1;fontFamily=Helvetica;" '
        f'value="{esc("Диаграмма прецедентов ИС MagicTech")}" vertex="1">'
        '<mxGeometry x="420" y="-45" width="520" height="30" as="geometry" /></mxCell>'
    )
    cells.append(
        '<mxCell id="sys" parent="1" style="rounded=0;whiteSpace=wrap;html=1;verticalAlign=top;'
        'fontSize=13;fontStyle=1;fillColor=#ffffff;strokeColor=#000000;fontColor=#000000;'
        'fontFamily=Helvetica;container=0;" '
        f'value="{esc("Информационная система MagicTech")}" vertex="1">'
        '<mxGeometry x="250" y="10" width="960" height="880" as="geometry" /></mxCell>'
    )

    legend = (
        "Связи:<br/>"
        "&lt;&lt;include&gt;&gt; - обязательное включение<br/>"
        "&lt;&lt;extend&gt;&gt; - расширение<br/>"
        "generalization - наследование прецедентов"
    )
    cells.append(
        '<mxCell id="leg" parent="1" style="rounded=0;whiteSpace=wrap;html=1;align=left;'
        'verticalAlign=top;fontSize=11;fontFamily=Helvetica;fillColor=#ffffff;strokeColor=#000000;" '
        f'value="{esc(legend)}" vertex="1">'
        '<mxGeometry x="20" y="720" width="210" height="90" as="geometry" /></mxCell>'
    )

    actor_style = (
        "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;"
        "outlineConnect=0;fillColor=#ffffff;strokeColor=#000000;fontColor=#000000;"
        "fontSize=12;fontFamily=Helvetica;"
    )
    uc_style = (
        "ellipse;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#000000;"
        "fontColor=#000000;fontSize=11;fontFamily=Helvetica;"
    )

    for aid, label, x, y in actors:
        cells.append(
            f'<mxCell id="{aid}" parent="1" style="{actor_style}" value="{esc(label)}" vertex="1">'
            f'<mxGeometry x="{x}" y="{y}" width="40" height="70" as="geometry" /></mxCell>'
        )

    for uid, label, x, y, w, h in ucs:
        cells.append(
            f'<mxCell id="{uid}" parent="1" style="{uc_style}" value="{esc(label)}" vertex="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" /></mxCell>'
        )

    actor_x = {a[0]: a[2] for a in actors}
    eid = 0

    # Прямые линии без ортогональных изломов
    assoc_left = (
        "endArrow=none;html=1;rounded=0;strokeColor=#000000;"
        "edgeStyle=none;curved=0;exitX=1;exitY=0.5;entryX=0;entryY=0.5;"
    )
    assoc_right = (
        "endArrow=none;html=1;rounded=0;strokeColor=#000000;"
        "edgeStyle=none;curved=0;exitX=0;exitY=0.5;entryX=1;entryY=0.5;"
    )

    for actor, targets in assoc:
        style = assoc_left if actor_x[actor] < 500 else assoc_right
        for uc in targets:
            eid += 1
            cells.append(edge(eid, actor, uc, style))

    include_style = (
        "endArrow=open;html=1;dashed=1;dashPattern=8 8;rounded=0;strokeColor=#000000;"
        "verticalAlign=bottom;fontSize=10;fontFamily=Helvetica;edgeStyle=none;curved=0;"
    )
    for base, included in includes:
        eid += 1
        cells.append(
            edge(eid, base, included, include_style, "&amp;lt;&amp;lt;include&amp;gt;&amp;gt;")
        )

    extend_style = (
        "endArrow=open;html=1;dashed=1;dashPattern=8 8;rounded=0;strokeColor=#000000;"
        "verticalAlign=bottom;fontSize=10;fontFamily=Helvetica;edgeStyle=none;curved=0;"
    )
    for ext, base in extends:
        eid += 1
        cells.append(
            edge(eid, ext, base, extend_style, "&amp;lt;&amp;lt;extend&amp;gt;&amp;gt;")
        )

    gen_style = (
        "endArrow=block;endFill=0;html=1;rounded=0;strokeColor=#000000;"
        "fontSize=10;fontFamily=Helvetica;edgeStyle=none;curved=0;"
    )
    for child, parent in generalizations:
        eid += 1
        cells.append(edge(eid, child, parent, gen_style))

    body = "\n        ".join(cells)
    xml = f"""<mxfile host="Electron" agent="MagicTech">
  <diagram id="uc1" name="Диаграмма прецедентов">
    <mxGraphModel dx="1600" dy="1000" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="0" pageScale="1" pageWidth="1500" pageHeight="1000" math="0" shadow="0">
      <root>
        {body}
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(xml, encoding="utf-8")
    print("OK", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
