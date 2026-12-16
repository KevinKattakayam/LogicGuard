"""Exercise the static judge distribution served on loopback, without FastAPI."""
import json
import os
from playwright.sync_api import sync_playwright, expect
from scripts.e2e_research_lab import artifact, layout_measurement


def main():
    url = os.environ.get('LOGICGUARD_JUDGE_URL', 'http://127.0.0.1:8010').rstrip('/')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        requests, errors = [], []
        page.on('request', lambda request: requests.append(request.url))
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(url + '/')
        expect(page.get_by_role('heading', name='Review a refund policy transition')).to_be_visible()
        slider = page.get_by_role('slider', name='Synthetic refund amount')
        slider.focus()
        page.keyboard.press('End')
        expect(page.get_by_text('Above approval limit', exact=True)).to_have_count(2)
        page.keyboard.press('Home')
        expect(page.get_by_text('Within approval limit', exact=True)).to_have_count(2)
        page.keyboard.press('ArrowRight')
        for status in ('PASS', 'BLOCK', 'HOLD'):
            expect(page.get_by_role('cell', name=status, exact=True)).to_be_visible()
        for width in (1440, 900, 390):
            page.set_viewport_size({'width': width, 'height': 900})
            result = layout_measurement(page)
            assert result['document_width'] == width and not result['offenders'], result
            page.screenshot(path=artifact(f'v101-public-{width}.png'))
            print(json.dumps(result), flush=True)
        assert not errors, errors
        assert all(path.startswith(url + '/') and '/api/' not in path for path in requests), requests
        assert page.request.get(url + '/health.txt').text().strip() == 'ok'
        for endpoint in ('/api/runs', '/api/auth/login', '/api/evidence/verify',
                         '/api/runs/retained/replay', '/signing.pem', '/.env', '/logicguard.db'):
            assert page.request.get(url + endpoint).status == 404
            assert page.request.post(url + endpoint, data={}).status in (404, 405, 501)
        print(f'Judge boundary and asset requests passed at {url}/', flush=True)
        browser.close()


if __name__ == '__main__':
    main()
