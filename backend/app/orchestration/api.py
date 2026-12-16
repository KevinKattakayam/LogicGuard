"""Loopback orchestration API; never delegates release authority to the target app."""
import json
import os
from typing import Literal
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse
from fastapi import FastAPI,HTTPException,Request,Query
from fastapi.responses import JSONResponse,Response,FileResponse
from pydantic import Field
from backend.app.contracts.models import StrictModel,TransitionContract,TypedOperation
from backend.app.assurance.bundle import load_bundle,_plain
from backend.app.assurance.replay import confirm
from backend.app.assurance.minimize import minimize
from backend.app.assurance.diagnosis import diagnose
from backend.app.planner.synthesis import Plan
from backend.app.verification.engine import execute
from backend.app.verification.interactions import evaluate_interactions
from backend.app.intent.approval import verify_approval
from .service import Orchestrator,DEMO_CANDIDATES,restore_workflow
from .platform_catalog import public_catalog,public_external_case,public_four_world_examples,public_matched_research
from .review import policy_impact,run_review,traceability_graph
from .trust_graph import build_trust_graph
from .simulator import simulate_policy,explore_decision_boundaries
from .evidence_review import evidence_applicability,review_plan,compare_release_evidence
from .subscription_experiment import compare_membership_policies
from .dossier import build_dossier
from backend.app.intent.mcap import refund_catalogue, subscription_catalogue
from backend.app.intent.counterfactual import compare_interpretations
from backend.app.security.auth import SessionManager
from backend.app.security.body_limit import BodyLimitMiddleware
from backend.app.security.attestation import load_private,load_public,verify_envelope,key_id

ROOT=Path(__file__).resolve().parents[3]

class ChangeInput(StrictModel):
    title: str = Field(min_length=3,max_length=120)
    requirement: str = Field(min_length=1,max_length=8000)
    old_limit_minor: int = Field(gt=0,le=10**12)
    new_limit_minor: int = Field(gt=0,le=10**12)
    old_cap_minor: int = Field(gt=0,le=10**12)
    new_cap_minor: int = Field(gt=0,le=10**12)
    max_actions: int = Field(default=40,ge=4,le=100)
    max_records: int = Field(default=12,ge=2,le=100)

class RevisionInput(ChangeInput):
    expected_revision: int = Field(ge=1)

class AnalyzeInput(StrictModel):
    mode: str = 'offline'

class SelectionInput(StrictModel):
    selected: dict[str,str]

class ApprovalInput(StrictModel):
    event_id: str = Field(min_length=2,max_length=100)

class SemanticReviewInput(StrictModel):
    revision: int = Field(ge=1)
    catalogue_identity: str = Field(pattern='^[0-9a-f]{64}$')
    interpretation_id: str = Field(min_length=1,max_length=120)
    question_id: str = Field(min_length=1,max_length=60)
    answer: str = Field(min_length=1,max_length=80)
    stance: Literal['AGREE','DISAGREE','UNCERTAIN']
    rationale: str = Field(min_length=3,max_length=1000)
    requirement_source_id: str | None = Field(default=None,max_length=100)

class IntentContractLinkInput(StrictModel):
    revision: int = Field(ge=1)
    feedback_id: str = Field(pattern='^[0-9a-f]{32}$')
    catalogue_identity: str = Field(pattern='^[0-9a-f]{64}$')
    contract_hash: str = Field(min_length=1,max_length=128)
    approval_event_id: str = Field(min_length=2,max_length=100)
    relation: Literal['CONFIRM','DISAGREE']

class EvidenceInspectionInput(StrictModel):
    envelope: dict
    expected_signer_key_id: str | None = Field(default=None,max_length=64)
    expected_contract_hash: str | None = Field(default=None,max_length=128)
    expected_candidate_hash: str | None = Field(default=None,max_length=128)
    expected_scope_id: Literal['BASE_TRANSITION_V1','ENHANCED_INTERACTION_V2'] | None = None

class LoginInput(StrictModel):
    token: str = Field(min_length=1,max_length=512)

class RunInput(StrictModel):
    change_id: str
    revision: int = Field(ge=1)
    candidate: str = 'correct'
    demo: bool = False
    trace_budget: int = Field(default=100,ge=1,le=100)
    operation_budget: int = Field(default=1000,ge=1,le=1000)
    scope_id: str = 'BASE_TRANSITION_V1'
    interaction_trace_budget: int = Field(default=3,ge=0,le=3)
    interaction_operation_budget: int = Field(default=100,ge=0,le=100)

class InteractionInput(StrictModel):
    change_id: str
    revision: int = Field(ge=1)
    candidate: str
    trace_budget: int = Field(default=3,ge=0,le=3)
    operation_budget: int = Field(default=100,ge=0,le=100)

class PolicySimulationInput(StrictModel):
    revision: int = Field(ge=1)
    amount_minor: int = Field(ge=1,le=10**12)
    pending_rule: Literal['ACTIVE_POLICY','CREATION_POLICY']
    proposed_limit_minor: int | None = Field(default=None,ge=1,le=10**12)

