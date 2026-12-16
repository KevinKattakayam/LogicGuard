"""Real local Chromium journey for the scoped release path."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = os.getenv('LOGICGUARD_BROWSER_URL', 'http://127.0.0.1:8765')
SHOTS = Path(os.getenv('LOGICGUARD_E2E_SCREENSHOT_DIR', 'docs/screenshots'))
RUNTIME = Path(os.getenv('LOGICGUARD_E2E_RUNTIME_DIR', '/tmp'))


def verdict(page, expected):
    page.locator('.decision-block').get_by_text(expected, exact=True).wait_for(timeout=45000)
    text = page.locator('.decision-block').inner_text()
    assert expected in text, text
    return text


with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
    page.goto(URL, wait_until='networkidle')
    token=os.getenv('LOGICGUARD_BOOTSTRAP_TOKEN')
    if not token and os.getenv('LOGICGUARD_BOOTSTRAP_TOKEN_FILE'):
        token=Path(os.environ['LOGICGUARD_BOOTSTRAP_TOKEN_FILE']).read_text().strip()
    if not token:raise RuntimeError('local bootstrap token configuration required')
    page.get_by_label('Bootstrap token').fill(token)
    page.get_by_role('button', name='Sign in').click()
    page.get_by_role('heading', name='Overview').wait_for()
    SHOTS.mkdir(parents=True,exist_ok=True)
    RUNTIME.mkdir(parents=True,exist_ok=True)
    page.get_by_role('button', name='Research Lab').click()
    page.get_by_role('heading', name='Research Lab').wait_for()
    page.get_by_text('Multi-version policy and rollback').wait_for()
    page.get_by_text('Only approved base and enhanced runs can produce authoritative scoped verdicts.').wait_for()
    page.screenshot(path=str(SHOTS/'phase16-research-desktop.png'))
    page.set_viewport_size({'width':390,'height':844})
    page.screenshot(path=str(SHOTS/'phase16-research-narrow.png'),full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), 'Research Lab overflows the narrow viewport'
    page.get_by_role('button', name='Settings & About').click()
    page.get_by_role('heading', name='Settings & about').wait_for()
    page.get_by_role('button', name='Research Lab').click()
    page.get_by_role('heading', name='Research Lab').wait_for()
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button', name='Overview').click()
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
    page.locator('.experiment').first.scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS/'phase8c-experiments.png'))
    for field in ('pending','approved'):
        page.locator(f'input[name="{field}"]').first.check()
    page.get_by_role('button', name='Record selected interpretations').click()
    page.get_by_role('button', name='Contracts').click()
    page.get_by_role('button', name='Approve reviewed contract').click()
    page.get_by_text('Contract hash').wait_for()
    page.screenshot(path=str(SHOTS/'phase8c-approval.png'))
    page.get_by_role('button', name='Verification Runs').click()
    page.get_by_label('Assurance scope').select_option('ENHANCED_INTERACTION_V2')
    page.get_by_role('button', name='Start verification').click()
    correct = verdict(page, 'PASS')
    assert page.get_by_text('Required interaction coverage').count() > 0
    assert page.locator('.run-stage').inner_text().split().count('COMPLETED') == 1
    page.get_by_role('button', name='Verification Runs').click()
    page.evaluate('window.scrollTo(0,0)')
    page.screenshot(path=str(SHOTS/'phase8c-pass-viewport.png'))
    page.screenshot(path=str(SHOTS/'phase8b-enhanced-pass.png'),full_page=True)
    page.get_by_label('Candidate').select_option('stale_pending')
    page.get_by_role('button', name='Start verification').click()
    transition = verdict(page, 'BLOCK')
    page.get_by_label('Candidate').select_option('approval_bypasses_cap')
    page.get_by_role('button', name='Start verification').click()
    page.get_by_text('final probe discrepancy replay confirmed').wait_for(timeout=45000)
    compound = verdict(page, 'BLOCK')
    assert 'Fresh replay:' in (page.locator('main').text_content() or '')
    page.get_by_text('Witness reduction ·',exact=False).click()
    page.get_by_text('Counterfactual diagnosis ·',exact=False).click()
    page.get_by_role('button', name='Verification Runs').click()
    page.evaluate('window.scrollTo(0,0)')
    page.screenshot(path=str(SHOTS/'phase8c-block-viewport.png'))
    page.screenshot(path=str(SHOTS/'phase8b-enhanced-block.png'),full_page=True)
    page.set_viewport_size({'width':900,'height':900})
    page.screenshot(path=str(SHOTS/'phase8b-enhanced-tablet.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button', name='Evidence & Reports').click()
    with page.expect_download() as event:
        page.get_by_role('link', name='Download signed attestation').click()
    signed = RUNTIME/'logicguard-phase8b-browser-attestation.json'
    event.value.save_as(signed)
    page.get_by_role('button', name='Verify trusted signature').click()
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    page.screenshot(path=str(SHOTS/'phase8b-enhanced-evidence.png'),full_page=True)
    page.get_by_label('Select signed JSON attestation').set_input_files(str(signed))
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    changed = json.loads(signed.read_text())
    changed['decision'] = 'PASS'
    tampered = RUNTIME/'logicguard-phase8b-browser-tampered.json'
    tampered.write_text(json.dumps(changed))
    page.get_by_label('Select signed JSON attestation').set_input_files(str(tampered))
    page.get_by_text('attestation content digest mismatch').wait_for()
    # A supported zero interaction budget leaves required compound evidence unresolved.
    page.get_by_role('button',name='Verification Runs').click()
    page.get_by_label('Candidate').select_option('correct')
    page.get_by_label('Interaction trace budget').fill('0')
    page.get_by_role('button',name='Start verification').click()
    for _ in range(90):
        if 'execution budget exhausted' in (page.locator('main').text_content() or ''):
            break
        page.wait_for_timeout(500)
    else:
        raise AssertionError('required interaction budget exhaustion was not rendered')
    incomplete = verdict(page, 'HOLD')
    assert page.locator('main').get_by_text('UNRESOLVED').count() > 0
    assert page.locator('.metrics.compact > div').filter(has_text='Unresolved required').locator('b').inner_text() == '2'
    hold_run = page.url.split('run=')[-1]
    hold_record = page.evaluate("""async id=>{const r=await fetch('/api/runs/'+id);return r.json()}""",hold_run)
    assert hold_record['decision']=='HOLD' and hold_record['has_bundle']
    with page.expect_download() as event:
        page.get_by_role('button',name='Evidence & Reports').click()
        page.get_by_role('link',name='Download JSON evidence').click()
    hold_bundle=RUNTIME/'logicguard-phase8b-hold-evidence.json'
    event.value.save_as(hold_bundle)
    hold_json=json.loads(hold_bundle.read_text())
    assert hold_json['scoped_gate']['decision']=='HOLD'
    assert any(x['status']=='UNRESOLVED' for x in hold_json['interaction']['entries'])
    page.get_by_role('button',name='Verification Runs').click()
    page.evaluate('window.scrollTo(0,0)')
    page.screenshot(path=str(SHOTS/'phase8c-hold-viewport.png'))
    page.screenshot(path=str(SHOTS/'phase8b-enhanced-hold.png'),full_page=True)
    # Cancel a running worker, then prove the slot can run another correct control.
    page.get_by_label('Interaction trace budget').fill('3')
    page.get_by_role('button',name='Start verification').click()
    page.get_by_role('button',name='Cancel run').click(timeout=10000)
    page.get_by_text('CANCELLED').first.wait_for(timeout=20000)
    cancelled_id=page.url.split('run=')[-1]
    cancelled=page.evaluate("""async id=>{const r=await fetch('/api/runs/'+id);return r.json()}""",cancelled_id)
    assert cancelled['state']=='CANCELLED' and cancelled['decision'] is None
    assert not cancelled['has_bundle'] and not cancelled['has_attestation']
    page.reload(wait_until='networkidle')
    page.get_by_text('CANCELLED').first.wait_for()
    page.get_by_text('No verdict or evidence was published.',exact=False).wait_for()
    page.screenshot(path=str(SHOTS/'phase8b-cancelled.png'),full_page=True)
    page.get_by_role('button',name='Start verification').click()
    recovered=verdict(page,'PASS')
    assert recovered.startswith('PASS')
    # Revise the relevant requirement. The approval remains tied to revision 1.
    approved_change=page.url.split('change=')[-1].split('&')[0]
    page.get_by_role('button',name='Change Requests').click()
    page.get_by_label('Business requirement').fill('Reduce the refund approval limit from ₹10,000 to ₹4,300. Clarify pending refunds and the active cap.')
    page.get_by_role('button',name='Create revision').click()
    page.get_by_text('New revision created; prior approval remains historical').wait_for()
    page.get_by_role('button',name='Verification Runs').click()
    page.get_by_text('A run returns HOLD until intent is reviewed and approved.').wait_for()
    page.locator('table tbody tr').first.click()
    page.get_by_text('Historical result for revision 1.',exact=False).wait_for()
    page.screenshot(path=str(SHOTS/'phase8c-historical-run.png'))
    stale_status=page.evaluate("""async id=>{const session=await (await fetch('/api/auth/session')).json();const r=await fetch('/api/runs',{method:'POST',headers:{'Content-Type':'application/json','x-csrf-token':session.csrf_token},body:JSON.stringify({change_id:id,revision:1,candidate:'correct',scope_id:'ENHANCED_INTERACTION_V2'})});return r.status}""",approved_change)
    assert stale_status==409,stale_status
    page.get_by_role('button',name='Start verification').click()
    page.get_by_text('Assurance evidence incomplete').wait_for(timeout=45000)
    unreviewed=verdict(page,'HOLD')
    page.screenshot(path=str(SHOTS/'phase8b-stale-approval.png'),full_page=True)
    # A completed history survives reload.
    page.reload(wait_until='networkidle')
    page.get_by_text('Run history').wait_for()
    assert page.get_by_text('approval_bypasses_cap').count()>0
    page.get_by_role('button',name='Sign out').click()
    page.get_by_role('heading',name='Sign in').wait_for()
    denied = page.evaluate("""async()=>{const r=await fetch('/api/changes',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});return r.status}""")
    assert denied == 401
    print(json.dumps({'correct':correct,'transition_fault':transition,'compound_fault':compound,
                      'signed_bytes':signed.stat().st_size,'incomplete':incomplete,'cancelled':cancelled['state'],'stale_run_status':stale_status,'unreviewed':unreviewed,'logout_mutation_status':denied,
                      'screenshots':[str(p) for p in SHOTS.glob('phase8b-*.png')]},indent=2))
    browser.close()
