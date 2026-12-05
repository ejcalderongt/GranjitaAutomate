"""Exercise the audit screen with three isolated attempts in Edge."""
import csv
import os
from pathlib import Path
import re
import socket
import sys
import tempfile
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def verify_network(page, base):
    from playwright.sync_api import expect

    page.clock.install()
    states = [
        ('2026-12-05T12:00:00+00:00', 'https'),
        ('2026-12-05T12:00:00+00:00', 'https'),
        ('2026-12-05T12:01:00+00:00', 'no_internet'),
        ('2026-12-05T12:02:00+00:00', 'ping'),
    ]
    reads = 0

    def snapshot(route):
        nonlocal reads
        stamp, state = states[min(reads, len(states) - 1)]
        reads += 1
        counts = {name: int(name == state) for name in ('https', 'ping', 'no_internet', 'no_adb', 'unverified')}
        route.fulfill(json=dict(checked_at=stamp, inventory='vigente', counts=counts,
                                plates=[dict(id='demo', label='Placa de prueba', state=state)],
                                proxy_configuration='valida', android_egress='no_acreditada'))

    page.route('**/api/red/diagnostico', snapshot)
    page.goto(base + '/#red')
    expect(page.locator('#diagnosis-https')).to_have_text('1')
    page.locator('#observation-start').click()
    expect(page.locator('#observation-samples')).to_have_text('1')
    page.clock.run_for(11_000)
    expect(page.locator('#observation-losses')).to_have_text('1')
    page.clock.run_for(11_000)
    expect(page.locator('#observation-recoveries')).to_have_text('1')
    expect(page.locator('#observation-samples')).to_have_text('3')
    page.clock.run_for(11_000)
    expect(page.locator('#observation-samples')).to_have_text('3')
    page.screenshot(path=str(ROOT / 'runs/ui-observacion-red.png'), full_page=True)
    page.clock.fast_forward(901_000)
    expect(page.locator('#observation-status')).to_contain_text('completada')
    expect(page.locator('#observation-time')).to_have_text('0:00')
    page.locator('#observation-start').click()
    page.locator('#observation-stop').click()
    expect(page.locator('#observation-status')).to_contain_text('detenida')


def verify_shell(page, base):
    from playwright.sync_api import expect

    page.goto(base + '/#resumen')
    expect(page.locator('#farm-tiktok-total')).to_have_text('1')
    expect(page.locator('#farm-x-total')).to_have_text('1')
    expect(page.locator('#farm-chart .farm-day')).to_have_count(7)
    page.locator('#farm-period').select_option('14')
    expect(page.locator('#farm-chart .farm-day')).to_have_count(14)
    page.locator('#farm-period').select_option('7')
    expect(page.locator('#farm-chart .farm-day')).to_have_count(7)
    for section in ('resumen', 'dispositivos', 'red', 'operador', 'operador-x',
                    'telemetria-persistente', 'trazas', 'interacciones', 'configuracion', 'auditoria'):
        if section in ('interacciones', 'configuracion', 'auditoria'):
            menu = page.locator('.advanced-menu')
            if menu.get_attribute('open') is None:
                menu.locator('summary').click()
        link = page.locator(f'.steps a[href="#{section}"]')
        link.click()
        expect(link).to_have_attribute('aria-current', 'step')
        expect(page.locator('.step:visible')).to_have_count(1)
        expect(page.locator(f'#{section} h1')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), section
        if section in ('operador', 'resumen'):
            page.screenshot(path=str(ROOT / f'runs/ui-{section}.png'), full_page=True)

    page.locator('.steps a[href="#trazas"]').click()
    expect(page.locator('#trace-rows tr')).to_have_count(10)
    expect(page.locator('#trace-failures')).to_have_text('5')
    assert page.locator('#trace-app').evaluate('el => el.getBoundingClientRect().height') >= 48
    page.locator('#trace-errors').check()
    expect(page.locator('#trace-rows tr')).to_have_count(5)
    page.locator('#trace-errors').uncheck()
    expect(page.locator('#trace-rows tr')).to_have_count(10)
    page.screenshot(path=str(ROOT / 'runs/ui-trazas.png'))
    page.set_viewport_size({'width': 390, 'height': 844})
    page.locator('#nav-toggle').click()
    expect(page.locator('#nav-toggle')).to_have_attribute('aria-expanded', 'true')
    page.locator('.steps a[href="#dispositivos"]').click()
    expect(page.locator('#workspace-nav')).to_be_hidden()
    expect(page.locator('#dispositivos h1')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('#nav-toggle').click()
    page.locator('.steps a[href="#trazas"]').click()
    expect(page.locator('#trace-rows tr')).to_have_count(10)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path=str(ROOT / 'runs/ui-trazas-movil.png'))
    page.set_viewport_size({'width': 1400, 'height': 960})