class BoundaryInput(StrictModel):
    revision: int = Field(ge=1)
    pending_rule: Literal['ACTIVE_POLICY','CREATION_POLICY']
    proposed_limit_minor: int | None = Field(default=None,ge=1,le=10**12)


def create_app(db_path: str='logicguard-app.db',*,demo_mode=False,enable_live=False,
               serve_frontend=True,max_concurrent=2,allowed_origin_ports=(5173,8000),
               bootstrap_token=None,signing_key_path=None,trusted_key_path=None,test_worker_delay=0,
               test_worker_crash=False,worker_timeout=60) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        try:yield
        finally:app.state.engine.shutdown()
    app=FastAPI(title='LogicGuard Orchestration API',version='0.6.0',lifespan=lifespan)
    token=bootstrap_token or os.getenv('LOGICGUARD_BOOTSTRAP_TOKEN')
    if not token and os.getenv('LOGICGUARD_BOOTSTRAP_TOKEN_FILE'):
        token_path=Path(os.environ['LOGICGUARD_BOOTSTRAP_TOKEN_FILE'])
        if token_path.stat().st_mode & 0o077:raise ValueError('bootstrap token file permissions must be 0600')
        token=token_path.read_text().strip()
    if not token:raise ValueError('LOGICGUARD_BOOTSTRAP_TOKEN is required')
    sessions=SessionManager(token)
    private=load_private(Path(signing_key_path or os.getenv('LOGICGUARD_SIGNING_KEY'))) if (signing_key_path or os.getenv('LOGICGUARD_SIGNING_KEY')) else None
    trusted=load_public(Path(trusted_key_path or os.getenv('LOGICGUARD_TRUSTED_PUBKEY'))) if (trusted_key_path or os.getenv('LOGICGUARD_TRUSTED_PUBKEY')) else None
    engine=Orchestrator(db_path,enable_live=enable_live,max_concurrent=max_concurrent,
                        signing_key=private,test_worker_delay=test_worker_delay,
                        test_worker_crash=test_worker_crash,worker_timeout=worker_timeout)
    app.state.engine=engine
    app.state.sessions=sessions

    @app.middleware('http')
    async def local_guard(request: Request,call_next):
        host=urlparse('http://'+request.headers.get('host','')).hostname
        if host not in ('127.0.0.1','localhost','testserver'):
            engine.store.audit('anonymous','HOST_REJECTED',request.url.path)
            return JSONResponse(status_code=403,content={'code':'HOST_DENIED','message':'loopback host required'})
        length=request.headers.get('content-length')
        if length and (not length.isdigit() or int(length)>4_000_000):
            return JSONResponse(status_code=413,content={'code':'REQUEST_TOO_LARGE','message':'request size limit exceeded'})
        if request.method in ('POST','PUT','PATCH','DELETE'):
            origin=request.headers.get('origin')
            if origin:
                parsed=urlparse(origin)
                allowed={'127.0.0.1','localhost'}
                if parsed.scheme not in ('http','https') or parsed.hostname not in allowed or parsed.port not in allowed_origin_ports:
                    engine.store.audit('anonymous','ORIGIN_REJECTED',request.url.path)
                    return JSONResponse(status_code=403,content={'code':'ORIGIN_DENIED','message':'origin not allowed'})
            has_body=request.headers.get('content-length','0')!='0' or request.headers.get('transfer-encoding')
            if request.url.path.startswith('/api/') and has_body and request.headers.get('content-type','').split(';')[0] != 'application/json':
                return JSONResponse(status_code=415,content={'code':'CONTENT_TYPE_REQUIRED','message':'application/json required'})
        if request.url.path.startswith('/api/') and request.url.path not in ('/api/status','/api/auth/login'):
            principal=sessions.get(request.cookies.get('lg_session'))
            if principal is None:
                if request.method in ('POST','PUT','PATCH','DELETE'):
                    engine.store.audit('anonymous','AUTH_REJECTED',request.url.path)
                return JSONResponse(status_code=401,content={'code':'AUTH_REQUIRED','message':'authentication required'})
            request.state.principal=principal
            if request.method in ('POST','PUT','PATCH','DELETE') and request.headers.get('x-csrf-token')!=principal.csrf:
                engine.store.audit(principal.id,'CSRF_REJECTED',request.url.path)
                return JSONResponse(status_code=403,content={'code':'CSRF_DENIED','message':'CSRF token required'})
        response=await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"
        response.headers['Cache-Control']='no-store' if request.url.path.startswith('/api/') else 'no-cache'
        return response

    @app.post('/api/auth/login')
    async def login(payload:LoginInput,request:Request):
        try:session,principal=sessions.login(payload.token)
        except PermissionError:
            engine.store.audit('anonymous','LOGIN_REJECTED')
            return JSONResponse(status_code=401,content={'code':'INVALID_CREDENTIALS','message':'invalid credentials'})
        except RuntimeError:
            engine.store.audit('anonymous','LOGIN_RATE_LIMITED')
            return JSONResponse(status_code=429,content={'code':'LOGIN_RATE_LIMITED','message':'try again later'})
        response=JSONResponse({'principal_id':principal.id,'role':principal.role,
                               'csrf_token':principal.csrf,'expires_at':principal.expires_at})
        response.set_cookie('lg_session',session,httponly=True,samesite='strict',secure=request.url.scheme=='https',
                            max_age=8*60*60,path='/api')
        engine.store.audit(principal.id,'LOGIN')
        return response

    @app.get('/api/auth/session')
    async def session(request:Request):
        principal=request.state.principal
        return {'principal_id':principal.id,'role':principal.role,'csrf_token':principal.csrf,
                'expires_at':principal.expires_at}

    @app.post('/api/auth/logout')
    async def logout(request:Request):
        principal=request.state.principal
        sessions.logout(request.cookies.get('lg_session'))
        response=JSONResponse({'logged_out':True})
        response.delete_cookie('lg_session',path='/api')
        engine.store.audit(principal.id,'LOGOUT')
        return response

    @app.exception_handler(KeyError)
    async def missing(request,exc):return JSONResponse(status_code=404,content={'code':'NOT_FOUND','message':str(exc)})
    @app.exception_handler(ValueError)
    async def invalid(request,exc):return JSONResponse(status_code=409,content={'code':'INVALID_STATE','message':str(exc)[:300]})
    @app.exception_handler(PermissionError)
    async def forbidden(request,exc):return JSONResponse(status_code=403,content={'code':'FORBIDDEN','message':str(exc)[:300]})
    @app.exception_handler(RuntimeError)
    async def busy(request,exc):return JSONResponse(status_code=429,content={'code':'BUSY','message':str(exc)[:300]})

    @app.get('/api/status')
    async def status():return {'service':'LogicGuard','demo_mode':demo_mode,'live_provider_enabled':enable_live,
                         'worker_mode':'local_process','signing_enabled':private is not None,
                         'trusted_key_configured':trusted is not None,
                         'provider_configured':bool(os.getenv('LOGICGUARD_LLM_URL') and os.getenv('LOGICGUARD_LLM_MODEL') and os.getenv('LOGICGUARD_LLM_API_KEY'))}

    @app.get('/api/overview')
    async def overview():
        changes=engine.list_changes();runs=engine.list_runs()
        return {'changes':changes[:8],'runs':runs[:8],
                'changes_requiring_clarification':sum(c['state']=='NEEDS_CLARIFICATION' for c in changes),
                'pending_approvals':sum(c['state']=='READY_FOR_REVIEW' for c in changes),
                'completed_runs':sum(r['state']=='COMPLETED' for r in runs),
                'confirmed_findings':sum(len(r['report']['blocking']) for r in runs if r['report']),
                'unresolved_subcases':sum(len(r['report']['unresolved']) for r in runs if r['report'])}

    @app.get('/api/platform/capabilities')
    async def capabilities():
        # Authenticated metadata only. There is deliberately no experimental
        # execution, approval, signing, or release-promotion route here.
        return public_catalog()

    @app.get('/api/platform/research-cases/oscar-e1-r1')
    async def oscar_e1_r1_case():
        # Curated, read-only research metadata. It cannot enter the release gate.
        return public_external_case()

    @app.get('/api/platform/research-cases/four-world')
    async def four_world_cases():
        return public_four_world_examples()

    @app.get('/api/platform/research-cases/oarcda-matched')
    async def oarcda_matched_cases():
        return public_matched_research()

    @app.get('/api/platform/research-cases/subscription')
    async def subscription_policy_cases(
        previous_grace_days: int = Query(default=7, ge=0, le=30),
        proposed_grace_days: int = Query(default=2, ge=0, le=30),
        existing_rule: Literal['ACTIVE_POLICY', 'CREATION_POLICY'] = Query(...),
    ):
        # Fixed, bounded synthetic reference histories. No target worker or gate path.
        return compare_membership_policies(previous_grace_days, proposed_grace_days, existing_rule)

    @app.get('/api/platform/research-cases/mcap-subscription')
    async def mcap_subscription(previous_grace_days: int = Query(default=7, ge=0, le=30),
                                proposed_grace_days: int = Query(default=2, ge=0, le=30)):
        # Finite reference analysis only; no approval, candidate or gate connection.
        return subscription_catalogue(previous_grace_days, proposed_grace_days)

    @app.get('/api/platform/research-cases/mcap-subscription/counterfactual')
    async def counterfactual_subscription(original: str = Query(min_length=1,max_length=120),
                                          alternative: str = Query(min_length=1,max_length=120),
                                          previous_grace_days: int = Query(default=7,ge=0,le=30),
                                          proposed_grace_days: int = Query(default=2,ge=0,le=30)):
        return compare_interpretations(subscription_catalogue(previous_grace_days,proposed_grace_days),
                                       original,alternative)

    @app.post('/api/changes',status_code=201)
    async def create_change(payload:ChangeInput,request:Request):
        result=engine.create(payload);engine.store.audit(request.state.principal.id,'CHANGE_CREATED',result['id'],{'revision':1});return result
    @app.get('/api/changes')
    async def list_changes():return engine.list_changes()
    @app.get('/api/changes/{ident}')
    async def get_change(ident:str):return engine.get_change(ident)
    @app.get('/api/changes/{ident}/mcap')
    async def mcap_refund(ident: str, revision: int = Query(ge=1)):
        return refund_catalogue(engine.get_change(ident, revision))
    @app.get('/api/changes/{ident}/counterfactual')
    async def counterfactual_refund(ident: str, revision: int = Query(ge=1),
                                    original: str = Query(min_length=1,max_length=120),
                                    alternative: str = Query(min_length=1,max_length=120)):
        return compare_interpretations(refund_catalogue(engine.get_change(ident,revision)),original,alternative)
    @app.post('/api/changes/{ident}/semantic-reviews',status_code=201)
    async def create_semantic_review(ident: str,payload:SemanticReviewInput,request:Request):
        change=engine.get_change(ident)
        if change['revision'] != payload.revision:raise ValueError('stale semantic review revision')
        if len(payload.rationale.strip())<3:raise ValueError('review rationale is required')
        catalogue=refund_catalogue(change)
        if payload.catalogue_identity != catalogue['catalogue_identity']:
            raise ValueError('stale interpretation catalogue')
        selected=next((i for i in catalogue['interpretations'] if i['id']==payload.interpretation_id),None)
        question=next((q for q in catalogue['questions'] if q['id']==payload.question_id),None)
        if selected is None or question is None or question['answers'].get(payload.interpretation_id)!=payload.answer:
            raise ValueError('unsupported interpretation answer')
        if payload.requirement_source_id and payload.requirement_source_id not in {s['source_id'] for s in change['request']['sources']}:
            raise ValueError('requirement source is not bound to this revision')
        principal=request.state.principal
        ident_review=engine.store.add_semantic_review(ident,payload.revision,payload.catalogue_identity,
            payload.interpretation_id,payload.question_id,payload.answer,payload.stance,
            payload.rationale.strip(),payload.requirement_source_id,principal.id)
        engine.store.audit(principal.id,'SEMANTIC_REVIEW_RECORDED',ident,
                           {'revision':payload.revision,'review_id':ident_review,'stance':payload.stance})
        return next(r for r in engine.store.list_semantic_reviews(ident,payload.revision) if r['id']==ident_review)
    @app.get('/api/changes/{ident}/semantic-reviews')
    async def get_semantic_reviews(ident: str,revision: int = Query(ge=1)):
        change=engine.get_change(ident,revision)
        current=engine.get_change(ident)
        catalogue=refund_catalogue(change)
        return {'schema_version':1,'kind':'ADVISORY_SEMANTIC_REVIEW_HISTORY','release_authority':False,
                'change_id':ident,'revision':revision,'current_revision':current['revision'],
                'catalogue_identity':catalogue['catalogue_identity'],
                'records':[{**r,'catalogue_binding':'MATCHES_RETAINED_CATALOGUE'
                            if r['catalogue_hash']==catalogue['catalogue_identity'] else 'STALE_CATALOGUE'}
                           for r in engine.store.list_semantic_reviews(ident,revision)]}
    @app.post('/api/changes/{ident}/intent-contract-links',status_code=201)
    async def confirm_intent_contract_link(ident:str,payload:IntentContractLinkInput,request:Request):
        if request.state.principal.role!='operator':raise PermissionError('operator required')
        change=engine.get_change(ident)
        if change['revision']!=payload.revision or change['state']!='APPROVED':
            raise ValueError('current approved revision required')
        approval=change['approval']
        if approval['contract_hash']!=payload.contract_hash or approval['approval_event_id']!=payload.approval_event_id:
            raise ValueError('approval identity mismatch')
        catalogue=refund_catalogue(change)
        if catalogue['catalogue_identity']!=payload.catalogue_identity:
            raise ValueError('stale interpretation catalogue')
        feedback=next((row for row in engine.store.list_semantic_reviews(ident,payload.revision)
                       if row['id']==payload.feedback_id),None)
        if feedback is None or feedback['catalogue_hash']!=payload.catalogue_identity:
            raise ValueError('feedback identity mismatch')
        clause=next((row for row in change['contract']['clauses'] if row['subject']==feedback['question_id']),None)
        if clause is None:raise ValueError('question has no approved contract clause')
        matches=clause['rule']==feedback['answer']
        if payload.relation=='CONFIRM' and feedback['stance']!='AGREE':
            raise ValueError('confirmation requires agreement feedback')
        if (payload.relation=='CONFIRM')!=matches:
            raise ValueError('declared relation disagrees with approved clause')
        link_id=engine.store.add_intent_contract_link(ident,payload.revision,payload.feedback_id,
            payload.catalogue_identity,payload.contract_hash,payload.approval_event_id,
            payload.relation,request.state.principal.id)
        engine.store.audit(request.state.principal.id,'INTENT_CONTRACT_LINK_RECORDED',ident,
                           {'revision':payload.revision,'link_id':link_id,'relation':payload.relation})
        return next(row for row in engine.store.list_intent_contract_links(ident,payload.revision)
                    if row['id']==link_id)
    @app.get('/api/changes/{ident}/intent-contract-links')
    async def get_intent_contract_links(ident:str,revision:int=Query(ge=1)):
        change=engine.get_change(ident,revision)
        current=engine.get_change(ident)
        return {'schema_version':1,'kind':'ADVISORY_INTENT_CONTRACT_LINKS','release_authority':False,
                'change_id':ident,'revision':revision,'current_revision':current['revision'],
                'approved_contract_hash':change['approval']['contract_hash'] if change['approval'] else None,
                'records':engine.store.list_intent_contract_links(ident,revision)}
    @app.get('/api/changes/{ident}/impact')
    async def get_policy_impact(ident:str):return policy_impact(engine.get_change(ident))
    @app.post('/api/changes/{ident}/simulate')
    async def simulate_change(ident:str,payload:PolicySimulationInput):
        return simulate_policy(engine.get_change(ident,payload.revision),payload.amount_minor,
                               payload.pending_rule,payload.proposed_limit_minor)
    @app.post('/api/changes/{ident}/boundaries')
    async def boundary_explorer(ident:str,payload:BoundaryInput):
        return explore_decision_boundaries(engine.get_change(ident,payload.revision),
                                           payload.pending_rule,payload.proposed_limit_minor)
    @app.get('/api/changes/{ident}/history')
    async def change_history(ident:str):
        revisions=engine.list_revisions(ident)
        runs=engine.list_runs(ident)
        return {'schema_version':1,'kind':'CONTRACT_EVOLUTION_HISTORY',
                'change_id':ident,'current_revision':revisions[-1]['revision'],
                'revisions':[{'revision':r['revision'],'created_at':r['created_at'],
                              'state':r['state'],'source_hashes':[s['content_hash'] for s in r['request']['sources']],
                              'old_policy':r['request']['draft_contract']['old_policy'],
                              'new_policy':r['request']['draft_contract']['new_policy'],
                              'selected_interpretations':r['selection'] or {},
                              'interpretation_values':[
                                  {'field':field,'hypothesis_id':hypothesis_id,
                                   'value':next((h['value'] for h in
                                     (r['analysis'] or {}).get('hypotheses',[])
                                     if h['hypothesis_id']==hypothesis_id),None)}
                                  for field,hypothesis_id in (r['selection'] or {}).items()],
                              'contract_hash':r['approval']['contract_hash'] if r['approval'] else None,
                              'runs':[{'id':run['id'],'state':run['state'],'decision':run['decision'],
                                       'scope_id':run['scope_id']} for run in runs if run['revision']==r['revision']]}
                             for r in revisions],
                'limitation':'Historical approval and evidence remain bound to their original revision.'}
    @app.get('/api/changes/{ident}/evidence-applicability')
    async def change_evidence_applicability(ident:str):
        current=engine.get_change(ident)
        return {'schema_version':1,'kind':'ADVISORY_EVIDENCE_APPLICABILITY',
                'release_authority':False,'change_id':ident,
                'current_revision':current['revision'],
                'current_contract_hash':current['approval']['contract_hash'] if current['approval'] else None,
                'runs':[evidence_applicability(current,run) for run in engine.list_runs(ident)],
                'limitation':'Earlier-revision evidence is not automatically reusable, even when policy values match.'}
    @app.get('/api/changes/{ident}/revisions/{revision}')
    async def get_revision(ident:str,revision:int):return engine.get_change(ident,revision)
    @app.post('/api/changes/{ident}/revisions',status_code=201)
    async def revise(ident:str,payload:RevisionInput,request:Request):
        result=engine.revise(ident,payload,payload.expected_revision)
        engine.store.audit(request.state.principal.id,'CHANGE_REVISED',ident,{'revision':result['revision']})
        return result
    @app.post('/api/changes/{ident}/analysis')
    async def analyze(ident:str,payload:AnalyzeInput,request:Request):
        result=engine.analyze(ident,payload.mode)
        engine.store.audit(request.state.principal.id,'INTENT_ANALYZED',ident,{'mode':payload.mode})
        return result
    @app.post('/api/changes/{ident}/experiments')
    async def experiments(ident:str):return engine.experiments(ident)
    @app.post('/api/changes/{ident}/selection')
    async def select(ident:str,payload:SelectionInput,request:Request):
        result=engine.select(ident,payload.selected)
        engine.store.audit(request.state.principal.id,'INTERPRETATIONS_SELECTED',ident,{'count':len(payload.selected)})
        return result
    @app.post('/api/changes/{ident}/approval')
    async def approve(ident:str,payload:ApprovalInput,request:Request):
        principal=request.state.principal
        if principal.role!='operator':raise PermissionError('reviewer permission required')
        result=engine.approve(ident,principal.id,payload.event_id)
        engine.store.audit(principal.id,'CONTRACT_APPROVED',ident,{'revision':result['revision'],
                           'contract_hash':result['approval']['contract_hash']})
        return result

    @app.get('/api/candidates')
    async def candidates():return [{'id':x,'label':x.replace('_',' ').title(),'demo_fault':x!='correct'}
                              for x in sorted(DEMO_CANDIDATES) if demo_mode or x=='correct']
    @app.post('/api/interactions/evaluate')
    async def evaluate_compound(payload:InteractionInput,request:Request):
        # Experimental on-demand probe. It does not alter the signed base-gate
        # scope or produce release-authorizing evidence.
        allowed={'correct','approval_bypasses_cap','cross_account_cap','recheck_creation_policy'}
        if payload.candidate not in allowed or (payload.candidate!='correct' and not demo_mode):
            raise PermissionError('experimental candidate not on controlled allowlist')
        row=engine.store.get_change(payload.change_id)
        if row is None:raise KeyError('change not found')
        if row['revision']!=payload.revision:raise ValueError('stale revision')
        workflow=restore_workflow(row)
        if workflow.state!='APPROVED':raise ValueError('interaction probes require approved intent')
        verify_approval(workflow.request,workflow.approved)
        report=evaluate_interactions(workflow.approved.contract,payload.candidate,
                                     trace_budget=payload.trace_budget,operation_budget=payload.operation_budget)
        engine.store.audit(request.state.principal.id,'EXPERIMENTAL_INTERACTION_EVALUATED',payload.change_id,
                           {'candidate':payload.candidate,'decision':report.decision,'scope':report.scope})
        return _plain(report)
    @app.get('/api/scenarios')
    async def scenarios():
        # Presets are inputs to the real analysis and verification engines, never verdicts.
        return [
            {'id':'correct','title':'Correct transition','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
             'old_limit_minor':1000000,'new_limit_minor':500000,'old_cap_minor':2000000,'new_cap_minor':2000000,'candidate':'correct'},
            {'id':'stale_pending','title':'Stale pending approval','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
             'old_limit_minor':1000000,'new_limit_minor':500000,'old_cap_minor':2000000,'new_cap_minor':2000000,'candidate':'stale_pending'},
            {'id':'retry_reset','title':'Duplicate payment across activation','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000. Preserve settled payments and retry protection.',
             'old_limit_minor':1000000,'new_limit_minor':500000,'old_cap_minor':2000000,'new_cap_minor':2000000,'candidate':'retry_reset'},
            {'id':'stale_cap','title':'Stale aggregate cap','requirement':'Reduce the account payout cap from ₹20,000 to ₹12,000. New payouts follow the active cap.',
             'old_limit_minor':1000000,'new_limit_minor':1000000,'old_cap_minor':2000000,'new_cap_minor':1200000,'candidate':'stale_cap'},
            {'id':'unresolved','title':'Unresolved pending intent','requirement':'Reduce the refund approval limit from ₹10,000 to ₹5,000.',
             'old_limit_minor':1000000,'new_limit_minor':500000,'old_cap_minor':2000000,'new_cap_minor':2000000,'candidate':'correct'},
        ]
    @app.post('/api/runs',status_code=202)
    async def start_run(payload:RunInput,request:Request):
        if payload.demo and not demo_mode:raise PermissionError('demonstration mode disabled')
        result=engine.start_run(payload.change_id,payload.revision,payload.candidate,
                                payload.trace_budget,payload.operation_budget,payload.demo,request.state.principal.id,
                                payload.scope_id,payload.interaction_trace_budget,
                                payload.interaction_operation_budget)
        engine.store.audit(request.state.principal.id,'RUN_STARTED',result['id'],{'candidate':payload.candidate})
        return result
    @app.post('/api/runs/{run_id}/cancel')
    async def cancel_run(run_id:str,request:Request):return engine.cancel_run(run_id,request.state.principal.id)
    @app.get('/api/runs')
    async def list_runs(change_id:str|None=None):return engine.list_runs(change_id)
    @app.get('/api/runs/{run_id}')
    async def get_run(run_id:str):return engine.get_run(run_id)
    def review_context(run_id):
        run=engine.get_run(run_id)
        change=engine.get_change(run['change_id'],run['revision'])
        bundle=json.loads(engine.bundle(run_id)) if run['has_bundle'] else None
        review=run_review(change,run,bundle.get('findings',[]) if bundle else [])
        return change,run,bundle,review
    def review_record(run_id):return review_context(run_id)[3]
    @app.get('/api/runs/{run_id}/review')
    async def get_review(run_id:str):return review_record(run_id)
    @app.get('/api/runs/{run_id}/traceability')
    async def get_traceability(run_id:str):
        change,run,bundle,review=review_context(run_id)
        return traceability_graph(change,run,review,bundle)
    def trust_graph_record(run_id):
        change,run,bundle,review=review_context(run_id)
        current=engine.get_change(run['change_id'])
        return build_trust_graph(change,current,run,review,
            traceability_graph(change,run,review,bundle),refund_catalogue(change),
            engine.store.list_semantic_reviews(run['change_id'],run['revision']),
            engine.store.list_intent_contract_links(run['change_id'],run['revision']),bundle)
    @app.get('/api/runs/{run_id}/trust-graph')
    async def get_trust_graph(run_id:str):return trust_graph_record(run_id)
    @app.get('/api/runs/{run_id}/review-plan')
    async def get_review_plan(run_id:str):
        change,run,bundle,review=review_context(run_id)
        graph=traceability_graph(change,run,review,bundle)
        return review_plan(change,run,review,graph)
    @app.get('/api/runs/{run_id}/compare/{other_id}')
    async def compare_runs(run_id:str,other_id:str):
        left_change,left,left_bundle,left_review=review_context(run_id)
        right_change,right,right_bundle,right_review=review_context(other_id)
        if left_change['id']!=right_change['id']:
            raise ValueError('comparison requires runs from the same change request')
        return compare_release_evidence(left,right,left_review,right_review,
            traceability_graph(left_change,left,left_review,left_bundle),
            traceability_graph(right_change,right,right_review,right_bundle))
    @app.get('/api/runs/{run_id}/review/export')
    async def export_review(run_id:str):
        raw=json.dumps(review_record(run_id),sort_keys=True,separators=(',',':'))
        return Response(content=raw,media_type='application/json',headers={
            'Content-Disposition':f'attachment; filename="logicguard-review-{run_id}.json"'})
    def dossier_record(run_id):
        run_change,run,bundle,review=review_context(run_id)
        current=engine.get_change(run['change_id'])
        catalogue=refund_catalogue(run_change)
        graph=traceability_graph(run_change,run,review,bundle)
        feedback=engine.store.list_semantic_reviews(run['change_id'],run['revision'])
        links=engine.store.list_intent_contract_links(run['change_id'],run['revision'])
        trust_graph=build_trust_graph(run_change,current,run,review,graph,catalogue,
                                     feedback,links,bundle)
        applicability=[evidence_applicability(current,item) for item in engine.list_runs(run['change_id'])]
        return build_dossier(current,run_change,run,review,graph,catalogue,
            feedback,applicability,policy_impact(run_change),links,trust_graph)
    @app.get('/api/runs/{run_id}/dossier')
    async def get_dossier(run_id:str):return dossier_record(run_id)
    @app.get('/api/runs/{run_id}/dossier/export')
    async def export_dossier(run_id:str):
        raw=json.dumps(dossier_record(run_id),sort_keys=True,separators=(',',':'))
        return Response(content=raw,media_type='application/json',headers={
            'Content-Disposition':f'attachment; filename="logicguard-dossier-{run_id}.json"'})
    @app.get('/api/runs/{run_id}/coverage')
    async def coverage(run_id:str):return engine.get_run(run_id)['report']
    @app.get('/api/runs/{run_id}/evidence')
    async def evidence(run_id:str):
        return Response(content=engine.bundle(run_id),media_type='application/json',
                        headers={'Content-Disposition':f'attachment; filename="logicguard-{run_id}.json"'})
    @app.get('/api/runs/{run_id}/attestation')
    async def attestation(run_id:str,request:Request):
        raw=engine.attestation(run_id)
        engine.store.audit(request.state.principal.id,'ATTESTATION_EXPORTED',run_id)
        return Response(content=raw,media_type='application/json',
                        headers={'Content-Disposition':f'attachment; filename="logicguard-attestation-{run_id}.json"'})
    @app.post('/api/evidence/verify')
    async def verify_evidence(request:Request):
        raw=await request.body()
        envelope=json.loads(raw)
        result=verify_envelope(envelope,trusted)
        # Imported evidence is inspection data, never an automatic release authorization.
        result['trusted_release_eligible']=False
        engine.store.audit(request.state.principal.id,'ATTESTATION_INSPECTED',detail={'key_id':result['key_id']})
        return result
    @app.post('/api/evidence/inspect')
    async def inspect_evidence(payload:EvidenceInspectionInput,request:Request):
        checked=verify_envelope(payload.envelope,trusted,
            expected_contract=payload.expected_contract_hash,
            expected_candidate=payload.expected_candidate_hash,
            expected_scope=payload.expected_scope_id)
        missing=[name for name,value in (
            ('signer_key_id',payload.expected_signer_key_id),
            ('contract_hash',payload.expected_contract_hash),
            ('candidate_hash',payload.expected_candidate_hash),
            ('scope_id',payload.expected_scope_id)) if not value]
        result={'schema_version':1,'kind':'INSPECTION_ONLY_SIGNED_EVIDENCE',
            'release_authority':False,'trusted_release_eligible':False,
            'schema_valid':checked['schema_valid'],'content_valid':checked['content_valid'],
            'signature_valid':checked['signature_valid'],'configured_key_trusted':checked['trusted_signer'],
            'expected_signer_match':bool(payload.expected_signer_key_id and
                                         payload.expected_signer_key_id==key_id(trusted)),
            'expected_contract_match':checked['contract_match'],
            'expected_candidate_match':checked['candidate_match'],
            'expected_scope_match':bool(payload.expected_scope_id and checked['scope_match']),
            'stored_decision':checked['stored_decision'],'missing_independent_expectations':missing,
            'all_supplied_bindings_match':not missing and bool(
                payload.expected_signer_key_id==key_id(trusted) and checked['contract_match'] and
                checked['candidate_match'] and checked['scope_match']),
            'limitation':'The key and expected identities must be obtained independently of the envelope. '
                         'This endpoint inspects only; it neither authorizes release nor attests honest execution.'}
        engine.store.audit(request.state.principal.id,'ATTESTATION_INSPECTED',
                           detail={'key_id':checked['key_id'],'inspection_only':True})
        return result
    @app.get('/api/audit')
    async def audit():return engine.store.list_audit()
    @app.get('/api/runs/{run_id}/details')
    async def details(run_id:str):
        bundle=json.loads(engine.bundle(run_id))
        return {'schema_version':bundle['schema_version'],'content_hash':bundle['content_hash'],
                'contract_hash':bundle['contract_hash'],'candidate_id':bundle['candidate_id'],
                'approval':bundle.get('intent_context',{}).get('approval'),
                'findings':bundle['findings'],'reductions':bundle['reductions'],
                'diagnoses':bundle['diagnoses'],'executions':bundle['executions']}

    def first_finding(run_id):
        bundle=json.loads(engine.bundle(run_id))
        entry=next((e for e in bundle['executions'] if e['result']['discrepancies']),None)
        if entry is None:raise ValueError('run has no finding')
        c=TransitionContract.model_validate_json(json.dumps(bundle['contract']))
        p=entry['plan']
        plan=Plan(p['trace_id'],p['obligation_id'],tuple(TypedOperation.model_validate_json(json.dumps(o)) for o in p['operations']),
                  p['activation_index'],p['reason'],p['status'])
        return c,plan,bundle['candidate_id']

    @app.post('/api/runs/{run_id}/replay')
    async def replay(run_id:str):
        c,p,candidate=first_finding(run_id)
        return _plain(confirm(c,p,candidate))
    @app.post('/api/runs/{run_id}/minimize')
    async def reduce(run_id:str):
        c,p,candidate=first_finding(run_id)
        original=confirm(c,p,candidate)
        return _plain(minimize(c,p,candidate,original))
    @app.post('/api/runs/{run_id}/diagnose')
    async def diagnosis(run_id:str):
        c,p,candidate=first_finding(run_id)
        original=confirm(c,p,candidate)
        return _plain(diagnose(c,p,original,candidate))

    @app.post('/api/evidence/import',status_code=201)
    async def import_evidence(request:Request):
        raw=await request.body()
        if len(raw)>4_000_000:raise HTTPException(413,'bundle too large')
        with NamedTemporaryFile(suffix='.json') as temp:
            Path(temp.name).write_bytes(raw)
            bundle=load_bundle(Path(temp.name))
        ident=engine.store.import_evidence(bundle['content_hash'],raw.decode())
        return {'id':ident,'trusted_for_release':False,'schema_version':bundle['schema_version'],
                'content_hash':bundle['content_hash'],
                'stored_decision':bundle.get('scoped_gate',bundle['gate'])['decision']}
    @app.get('/api/evidence/imports/{ident}')
    async def imported(ident:str):
        row=engine.store.get_imported(ident)
        if row is None:raise KeyError('import not found')
        return {'id':ident,'trusted_for_release':False,'content_hash':row['content_hash'],
                'bundle':json.loads(row['bundle_json'])}

    @app.get('/api/benchmarks')
    async def benchmarks():
        result=[]
        for phase in (2,3,4):
            path=ROOT/'benchmarks'/'raw'/f'phase{phase}.json'
            data=json.loads(path.read_text())
            result.append({'phase':phase,'rows':len(data.get('rows',data.get('sensitivity',{}).get('rows',[]))),
                           'raw_url':f'/api/benchmarks/{phase}'})
        return result
    @app.get('/api/benchmarks/{phase}')
    async def benchmark_raw(phase:int):
        if phase not in (2,3,4):raise KeyError('benchmark not found')
        path=ROOT/'benchmarks'/'raw'/f'phase{phase}.json'
        return json.loads(path.read_text())

    dist=ROOT/'frontend'/'dist'
    if serve_frontend and dist.is_dir():
        @app.get('/{path:path}',include_in_schema=False)
        async def spa(path:str):
            candidate=(dist/path).resolve()
            if not candidate.is_relative_to(dist.resolve()):raise HTTPException(404)
            return FileResponse(candidate if candidate.is_file() else dist/'index.html')
    app.add_middleware(BodyLimitMiddleware,max_bytes=4_000_000)
    return app
