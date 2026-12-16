"""Real Chromium smoke journey against the running loopback workspace.

Run with /usr/bin/python3 (system Playwright installation). No API mocking.
"""
import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from scripts.e2e_research_lab import layout_measurement

URL=os.environ.get('LOGICGUARD_LOCAL_URL', 'http://127.0.0.1:8000')
OUTPUT=Path(os.environ.get('LOGICGUARD_E2E_OUTPUT_DIR','/tmp'))
OUTPUT.mkdir(parents=True,exist_ok=True)

def artifact(name):
    return str(OUTPUT/name)

def wait_verdict(page, label):
    page.get_by_text(label, exact=False).first.wait_for(timeout=30000)
    return page.locator('.decision-block').inner_text()

def record_feedback(page, panel, revision, request_statuses, console_error_count):
    original=panel.get_by_label('Original interpretation').input_value()
    question=panel.get_by_label('Question').input_value()
    stance=panel.get_by_label('Response').input_value()
    rationale_length=len(panel.get_by_label('Rationale').input_value().strip())
    button=panel.get_by_role('button',name='Record feedback',exact=True)
    try:
        assert original and question and stance in ('AGREE','DISAGREE','UNCERTAIN') and rationale_length>=3
        expect(button).to_be_enabled(timeout=5000)
        button.click()
        expect(panel.get_by_text(f'Advisory feedback recorded for revision {revision}.')).to_be_visible(timeout=10000)
    except Exception:
        page.screenshot(path=artifact('logicguard-feedback-failure.png'),full_page=True)
        print(json.dumps({'feedback_diagnostic':{'url':page.url.split('?')[0],
            'original_selected':bool(original),'question_selected':bool(question),
            'stance':stance,'rationale_length':rationale_length,
            'button_disabled':button.is_disabled(),
            'visible_validation':[x.inner_text() for x in panel.get_by_role('status').all()],
            'request_statuses':request_statuses,'console_error_count':len(console_error_count)}},sort_keys=True),flush=True)
        raise

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True)
    feedback_request_statuses=[]
    console_errors=[]
    uncaught=[]
    page.on('pageerror',lambda error:uncaught.append(str(error)))
    page.on('response',lambda response:feedback_request_statuses.append(response.status)
            if '/semantic-reviews' in response.url else None)
    page.on('console',lambda message:console_errors.append(message.type) if message.type=='error' else None)
    page.goto(URL,wait_until='networkidle')
    page.screenshot(path=artifact('logicguard-login.png'))
    token=os.environ.get('LOGICGUARD_BOOTSTRAP_TOKEN')
    if not token and os.environ.get('LOGICGUARD_BOOTSTRAP_TOKEN_FILE'):
        token=Path(os.environ['LOGICGUARD_BOOTSTRAP_TOKEN_FILE']).read_text().strip()
    if not token:raise RuntimeError('LOGICGUARD_BOOTSTRAP_TOKEN must be configured for browser validation')
    def capture_view(slug):
        measurements={}
        for width in (1440,900,390):
            page.set_viewport_size({'width':width,'height':900})
            page.evaluate("window.scrollTo(0,0)")
            measurements[width]=layout_measurement(page)
            page.screenshot(path=artifact(f'v101-{slug}-{width}.png'))
        assert all(x['document_width']<=x['viewport'] for x in measurements.values()),measurements
        assert not any(x['offenders'] for x in measurements.values()),measurements
        page.set_viewport_size({'width':1440,'height':900})
        print(json.dumps({'v101_screen':slug,'measurements':measurements}),flush=True)

    capture_view('sign-in')
    page.get_by_label('Bootstrap token').fill(token)
    page.get_by_role('button',name='Sign in').click()
    page.get_by_role('heading',name='Overview').wait_for()
    page.get_by_role('button',name='New change request').click()
    page.get_by_label('New approval limit (₹)').fill('4300.00')
    page.get_by_label('Business requirement').fill('Reduce the refund approval limit from ₹10,000 to ₹4,300.')
    page.get_by_role('button',name='Create change request').click()
    page.get_by_role('heading',name='Intent review').wait_for()
    impact=page.get_by_role('region',name='Business policy impact')
    impact.get_by_text('₹10,000.00 → ₹4,300.00').wait_for()
    impact.get_by_text('Related obligations: pending',exact=False).wait_for()
    simulator=page.get_by_role('region',name='Interactive policy simulator')
    simulator.get_by_role('button',name='Compare reference outcomes').click()
    simulator.get_by_text('New refund under each snapshot').wait_for()
    simulator.get_by_text('Outcome changed').first.wait_for()
    simulator.get_by_role('button',name='Explore threshold boundaries').click()
    boundaries=simulator.get_by_role('region',name='Decision boundary results')
    boundaries.get_by_text('Policy decision boundaries').wait_for()
    assert boundaries.locator('tbody tr').count()==12
    page.screenshot(path=artifact('logicguard-v5-boundaries.png'),full_page=True)
    boundary_layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        boundary_layouts[name]=layout_measurement(page)
        page.screenshot(path=artifact(f'logicguard-v5-boundaries-{name}.png'),full_page=True)
    print(json.dumps({'v5_boundary_layouts':boundary_layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in boundary_layouts.values()),boundary_layouts
    page.set_viewport_size({'width':1440,'height':900})
    history=page.get_by_role('region',name='Contract evolution history')
    history.locator('details > summary').filter(has_text='Revision 1 · DRAFT · 0 runs').wait_for()
    assert history.get_by_label('Earlier revision').input_value()=='1'
    assert history.get_by_label('Compare with').input_value()=='1'
    assert history.get_by_text('Contract not approved').count()==2
    page.screenshot(path=artifact('logicguard-v4-simulator.png'),full_page=True)
    page.get_by_role('button',name='Run offline analysis').click()
    page.get_by_text('Grounded hypotheses').wait_for()
    page.get_by_role('button',name='Generate distinguishing experiments').click()
    page.get_by_text('Reference-derived experiments').wait_for()
    assert page.locator('.experiment').count()>0
    clarification=page.get_by_role('region',name='Outcome sensitivity and clarification')
    clarification.get_by_role('button',name='Compare interpretations').click()
    clarification.get_by_text('4 proposed interpretations',exact=False).wait_for(timeout=10000)
    assert clarification.get_by_text('Minimum within this catalogue:',exact=False).count()==1
    assert clarification.get_by_text('Advisory only').count()==1
    v8=clarification.get_by_role('region',name='Counterfactual and human review')
    interpretation_options=v8.get_by_label('Original interpretation').locator('option')
    original=interpretation_options.nth(1).get_attribute('value')
    alternative=interpretation_options.nth(2).get_attribute('value')
    v8.get_by_label('Original interpretation').select_option(original)
    v8.get_by_label('Alternative').select_option(alternative)
    v8.get_by_role('button',name='Compare expectations').click()
    v8.get_by_role('region',name='Counterfactual reference outcomes').wait_for()
    v8.get_by_text('Changed assumption:',exact=False).wait_for()
    v8.get_by_label('Question').select_option('approved')
    v8.get_by_label('Rationale').fill('Business owner must confirm this interpretation.')
    record_feedback(page,v8,1,feedback_request_statuses,console_errors)
    v8.get_by_text('Business owner must confirm this interpretation.',exact=False).wait_for()
    v8.get_by_label('Response').select_option('AGREE')
    v8.get_by_label('Rationale').fill('The supported approved-rule interpretation matches this clause.')
    record_feedback(page,v8,1,feedback_request_statuses,console_errors)
    v8.get_by_text('The supported approved-rule interpretation matches this clause.',exact=False).wait_for()
    v7_layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        v7_layouts[name]=layout_measurement(page)
        if name=='tablet':
            comparison=clarification.get_by_role('region',name='Interpretation outcome comparison')
            assert comparison.evaluate('(el) => el.scrollWidth > el.clientWidth'), 'tablet table is not locally scrollable'
            comparison.evaluate('(el) => { el.scrollLeft = el.scrollWidth; }')
            assert comparison.evaluate('(el) => el.scrollLeft > 0'), 'tablet comparison cannot be scrolled to its final column'
        page.screenshot(path=artifact(f'logicguard-v7-intent-{name}.png'),full_page=True)
        page.screenshot(path=artifact(f'logicguard-v8-intent-{name}.png'),full_page=True)
    print(json.dumps({'v7_intent_layouts':v7_layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in v7_layouts.values()),v7_layouts
    page.set_viewport_size({'width':1440,'height':900})
    page.screenshot(path=artifact('logicguard-intent.png'),full_page=True)
    for field in ('pending','approved'):
        radios=page.locator(f'input[name="{field}"]')
        assert radios.count()>0,field
        radios.first.check()
    page.get_by_role('button',name='Record selected interpretations').click()
    page.get_by_role('button',name='Contracts').click()
    page.get_by_role('button',name='Approve reviewed contract').click()
    page.get_by_text('Contract hash').wait_for()
    page.get_by_role('button',name='Intent Review').click()
    clarification=page.get_by_role('region',name='Outcome sensitivity and clarification')
    clarification.get_by_role('button',name='Compare interpretations').click()
    v9=clarification.get_by_role('region',name='Counterfactual and human review')
    v9.get_by_role('button',name='Inspect contract associations').click()
    v9.get_by_role('button',name='Confirm contract association').click()
    v9.get_by_text('CONFIRM · feedback',exact=False).wait_for()
    v9_layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        v9_layouts[name]=layout_measurement(page)
        page.screenshot(path=artifact(f'logicguard-v9-association-{name}.png'),full_page=True)
    print(json.dumps({'v9_intent_layouts':v9_layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in v9_layouts.values()),v9_layouts
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button',name='Verification Runs').click()
    page.get_by_role('button',name='Start verification').click()
    correct=wait_verdict(page,'Bounded obligations satisfied')
    assert 'PASS' in correct, correct
    page.screenshot(path=artifact('logicguard-pass.png'),full_page=True)
    page.get_by_label('Candidate').select_option('stale_pending')
    page.get_by_role('button',name='Start verification').click()
    faulty=wait_verdict(page,'Confirmed semantic violation')
    assert 'BLOCK' in faulty,faulty
    page.get_by_role('button',name='Interaction Lab').click()
    page.get_by_label('Experimental candidate').select_option('approval_bypasses_cap')
    page.get_by_role('button',name='Run interaction probes').click()
    page.get_by_text('Bounded interaction result').wait_for()
    page.get_by_text('final probe discrepancy replay confirmed').wait_for()
    page.screenshot(path=artifact('logicguard-interaction.png'),full_page=True)
    page.set_viewport_size({'width':900,'height':900})
    page.screenshot(path=artifact('logicguard-interaction-tablet.png'),full_page=True)
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button',name='Findings & Diagnosis').click()
    page.get_by_text('Reduced witness').first.wait_for(timeout=15000)
    page.screenshot(path=artifact('logicguard-finding.png'),full_page=True)
    page.get_by_role('button',name='Run fresh replay').click()
    page.get_by_text('Fresh replay result').wait_for()
    page.get_by_role('button',name='Evidence & Reports').click()
    fault_run_id=page.get_by_label('Selected run').input_value()
    review=page.get_by_role('region',name='Unified release review')
    review.get_by_text('BLOCK',exact=True).wait_for()
    review.get_by_text('Assurance traceability map').wait_for()
    dossier=review.get_by_role('region',name='Policy assurance dossier')
    dossier.get_by_text('recorded review response(s)',exact=False).wait_for()
    dossier.get_by_text('human confirmed association',exact=False).wait_for()
    with page.expect_download() as dossier_download:
        dossier.get_by_role('link',name='Download unsigned dossier JSON').click()
    assert dossier_download.value.suggested_filename.endswith('.json')
    dossier_download.value.save_as(artifact('logicguard-v10-unsigned-dossier.json'))
    dossier_record=json.loads(Path(artifact('logicguard-v10-unsigned-dossier.json')).read_text())
    assert dossier_record['signed'] is False and dossier_record['release_authority'] is False
    assert dossier_record['assurance_trust_graph_summary']['node_count']>0
    assert dossier_record['reference_disagreement_status']=='NOT_EVALUATED_FOR_THIS_RUN'
    review.get_by_label('Assurance traceability graph').get_by_text('required rows gate-classified satisfied',exact=False).wait_for()
    trust=review.get_by_role('region',name='Advisory assurance trust links')
    trust.get_by_text('stored gate BLOCK',exact=False).wait_for()
    run_option=trust.get_by_label('Inspect retained record').locator('option[value^="run:"]').first.get_attribute('value')
    assert run_option, 'retained run node missing from trust graph'
    trust.get_by_label('Inspect retained record').select_option(run_option)
    trust.get_by_role('region',name='Selected assurance record').get_by_text('Source record:',exact=False).wait_for()
    trust_layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        trust_layouts[name]=layout_measurement(page)
        page.screenshot(path=artifact(f'logicguard-v10-trust-{name}.png'),full_page=True)
    print(json.dumps({'v10_trust_layouts':trust_layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in trust_layouts.values()),trust_layouts
    page.set_viewport_size({'width':1440,'height':900})
    version_review=review.get_by_role('region',name='Version-specific evidence review')
    version_review.get_by_text('Evidence dependency and freshness').wait_for()
    version_review.get_by_text('Selected run: bound to current approved revision').wait_for()
    comparison_select=version_review.get_by_label('Compare selected run with')
    assert comparison_select.locator('option').count()>=2
    comparison_select.select_option(index=1)
    version_review.get_by_role('button',name='Compare recorded evidence').click()
    version_review.get_by_role('region',name='Stored release evidence comparison').wait_for()
    layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        layouts[name]=layout_measurement(page)
        page.screenshot(path=artifact(f'logicguard-v5-version-review-{name}.png'),full_page=True)
    print(json.dumps({'v5_version_review_layouts':layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in layouts.values()),layouts
    page.set_viewport_size({'width':1440,'height':900})
    assert review.get_by_text('confirmed finding rows',exact=False).count()>0
    with page.expect_download() as review_download:
        review.get_by_role('link',name='Download unsigned review JSON').click()
    review_download.value.save_as(artifact('logicguard-e2e-unsigned-review.json'))
    review_record=json.loads(Path(artifact('logicguard-e2e-unsigned-review.json')).read_text())
    assert review_record['kind']=='UNSIGNED_REVIEW_SUMMARY'
    assert review_record['release_authority'] is False
    assert review_record['gate_decision']=='BLOCK'
    page.screenshot(path=artifact('logicguard-v3-release-review.png'),full_page=True)
    page.screenshot(path=artifact('logicguard-v4-traceability.png'),full_page=True)
    with page.expect_download() as download:
        page.get_by_role('link',name='Download JSON evidence').click()
    downloaded=download.value
    downloaded.save_as(artifact('logicguard-e2e-evidence.json'))
    with page.expect_download() as signed_download:
        page.get_by_role('link',name='Download signed attestation').click()
    signed_download.value.save_as(artifact('logicguard-e2e-attestation.json'))
    signed_record=json.loads(Path(artifact('logicguard-e2e-attestation.json')).read_text())
    inspector=review.get_by_role('region',name='Independent evidence inspector')
    inspector.get_by_label('Signed JSON attestation',exact=True).set_input_files(artifact('logicguard-e2e-attestation.json'))
    inspector.get_by_label('Expected signer key ID').fill(signed_record['key_id'])
    inspector.get_by_label('Expected contract hash').fill(review_record['approved_contract_hash'])
    inspector.get_by_label('Expected build hash').fill(signed_record['candidate_manifest']['content_hash'])
    inspector.get_by_label('Expected release scope').select_option('BASE_TRANSITION_V1')
    inspector.get_by_role('button',name='Inspect signed evidence').click()
    inspector.get_by_text('All supplied identities match').wait_for()
    inspector.get_by_text('trusted-release eligibility from this inspection:',exact=False).wait_for()
    inspector.get_by_label('Expected contract hash').fill('different-contract')
    inspector.get_by_role('button',name='Inspect signed evidence').click()
    inspector.get_by_text('Identity review incomplete or mismatched').wait_for()
    inspector.get_by_label('Expected contract hash').fill(review_record['approved_contract_hash'])
    inspector_layouts={}
    for name,width in (('desktop',1440),('tablet',900),('narrow',390)):
        page.set_viewport_size({'width':width,'height':900})
        inspector_layouts[name]=layout_measurement(page)
        page.screenshot(path=artifact(f'logicguard-v10-inspector-{name}.png'),full_page=True)
    print(json.dumps({'v10_inspector_layouts':inspector_layouts},sort_keys=True),flush=True)
    assert all(item['document_width']<=item['viewport'] for item in inspector_layouts.values()),inspector_layouts
    page.set_viewport_size({'width':1440,'height':900})
    page.get_by_role('button',name='Verify trusted signature').click()
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    page.screenshot(path=artifact('logicguard-signed-evidence.png'),full_page=True)
    page.get_by_label('Select signed JSON attestation').set_input_files(artifact('logicguard-e2e-attestation.json'))
    page.get_by_text('Signed evidence inspected against configured trust key').wait_for()
    tampered=json.loads(Path(artifact('logicguard-e2e-attestation.json')).read_text())
    tampered['decision']='PASS' if tampered['decision']!='PASS' else 'BLOCK'
    Path(artifact('logicguard-e2e-tampered.json')).write_text(json.dumps(tampered))
    page.get_by_label('Select signed JSON attestation').set_input_files(artifact('logicguard-e2e-tampered.json'))
    page.get_by_text('attestation content digest mismatch').wait_for()
    page.reload(wait_until='networkidle')
    page.get_by_text('Release assurance report').wait_for()
    page.get_by_role('button',name='Change Requests').click()
    page.get_by_label('Business requirement').fill('Reduce the refund approval limit from ₹10,000 to ₹4,300. Clarify pending refunds.')
    page.get_by_role('button',name='Create revision').click()
    page.get_by_text('New revision created; prior approval remains historical').wait_for()
    page.get_by_role('button',name='Verification Runs').click()
    page.get_by_label('Candidate').select_option('correct')
    page.get_by_role('button',name='Start verification').click()
    unresolved=wait_verdict(page,'Assurance evidence incomplete')
    assert 'HOLD' in unresolved,unresolved
    page.get_by_role('button',name='Start verification').click()
    page.get_by_role('button',name='Cancel run').click(timeout=10000)
    page.get_by_text('CANCELLED').first.wait_for(timeout=15000)
    page.get_by_role('button',name='Evidence & Reports').click()
    page.get_by_label('Selected run').select_option(fault_run_id)
    prior=page.get_by_role('region',name='Version-specific evidence review')
    prior.get_by_text('Selected run: bound to previous revision').wait_for()
    page.screenshot(path=artifact('logicguard-v5-prior-revision-evidence.png'),full_page=True)
    screens={
        'Overview':'overview','Change Requests':'change-requests','Intent Review':'intent',
        'Contracts':'contracts','Verification Runs':'verification','Findings & Diagnosis':'findings',
        'Evidence & Reports':'evidence','Interaction Lab':'interaction','Benchmarks':'benchmarks',
        'Research Lab':'research','Settings & About':'settings',
    }
    for label,slug in screens.items():
        page.get_by_role('navigation',name='Main navigation').get_by_role('button',name=label,exact=True).click()
        page.get_by_role('main').get_by_role('heading',level=1).wait_for()
        page.wait_for_load_state('networkidle')
        capture_view(slug)
    assert not uncaught,uncaught
    page.get_by_role('button',name='Sign out').click()
    page.get_by_role('heading',name='Sign in').wait_for()
    denied=page.evaluate("""async()=>{const r=await fetch('/api/changes',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});return r.status}""")
    assert denied==401,denied
    print(json.dumps({'correct':correct,'fault':faulty,'unresolved':unresolved,'cancelled':True,'interaction_fault':'BLOCK with confirmed replay','download_bytes':Path(artifact('logicguard-e2e-evidence.json')).stat().st_size,'signed_bytes':Path(artifact('logicguard-e2e-attestation.json')).stat().st_size,'logout_mutation_status':denied,'screenshots':[artifact('logicguard-intent.png'),artifact('logicguard-pass.png'),artifact('logicguard-interaction.png'),artifact('logicguard-finding.png')]},indent=2))
    browser.close()