def verify(page, base):
    from playwright.sync_api import expect

    page.goto(base + '/#interacciones')
    expect(page.locator('#ix-rows tr')).to_have_count(2)
    page.locator('#ix-origin').select_option('true')
    expect(page.locator('#ix-rows tr')).to_have_count(3)
    page.locator('#ix-app').select_option('tiktok')
    expect(page.locator('#ix-rows tr')).to_have_count(1)
    page.locator('#ix-app').select_option('x')
    expect(page.locator('#ix-rows tr')).to_have_count(2)
    page.locator('#ix-action').select_option('retweet')
    expect(page.locator('#ix-rows tr')).to_have_count(1)
    page.get_by_role('button', name='Ver prueba').click()
    expect(page.locator('#ix-capture-dialog')).to_be_visible()
    expect(page.locator('#ix-capture-image')).to_be_visible()
    page.locator('#ix-capture-before').click()
    expect(page.locator('#ix-capture-image')).to_have_attribute('src', re.compile('/before$'))
    expect(page.locator('#ix-capture-image')).to_be_visible()
    assert page.locator('#ix-capture-image').evaluate('image => image.naturalWidth') > 0
    with page.expect_download() as capture:
        page.locator('#ix-capture-download').click()
    assert capture.value.path().read_bytes().startswith(b'\x89PNG')
    page.keyboard.press('Escape')
    expect(page.locator('#ix-capture-dialog')).to_be_hidden()
    with page.expect_download() as download:
        page.locator('#ix-export').click()
    with download.value.path().open(encoding='utf-8-sig', newline='') as stream:
        assert len(list(csv.DictReader(stream))) == 3
    page.locator('#ix-app').select_option('')
    page.locator('#ix-action').select_option('')
    expect(page.locator('#ix-rows tr')).to_have_count(3)
    page.screenshot(path=str(ROOT / 'runs/auditoria-visual.png'), full_page=True)

    page.goto(base + '/#operador')
    page.get_by_text('Una placa', exact=True).click()
    expect(page.locator('#serial-especifico')).to_have_attribute('placeholder', 'Ej: 192.168.1.150:5555')
    style = """input => ['fontSize','borderColor','padding','minHeight'].map(k => getComputedStyle(input)[k])"""
    tiktok_style = page.locator('#videos-placa-dirigida').evaluate(style)
    tiktok_label = page.locator('label[for=serial-especifico]').inner_text()
    page.locator('#panel-help').click()
    expect(page.locator('#help-dialog')).to_be_visible()
    page.keyboard.press('Escape')
    page.goto(base + '/#operador-x')
    assert page.locator('#x-tweets').evaluate(style) == tiktok_style
    expect(page.locator('label[for=x-serial]')).to_have_text(tiktok_label)
    expect(page.locator('#x-serial')).to_have_attribute('placeholder', 'Ej: 192.168.1.150:5555')
    page.locator('#x-modo').select_option('dirigida')
    page.locator('#x-serial').fill('192.168.1.150:5555')
    page.route('**/api/actions/x/lanzar', lambda route: route.fulfill(json={'status': 'running', 'simulado': True}))
    with page.expect_request(lambda request: request.url.endswith('/api/actions/x/lanzar')) as request:
        page.locator('#x-iniciar').click()
    assert request.value.post_data_json['serial_especifico'] == '192.168.1.150:5555'
    assert request.value.post_data_json['simulado'] is True
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(base + '/#interacciones')
    page.locator('#ix-origin').select_option('true')
    expect(page.locator('#ix-rows tr')).to_have_count(3)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def main():
    with tempfile.TemporaryDirectory(prefix='audit-panel-') as folder:
        root = Path(folder)
        empty = root / '.env'
        empty.touch()
        os.environ.pop('OPENAI_API_KEY', None)
        os.environ['PANDA_ENV_FILE'] = str(empty)
        os.environ['GHOST_CURSOR_AUTOCLONE'] = '0'
        from playwright.sync_api import sync_playwright
        from datetime import datetime, timedelta
        from core.interaction_history import begin, finish
        from core.operator_audit import ZONE
        from core.step_traces import simulate_ten
        from tests.test_interaction_capture import seed
        from ui import lab_api
        import uvicorn

        lab_api.RUTA_AUDITORIA = seed(root, [('tiktok', 'comment'), ('x', 'like'), ('x', 'retweet')])
        db = root / 'data/operator_audit.sqlite'
        now = datetime.now(ZONE)
        for app, offset in [('tiktok', 0), ('x', 0), ('tiktok', 1), ('x', 4)]:
            for index in range(1 + offset):
                finish(db, begin(db, f'FIXTURE-{index}', 'ui-fixture', 'like', {}, app=app,
                                 timestamp=now - timedelta(days=offset)))
        lab_api.RUTA_TRAZAS = root / 'trazas'
        simulate_ten(lab_api.RUTA_TRAZAS)
        lab_api.RUTA_TELEMETRIA = root / 'tiktok.json'
        lab_api.RUTA_TELEMETRIA_X = root / 'x.json'
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
            base = f'http://127.0.0.1:{port}'
            server = uvicorn.Server(uvicorn.Config(lab_api.create_app(root), log_level='error'))
            thread = Thread(target=server.run, kwargs={'sockets': [listener]}, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 10
                while not server.started and time.monotonic() < deadline:
                    time.sleep(.05)
                assert server.started
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(channel='msedge', headless=True)
                    page = browser.new_page(viewport={'width': 1400, 'height': 960})
                    errors = []
                    page.on('pageerror', lambda failure: errors.append(str(failure)))
                    page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(base + '/') else route.abort())
                    verify_shell(page, base)
                    verify(page, base)
                    assert not errors, errors
                    network_page = browser.new_page(viewport={'width': 1400, 'height': 960})
                    network_page.on('pageerror', lambda failure: errors.append(str(failure)))
                    network_page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(base + '/') else route.abort())
                    verify_network(network_page, base)
                    assert not errors, errors
                    browser.close()
            finally:
                server.should_exit = True
                thread.join(10)
    print('OK: 10 views, responsive navigation and traces. Audit PNG/CSV and X payload. Network loss, recovery, deduplication and 15-minute cutoff.')


if __name__ == '__main__':
    main()
