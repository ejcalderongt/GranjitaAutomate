"""Synthetic browser verification; no devices, real journals or external traffic."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
from threading import Thread
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    with tempfile.TemporaryDirectory(prefix='interaction-ui-') as folder:
        root = Path(folder)
        empty = root/'.env'
        empty.write_text('', encoding='ascii')
        os.environ.pop('OPENAI_API_KEY', None)
        os.environ['PANDA_ENV_FILE'] = str(empty)
        os.environ['GHOST_CURSOR_AUTOCLONE'] = '0'
        from core.interaction_history import begin, finish
        import ui.lab_api as backend
        import uvicorn
        from playwright.sync_api import sync_playwright, expect
        backend.RUTA_TELEMETRIA = root/'data/state.json'
        path = root/'data/operator_audit.sqlite'
        for index in range(62):
            context = dict(author='@demo', description='Ejemplo sintetico de una publicacion de cocina',
                           post_url='https://www.tiktok.com/@demo/video/123', post_id='123') if index % 2 else {}
            identifier = begin(path, 'placa-demo-'+str(index % 3), 'synthetic-run',
                               'comment' if index % 2 else 'like', context,
                               'Comentario de prueba <img src=x onerror=alert(1)>' if index % 2 else None)
            finish(path, identifier, failed=index == 61)
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(backend.create_app(root), log_level='error'))
        thread = Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        try:
            deadline = time.monotonic()+10
            while not server.started and time.monotonic()<deadline:
                time.sleep(.05)
            if not server.started:
                raise RuntimeError('Synthetic server did not start')
            output = ROOT/'runs'
            output.mkdir(exist_ok=True)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True, channel='msedge')
                page = browser.new_page(viewport=dict(width=1440,height=1100))
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                def local_only(route):
                    if route.request.url.startswith(f'http://127.0.0.1:{port}/'):
                        route.continue_()
                    else:
                        route.abort()
                page.route('**/*', local_only)
                page.goto(f'http://127.0.0.1:{port}/#interacciones')
                expect(page.locator('#ix-total')).to_have_text('62')
                expect(page.locator('#ix-rows tr')).to_have_count(50)
                page.locator('#ix-next').click()
                expect(page.locator('#ix-rows tr')).to_have_count(12)
                page.locator('#ix-query').fill('Comentario de prueba')
                expect(page.locator('#ix-total')).to_have_text('31')
                expect(page.locator('#ix-rows img')).to_have_count(0)
                page.locator('#ix-rows button').first.click()
                expect(page.locator('#ix-fields')).to_contain_text('Comentario de prueba <img')
                expect(page.locator('#ix-fields')).to_contain_text('Fallo; resultado sin confirmar')
                page.locator('#ix-close').click()
                page.screenshot(path=str(output/'interaction-panel-desktop.png'), full_page=True)
                page.locator('#ix-context').select_option('missing')
                expect(page.locator('#ix-empty')).to_be_visible()
                page.locator('#ix-query').fill('')
                expect(page.locator('#ix-total')).to_have_text('31')
                page.set_viewport_size(dict(width=390,height=844))
                page.screenshot(path=str(output/'interaction-panel-mobile.png'), full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Document overflows mobile viewport'
                assert not errors, errors
                browser.close()
            print(json.dumps(dict(synthetic=True, status='passed', checks=['pagination','search','context_filter','detail','XSS_text','empty','mobile'], page_errors=errors)))
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()


if __name__ == '__main__':
    main()
