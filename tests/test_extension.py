"""Offline integration test. Route all requests to a small, synthetic DOM fixture."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

EXT = Path(__file__).resolve().parents[1] / 'extension'
URL = 'https://neal.fun/absurd-trolley-problems/'
HTML = """
<title>Absurd Trolley Problems</title>
<div class="container">
  <div class="title"><div class="wavy-text"><span class="wavy-text-word">Absurd Trolley Problems</span></div></div>
  <div class="level">Level 1: The Original</div>
  <div class="prompt"><div class="wavy-text"><span class="wavy-text-word"><span class="letter">Example</span></span></div></div>
  <button class="action">Pull the lever</button>
  <img alt="Mute sounds">
  <div class="stat"></div>
</div>
<script>window.levelNode = document.querySelector('.level').firstChild</script>
"""

with sync_playwright() as pw, TemporaryDirectory() as profile:
    context = pw.chromium.launch_persistent_context(
        profile, channel='chromium', headless=True,
        args=[f'--disable-extensions-except={EXT}', f'--load-extension={EXT}'])
    try:
        page = context.pages[0]
        requests = []
        def intercept(route):
            requests.append(route.request.url)
            if route.request.resource_type == 'document':
                route.fulfill(body=HTML, content_type='text/html')
            else:
                route.abort()
        page.route('https://**/*', intercept)
        page.goto(URL)
        expect(page.locator('.level')).to_have_text('Уровень 1: Классическая задача')
        expect(page.locator('.prompt')).to_contain_text('пятерых')
        expect(page.locator('.prompt .letter')).to_be_hidden()
        expect(page.locator('button')).to_have_text('Потянуть за рычаг')
        expect(page.locator('img')).to_have_attribute('alt', 'Выключить звуки')
        page.evaluate("""() => {
            window.levelNode.data = 'Level 28: Free Will';
            document.querySelector('button').firstChild.data = 'I have a choice';
            document.querySelector('img').alt = 'Unmute sounds';
            document.querySelector('.stat').innerHTML = '<div class="wavy-text"><svg></svg><span class="wavy-text-word">71% of people agree with you, 29% disagree (1,234 votes)</span></div>';
        }""")
        expect(page.locator('.level')).to_have_text('Уровень 28: Свобода воли')
        expect(page.locator('.prompt .trolley-ru-text')).to_contain_text('Вселенн')
        expect(page.locator('button')).to_have_text('У меня есть выбор')
        expect(page.locator('img')).to_have_attribute('alt', 'Включить звуки')
        expect(page.locator('.stat svg')).to_have_count(1)
        expect(page.locator('.stat .trolley-ru-text')).to_have_text(
            'С тобой согласны 71%, не согласны 29%. Всего голосов — 1 234')
        fonts = page.evaluate("""async () => {
          await document.fonts.ready;
          return [...document.fonts].filter(f => f.family === 'TrolleyNeucha').map(f => f.status)
        }""")
        assert fonts == ['loaded', 'loaded'], (fonts, requests)
        page.goto('https://neal.fun/other/')
        expect(page.locator('.level')).to_have_text('Level 1: The Original')
        assert all(url in (URL, 'https://neal.fun/other/', 'https://neal.fun/favicon.ico')
                   for url in requests), requests
        print('OK: extension loading, fonts, level changes, results, buttons, URL scope')
    finally:
        context.close()
