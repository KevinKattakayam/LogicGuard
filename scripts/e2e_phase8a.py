"""Real local Chromium journey for the scoped release path."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = 'http://127.0.0.1:8765'
SHOTS = Path('docs/screenshots')


def verdict(page, expected):
    page.locator('.decision-block').get_by_text(expected, exact=True).wait_for(timeout=45000)
    text = page.locator('.decision-block').inner_text()
    assert expected in text, text
    return text


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    page.goto(URL, wait_until='networkidle')
    page.get_by_label('Bootstrap token').fill(os.environ['LOGICGUARD_BOOTSTRAP_TOKEN'])
    page.get_by_role('button', name='Sign in').click()
    page.get_by_role('heading', name='Overview').wait_for()
    page.get_by_role('button', name='New change request').click()
    page.get_by_label('New approval limit (₹)').fill('4300.00')
    page.get_by_label('New account cap (₹)').fill('12000.00')
    page.get_by_label('Business requirement').fill('Reduce the refund approval limit from ₹10,000 to ₹4,300. New payouts use the active cap.')
    page.get_by_role('button', name='Create change request').click()
    page.get_by_role('heading', name='Intent review').wait_for()
    page.get_by_role('button', name='Run offline analysis').click()
    page.get_by_text('Grounded hypotheses').wait_for()
    page.get_by_role('button', name='Generate distinguishing experiments').click()
    page.get_by_text('Reference-derived experiments').wait_for()
    assert page.locator('.experiment').count() > 0
    for field in ('pending','approved'):
        page.locator(f'input[name="{field}"]').first.check()
    page.get_by_role('button', name='Record selected interpretations').click()
    page.get_by_role('button', name='Contracts').click()
    page.get_by_role('button', name='Approve reviewed contract').click()
    page.get_by_text('Contract hash').wait_for()
    page.get_by_role('button', name='Verification Runs').click()
    page.get_by_label('Assurance scope').select_option('ENHANCED_INTERACTION_V2')
    page.get_by_role('button', name='Start verification').click()
    correct = verdict(page, 'PASS')
    assert page.get_by_text('Required interaction coverage').count() > 0
    SHOTS.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(SHOTS/'phase8a-enhanced-pass.png'),full_page=True)
    page.get_by_label('Candidate').select_option('stale_pending')
    page.get_by_role('button', name='Start verification').click()
    transition = verdict(page, 'BLOCK')
    page.get_by_label('Candidate').select_option('approval_bypasses_cap')
    page.get_by_role('button', name='Start verification').click()
    page.get_by_text('final probe discrepancy replay confirmed').wait_for(timeout=45000)
    compound = verdict(page, 'BLOCK')
    assert 'Fresh replay:' in (page.locator('main').text_content() or '')
    page.get_by_text('Reduced witness ·',exact=False).click()
    page.get_by_text('Counterfactual diagnosis ·',exact=False).click()
    page.screenshot(path=str(SHOTS/'phase8a-enhanced-block.png'),full_page=True)
    page.set_viewport_size({'width':900,'height':900})
    page.screenshot(path=str(SHOTS/'phase8a-enhanced-tablet.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button', name='Evidence & Reports').click()
    with page.expect_download() as event:
        page.get_by_role('link', name='Download signed attestation').click()
    signed = Path('/tmp/logicguard-phase8a-browser-attestation.json')
    event.value.save_as(signed)
    page.get_by_role('button', name='Verify trusted signature').click()
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    page.screenshot(path=str(SHOTS/'phase8a-enhanced-evidence.png'),full_page=True)
    page.get_by_label('Select signed JSON attestation').set_input_files(str(signed))
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    changed = json.loads(signed.read_text())
    changed['decision'] = 'PASS'
    tampered = Path('/tmp/logicguard-phase8a-browser-tampered.json')
    tampered.write_text(json.dumps(changed))
    page.get_by_label('Select signed JSON attestation').set_input_files(str(tampered))
    page.get_by_text('attestation content digest mismatch').wait_for()
    page.get_by_role('button',name='Sign out').click()
    page.get_by_role('heading',name='Sign in').wait_for()
    denied = page.evaluate("""async()=>{const r=await fetch('/api/changes',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});return r.status}""")
    assert denied == 401
    print(json.dumps({'correct':correct,'transition_fault':transition,'compound_fault':compound,
                      'signed_bytes':signed.stat().st_size,'logout_mutation_status':denied,
                      'screenshots':[str(p) for p in SHOTS.glob('phase8a-*.png')]},indent=2))
    browser.close()
