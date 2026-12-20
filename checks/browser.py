"""Демонстрация на временной базе. Запуск из корня: python checks/browser.py chrome"""

import logging
from pathlib import Path
import tempfile
import threading
import sys
from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project))
from app import create_app

logging.getLogger("werkzeug").disabled = True
engine = sys.argv[1] if len(sys.argv) > 1 else "chrome"
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    server = make_server(
        "127.0.0.1", 0, create_app(dict(DATABASE=tmp + "/test.db", DEMO=True)), threaded=True
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = "http://127.0.0.1:" + str(server.server_port)
    browser = (
        pw.chromium.launch(channel="chrome") if engine == "chrome" else getattr(pw, engine).launch()
    )
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)
    page.set_default_timeout(6000)
    L = page.locator

    def click(selector):
        L(selector).first.click()

    def fill(key, value):
        L("main [name=" + key + "]").first.fill(value)

    # Полный путь, добавление и обратное удаление ребра.
    page.goto(host + "/graph")
    expect(L(".node")).to_have_count(14)
    L(".path-form [name=focus]").select_option("5")
    page.wait_for_url("**/graph?focus=5")
    L(".path-form [name=end]").select_option("12")
    click(".path-form button")
    expect(L(".route li")).to_have_count(5)
    expect(L(".edges .lit")).to_have_count(4)
    assert L(".route li").last.bounding_box()["y"] < 700
    click("[data-open=new-link]")
    expect(L("#new-link form")).to_have_attribute("action", "/contacts/5/links")
    expect(L("#new-link [name=other]")).to_have_value("12")
    click("#new-link .primary")
    expect(L(".summary")).to_have_text("Прямая связь")
    click(".page-title form button")
    click("#accept")
    expect(L(".edges .lit")).to_have_count(4)
    click("[data-zoom=in]")
    click("[data-zoom=reset]")
    click('.node[title="Анна Волкова"] b')
    expect(L("aside .selected h2")).to_have_text("Анна Волкова")
    print(engine, "граф OK", flush=True)

    # Неверный телефон, фото, отправка и повторное редактирование.
    click(".create")
    fill("name", "Дина Тест")
    fill("phone", "123")
    fill("email", "test@example.org")
    L("input[type=file]").set_input_files(project / "static/portraits/0.jpg")
    click(".editor button.primary")
    expect(L("#phone-error")).to_be_visible()
    assert L("input[type=file]").evaluate("f=>!!f.files.length")
    fill("phone", "+7 (900) 555‑01‑83")
    click(".editor button.primary")
    expect(L(".bio h1")).to_have_text("Дина Тест")
    expect(L(".bio>.avatar")).to_have_attribute("src", "/photos/15")
    page.wait_for_function("document.querySelector('.bio>.avatar').naturalWidth===240")
    click('a[href*="/edit"]')
    fill("name", "Дина Орлова")
    click(".editor button.primary")
    expect(L(".bio h1")).to_have_text("Дина Орлова")
    click("button[data-open=log]")
    L("#log textarea").fill("Отправить макеты")
    click("#log .primary")
    expect(L(".record p")).to_have_text("Отправить макеты")
    click("button[data-open=new-task]")
    L("#new-task input[name=task]").fill("Написать Дине")
    click("#new-task .primary")
    expect(L("#plans b")).to_have_text("Написать Дине")
    click("button[data-open=new-link]")
    L("#new-link [name=other]").select_option("1")
    click("#new-link .primary")
    expect(L('a[href="/contacts/1"] b')).to_have_text("Анна Волкова")
    click('a[href="/graph?focus=15"]')
    expect(L(".node")).to_have_count(15)
    expect(L(".edges .lit")).to_have_count(1)
    print(engine, "карточка, фото, история и связи OK", flush=True)

    click('nav a[href="/reminders"]')
    click('.agenda .item:has-text("Написать Дине") [data-open=edit-task]')
    L("#edit-task input[name=task]").fill("Письмо Дине")
    click("#edit-task .primary")
    click('button[aria-label*="Письмо Дине"]')
    click(".toast button")
    expect(L(".agenda")).to_contain_text("Письмо Дине")
    click('button[aria-label*="Письмо Дине"]')
    click('a[href$="status=done"]')
    expect(L(".agenda .person b")).to_have_text("Дина Орлова")
    click(".agenda .check")
    expect(L(".agenda")).to_contain_text("Письмо Дине")
    page.keyboard.press("Control+k")
    L("#search input").fill("орлова дина")
    click("#search .primary")
    click(".contact .profile-link")
    click(".back")
    expect(L(".contact")).to_have_count(1)
    click(".contact .profile-link")
    click('.bio button[aria-label="Удалить контакт"]')
    click("#confirm [data-close]")
    expect(L(".bio h1")).to_have_text("Дина Орлова")
    click('.bio button[aria-label="Удалить контакт"]')
    click("#accept")
    expect(L(".directory")).to_contain_text("Совпадений нет")
    click('nav a[href="/contacts"]')
    expect(L(".contact")).to_have_count(14)
    print(engine, "планы, отмена, поиск и удаление OK", flush=True)

    for width in [320, 390, 768, 915, 1041, 1181, 1440]:
        page.set_viewport_size(dict(width=width, height=805))
        for route in [
            "",
            "contacts",
            "contacts/1",
            "contacts/new",
            "graph?focus=5&end=12",
            "reminders",
        ]:
            page.goto(host + "/" + route)
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.body.scrollWidth") <= width, (width, route)
            page.wait_for_function("[...document.images].every(i=>i.naturalWidth>0)")
    page.goto(host + "/graph?focus=5&end=12&explain=1")
    click("#explain > summary")
    expect(L("#explain .on-route")).to_have_count(5)
    expect(L("#explain strong")).to_have_text("5 → 2 → 1 → 3 → 12")
    page.get_by_text("Рекурсивный SQL", exact=True).click()
    expect(L("#explain pre").last).to_contain_text("WITH RECURSIVE")
    for width in (320, 1280):
        page.set_viewport_size(dict(width=width, height=800))
        assert page.evaluate("document.body.scrollWidth") <= width
    click('#explain a[href="/contacts/5"]')
    expect(L(".bio h1")).to_have_text("Лиза Миронова")
    print(engine, "разбор CTE и переход в карточку OK")
    assert not errors, errors
    print(engine, "42 проверки ширины и изображений OK, ошибок JS и HTTP нет")
    browser.close()
    server.shutdown()
