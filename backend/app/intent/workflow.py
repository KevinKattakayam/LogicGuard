"""Dashboard-facing service layer with explicit local review lifecycle."""
from dataclasses import replace
from pathlib import Path
from backend.app.intent.models import ChangeRequest
from backend.app.intent.analysis import analyze_offline, analyze_with_provider
from backend.app.intent.consistency import check_consistency
from backend.app.intent.disambiguation import synthesize
from backend.app.intent.approval import approve, verify_approval, ApprovedIntent
from backend.app.assurance.gate import decide, GateReport
from backend.app.assurance.bundle import export_bundle


class IntentWorkflow:
    def __init__(self, request: ChangeRequest):
        self.request=request
        self.state='DRAFT'
        self.analysis=None
        self.experiments=None
        self.selection=None
        self.approved=None
        self.report=None
        self.records=()
        self.provider_error=None

    def analyze(self,provider=None,offline_fallback=False):
        if self.state not in ('DRAFT','ANALYZED','NEEDS_CLARIFICATION','CONFLICTED'):
            raise ValueError('analysis not allowed in current review state')
        if provider is None:
            result=analyze_offline(self.request)
        else:
            try:
                result=analyze_with_provider(self.request,provider)
            except Exception as exc:
                from backend.app.intent.provider import ProviderError
                if not offline_fallback or not isinstance(exc,(ProviderError,ValueError)):
                    raise
                self.provider_error=exc.code if isinstance(exc,ProviderError) else 'INVALID_PROVIDER_OUTPUT'
                result=analyze_offline(self.request)
        self.analysis=result
        self.state='CONFLICTED' if check_consistency(self.request,result) else result.status
        return result

    def list_hypotheses(self):
        return () if self.analysis is None else self.analysis.hypotheses

    def distinguishing_experiments(self):
        if self.analysis is None:raise ValueError('analyze first')
        self.experiments=synthesize(self.request,self.analysis)
        return self.experiments

    def conflicts(self):
        if self.analysis is None:raise ValueError('analyze first')
        return check_consistency(self.request,self.analysis)

    def select(self, selected: dict[str,str]):
        if self.analysis is None or self.state=='CONFLICTED':
            raise ValueError('unresolved conflict or missing analysis')
        fields={h.field for h in self.analysis.hypotheses}
        if set(selected)!=fields or any(not any(h.field==f and h.hypothesis_id==i for h in self.analysis.hypotheses)
                                            for f,i in selected.items()):
            raise ValueError('explicit supported selection required for each field')
        if any(a.status!='SUPPORTED' for a in self.analysis.ambiguities):
            raise ValueError('unsupported ambiguity cannot be selected into executable contract')
        self.selection=dict(selected)
        self.state='READY_FOR_REVIEW'

    def approve(self,reviewer_id: str,event_id: str):
        if self.state!='READY_FOR_REVIEW' or self.selection is None:
            raise ValueError('review selection required before approval')
        if self.analysis.ambiguities and self.experiments is None:
            raise ValueError('distinguishing analysis must be presented before ambiguity approval')
        self.approved=approve(self.request,self.analysis,self.selection,reviewer_id,event_id)
        self.state='APPROVED'
        return self.approved

    def supersede(self):
        if self.state!='APPROVED':raise ValueError('only approved intent can be superseded')
        self.approved=ApprovedIntent(self.approved.contract,
                                    self.approved.record.model_copy(update={'status':'SUPERSEDED'}))
        self.state='SUPERSEDED'

    def verify(self,candidate_id='correct'):
        if self.state!='APPROVED' or self.approved is None:
            self.report=GateReport('HOLD',('UNRESOLVED_INTENT',),self.request.draft_contract.authority_hash(),
                candidate_id,self.request.draft_contract.fixture_id,(),(),(),(),0,0,0,0,False)
            self.records=()
            return self.report
        try:
            verify_approval(self.request,self.approved)
        except ValueError:
            self.report=GateReport('HOLD',('STALE_INTENT_APPROVAL',),self.approved.contract.authority_hash(),
                candidate_id,self.approved.contract.fixture_id,(),(),(),(),0,0,0,0,False)
            self.records=()
            return self.report
        self.report,self.records=decide(self.approved.contract,candidate_id)
        return self.report

    def export(self,path: Path):
        if self.state!='APPROVED' or self.report is None:
            raise ValueError('approved verified intent required for export')
        verify_approval(self.request,self.approved)
        context={'request':self.request,'analysis':self.analysis,'experiments':self.experiments,
                 'approval':self.approved.record,'provider_error':self.provider_error}
        return export_bundle(self.approved.contract,self.report,self.records,path,intent_context=context)
