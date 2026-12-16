"""Host-only Chromium inspection of retained, read-only Research Lab evidence."""
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = os.environ.get('LOGICGUARD_LOCAL_URL', 'http://127.0.0.1:8000')
OUTPUT = Path(os.environ.get('LOGICGUARD_E2E_OUTPUT_DIR', '/tmp'))
OUTPUT.mkdir(parents=True, exist_ok=True)


def artifact(name: str) -> str:
    return str(OUTPUT / name)


def layout_measurement(page) -> dict:
    return page.evaluate("""() => ({
      viewport: innerWidth,
      document_width: document.documentElement.scrollWidth,
      offenders: [...document.querySelectorAll('*')].filter(element => {
        const box = element.getBoundingClientRect();
        if (box.right <= innerWidth + 1) return false;
        for (let parent = element.parentElement; parent; parent = parent.parentElement) {
          const overflow = getComputedStyle(parent).overflowX;
          if ((overflow === 'auto' || overflow === 'scroll') && parent.scrollWidth > parent.clientWidth)
            return false;
        }
        return true;
      }).slice(0, 15).map(element => ({
        tag: element.tagName.toLowerCase(),
        class_name: typeof element.className === 'string' ? element.className : '',
        right: Math.round(element.getBoundingClientRect().right),
        width: Math.round(element.getBoundingClientRect().width),
        label: (element.getAttribute('aria-label') || element.textContent || '').trim().slice(0, 80),
      }))
    })""")


def main() -> None:
    token_file = os.environ.get('LOGICGUARD_BOOTSTRAP_TOKEN_FILE')
    if not token_file:
        raise RuntimeError('set LOGICGUARD_BOOTSTRAP_TOKEN_FILE to the explicit local demo token path')
    token = Path(token_file).read_text().strip()
    if not token:
        raise RuntimeError('configured local demo token is empty')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            page.goto(URL, wait_until='networkidle', timeout=20000)
            page.get_by_label('Bootstrap token').fill(token)
            page.get_by_role('button', name='Sign in').click()
            page.get_by_role('heading', name='Overview').wait_for(timeout=15000)
            page.get_by_role('button', name='Research Lab', exact=True).click()
            matched = page.get_by_role('region', name='Matched synthetic comparison')
            matched.wait_for(timeout=15000)
            assert matched.get_by_text('16/16').count() >= 1
            assert matched.get_by_text('12/24').count() >= 1
            matched.get_by_label('History budget').select_option('6')
            assert matched.get_by_text('8/8 case runs').count() >= 1
            subscription = page.get_by_role('region', name='Experimental subscription policy comparison')
            subscription.get_by_role('button', name='Compare reference outcomes').click()
            subscription.get_by_text('7 synthetic histories').wait_for(timeout=10000)
            assert subscription.get_by_text('No release authority').count() == 1
            assert subscription.get_by_text('ALLOW · ENTITLED').count() >= 1
            assert subscription.get_by_text('DENY · GRACE_ENDED').count() >= 1
            clarification = page.get_by_role('region', name='Subscription interpretation sensitivity')
            clarification.get_by_role('button', name='Compare interpretations').click()
            clarification.get_by_text('2 proposed interpretations', exact=False).wait_for(timeout=10000)
            assert clarification.get_by_text('Minimum within this catalogue:', exact=False).count() == 1
            assert clarification.get_by_text('Advisory only').count() == 1
            reference_pair = clarification.get_by_role('region', name='Counterfactual and human review')
            reference_pair.get_by_label('Original interpretation').select_option('subscription:ACTIVE_POLICY')
            reference_pair.get_by_label('Alternative').select_option('subscription:CREATION_POLICY')
            reference_pair.get_by_role('button', name='Compare expectations').click()
            reference_pair.get_by_role('region', name='Counterfactual reference outcomes').wait_for()
            assert reference_pair.get_by_role('button', name='Record feedback').count() == 0
            four_world = page.get_by_role('region', name='Four-world relational research')
            four_world.wait_for(timeout=15000)
            four_world.get_by_label('Observed case').select_option('refund_shared')
            assert four_world.get_by_text('VIOLATED · REJECTED_TERMINAL').count() == 2
            four_world.get_by_text('Raw final observations and provenance').click()
            assert four_world.get_by_text('updated_reference').count() >= 1
            external = page.get_by_role('region', name='Oscar external research case')
            external.wait_for(timeout=15000)
            assert external.get_by_text('1 candidate finding · 2 repeat observations').count() == 1
            desktop_layout = layout_measurement(page)
            page.screenshot(path=artifact('logicguard-oarcda-desktop.png'), full_page=True)
            page.set_viewport_size({'width': 900, 'height': 900})
            tablet_layout = layout_measurement(page)
            page.screenshot(path=artifact('logicguard-oarcda-tablet.png'), full_page=True)
            page.set_viewport_size({'width': 390, 'height': 844})
            narrow_layout = layout_measurement(page)
            page.screenshot(path=artifact('logicguard-oarcda-narrow.png'), full_page=True)
            layouts = {'desktop': desktop_layout, 'tablet': tablet_layout, 'narrow': narrow_layout}
            print(json.dumps({'layouts': layouts}, sort_keys=True), flush=True)
            assert all(item['document_width'] <= item['viewport'] for item in layouts.values()), layouts
            assert page.get_by_role('button', name='Sign out').is_visible(), 'mobile sign-out control is hidden'
            page.get_by_role('button', name='Sign out').click()
            page.get_by_role('heading', name='Sign in').wait_for(timeout=15000)
            print(json.dumps({'matched_table': True, 'four_world': True,
                              'external_case': True, 'layouts': layouts,
                              'screenshots': [artifact('logicguard-oarcda-desktop.png'),
                                              artifact('logicguard-oarcda-tablet.png'),
                                              artifact('logicguard-oarcda-narrow.png')]}, sort_keys=True))
        finally:
            browser.close()


if __name__ == '__main__':
    main()
