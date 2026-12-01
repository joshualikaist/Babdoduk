"""Real local captures: the same device matrix, rendered evidence and GET-only guard."""
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('panel_capture', ROOT / 'scripts/panel/capture.py')
capture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture)


def test_capture_keeps_every_requested_view_and_never_sends_the_pages_post(monkeypatch, tmp_path):
    posts = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            body = b'''<!doctype html><html lang="ko"><meta charset="utf-8"><title>Local capture</title>
              <h1>Before fonts</h1><button style="width:60px;height:48px">Control</button>
              <script>document.fonts.ready.then(() => requestAnimationFrame(() => {
                document.querySelector('h1').textContent = 'Ready after fonts';
              }));fetch('/blocked', {method:'POST'}).catch(() => {});</script></html>'''
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_POST(self):
            posts.append(self.path)
            self.send_response(500)
            self.end_headers()
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(capture, 'PAGES', ('index.html', 'second.html'))
    try:
        report = capture.capture(f'http://127.0.0.1:{server.server_port}', tmp_path)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    assert posts == []
    assert set(report['pages']) == {'index.html', 'second.html'}
    for devices in report['pages'].values():
        assert set(devices) == {'iphone', 'android', 'desktop'}
        for facts in devices.values():
            assert 'error' not in facts and facts['headings'] == ['h1 Ready after fonts']
            assert facts['overflow']['page'] is False
            assert (tmp_path / facts['shot']).is_file()
            assert any('/blocked' in url for url in facts['failedRequests'])
    assert json.loads((tmp_path / 'facts.json').read_text()) == report
