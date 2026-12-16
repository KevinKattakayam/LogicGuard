"""Bounded, unsigned layered evidence reuse over the existing four-world experiments.

Only declared in-process refund/inventory components are supported. The full path
always executes fresh worlds and never consults prior evidence or planner decisions.
"""
from __future__ import annotations
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from typing import Literal
import json, platform, importlib.metadata
from pydantic import Field, model_validator
from backend.app.contracts.models import StrictModel,Observation,TypedOperation
from backend.app.reference.model import ReferenceModel
from backend.app.demo.service import RefundService
from backend.app.experimental.oracle_assurance.worlds import _reference_fault
from backend.app.experimental.cross_domain.models import InventoryObservation,InventoryOperation
from backend.app.experimental.contract_delta.witnesses import refund_contract_pair,inventory_contract_pair,PairedPlan
from backend.app.experimental.contract_delta.versions import VersionedInventoryReference,VersionedInventoryTarget
from backend.app.experimental.contract_delta.negative_control import ReopenCompletedTarget
from backend.app.experimental.contract_delta.runner import refund_projection,inventory_projection
from backend.app.experimental.contract_delta.refund_properties import check_refund_delta_properties
from backend.app.experimental.contract_delta.temporal import check_inventory_v2
from .outcome_property import check_outcomes

ROOT=Path(__file__).resolve().parents[4]
WORLDS=('previous_reference','updated_reference','previous_target','updated_target')
METHODS=('B0_FULL','B1_GLOBAL','B2_EXECUTION','B3_EXACT_LAYER','PROPOSED_TYPED')
SOURCE_PATHS={
 'refund_reference':('backend/app/reference/model.py','backend/app/contracts/models.py'),
 'refund_target':('backend/app/demo/service.py','backend/app/contracts/models.py'),
 'inventory_reference':('backend/app/experimental/cross_domain/reference.py','backend/app/experimental/cross_domain/models.py','backend/app/experimental/contract_delta/versions.py'),
 'inventory_target':('backend/app/experimental/cross_domain/target.py','backend/app/experimental/cross_domain/models.py','backend/app/experimental/contract_delta/versions.py','backend/app/experimental/contract_delta/negative_control.py'),
 'refund_property':('backend/app/experimental/cross_domain/refund_terminal.py',),
 'inventory_property':('backend/app/experimental/cross_domain/properties.py','backend/app/experimental/contract_delta/temporal.py','backend/app/experimental/incremental_assurance/outcome_property.py'),
 'normalizer':('backend/app/experimental/incremental_assurance/engine.py','backend/app/experimental/cross_domain/models.py','backend/app/contracts/models.py'),
 'classifier':('backend/app/experimental/incremental_assurance/engine.py',),
 'harness':('backend/app/experimental/incremental_assurance/engine.py',),
}

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,default=str)
def identity(value):return sha256(canonical(value).encode()).hexdigest()

def file_identity(paths):
    return identity({p:sha256((ROOT/p).read_bytes()).hexdigest() for p in paths})

class DependencyNode(StrictModel):
    name: str=Field(min_length=1)
    digest: str=Field(min_length=64,max_length=64)
    depends_on: tuple[str,...]=()

class DependencyManifest(StrictModel):
    schema_version: Literal[1]=1
    complete: bool
    nodes: tuple[DependencyNode,...]

    @model_validator(mode='after')
    def valid_graph(self):
        names={n.name for n in self.nodes}
        if len(names)!=len(self.nodes):raise ValueError('duplicate dependency name')
        graph={n.name:n.depends_on for n in self.nodes}
        if any(len(n.digest)!=64 or any(c not in '0123456789abcdef' for c in n.digest) for n in self.nodes):
            raise ValueError('invalid digest')
        if any(d not in names for n in self.nodes for d in n.depends_on):raise ValueError('missing dependency')
        visited=set();active=set()
        def visit(n):
            if n in active:raise ValueError('dependency cycle')
            if n in visited:return
            active.add(n)
            for d in graph[n]:visit(d)
            active.remove(n);visited.add(n)
        for n in graph:visit(n)
        return self


def seal_layer(kind,input_id,payload):
    data={'kind':kind,'input_identity':input_id,'payload':payload}
    return {**data,'sha256':identity(data)}

def valid_layer(layer):
    return isinstance(layer,dict) and layer.get('sha256')==identity({k:v for k,v in layer.items() if k!='sha256'}) and isinstance(layer.get('payload'),(list,dict))

def seal_record(record):
    body={k:v for k,v in record.items() if k!='integrity_sha256'}
    return {**body,'integrity_sha256':identity(body)}

def valid_record(record):
    if not isinstance(record,dict) or record.get('scope')!='UNSIGNED_V2D_EXPERIMENT':return False
    if record.get('integrity_sha256')!=identity({k:v for k,v in record.items() if k!='integrity_sha256'}):return False
    try:DependencyManifest.model_validate_json(canonical(record['manifest']))
    except (ValueError,KeyError):return False
    return all(valid_layer(layer) for history in record.get('histories',{}).values()
               for world in history.get('worlds',{}).values()
               for layer in world.values()) and all(valid_layer(h['finding']) for h in record.get('histories',{}).values())


def configuration(protocol,config_id):
    amendment_path=ROOT/'docs/V2D_PROTOCOL_AMENDMENT_V1.json'
    amendment=json.loads(amendment_path.read_text())
    if sha256(amendment_path.read_bytes()).hexdigest()!=(ROOT/'docs/V2D_PROTOCOL_AMENDMENT_V1.sha256').read_text().split()[0]:
        raise ValueError('configuration amendment hash mismatch')
    if amendment['parent_protocol_sha256']!=sha256((ROOT/'docs/V2D_FROZEN_PROTOCOL.json').read_bytes()).hexdigest():
        raise ValueError('V2-D protocol identity mismatch')
    if amendment['source_v2c_protocol_sha256']!=sha256((ROOT/'docs/V2C_FROZEN_PROTOCOL.json').read_bytes()).hexdigest():
        raise ValueError('V2-C configuration identity mismatch')
    return amendment['configuration_values'][config_id]


def context(protocol,case,revision):
    conf=configuration(protocol,case['configuration']);domain=case['domain']
    if domain=='refund':old,new,delta,plans=refund_contract_pair(conf);base=None
    else:base,old,new,delta,plans=inventory_contract_pair(conf)
    faults={name:'correct' for name in WORLDS}
    if case['change_kind']=='PROPERTY_V2_TO_STRICT_V3':
        faults['updated_reference']='REOPEN_COMPLETED';faults['updated_target']='REOPEN_COMPLETED_OUTPUT'
    elif revision=='current' and case['change_kind']=='UPDATED_CANDIDATE_FAULT':faults['updated_target']=case['source_fault']
    elif revision=='current' and case['change_kind']=='UPDATED_REFERENCE_FAULT':faults['updated_reference']=case['source_fault']
    required=[case['prior_witness']]
    if revision=='current' and case['change_kind']=='ADD_REQUIRED_WITNESS':required.append(case['additional_witness'])
    if revision=='current' and case['change_kind']=='REPLACE_WITH_PRESERVATION_WITNESS':required=[case['replacement_witness']]
    if 'TERMINAL_REPEAT' in required:
        from backend.app.experimental.cross_domain.planning import inventory_plans
        from backend.app.experimental.contract_delta.witnesses import _plan
        p=next(x for x in inventory_plans(base,conf['receipt'],max(2,conf['receipt']//2)) if x.obligation_id=='TERMINAL_PRESERVATION')
        plans['TERMINAL_REPEAT']=_plan('inventory','TERMINAL_REPEAT','NEGATIVE',p.operations)
    normalizer='OMIT_REASON_UNRESOLVED' if revision=='prior' and case['change_kind']=='OMIT_REASON_TO_FULL' else 'FULL'
    property_rule='V3_STRICT' if revision=='current' and case['change_kind'] in ('PROPERTY_V2_TO_STRICT_V3','ADD_REQUIRED_WITNESS') and domain=='inventory' else 'V2'
    # The added obligation is evaluation-only; it does not enter target execution.
    obligation_version='NEW_REQUIRED_WITNESS' if revision=='current' and case['change_kind']=='ADD_REQUIRED_WITNESS' else 'V2C_ORIGINAL'
    return {'case':case,'revision':revision,'domain':domain,'config':conf,'base':base,'old':old,'new':new,'delta':delta,
            'plans':plans,'required':tuple(required),'faults':faults,'normalizer':normalizer,'property_rule':property_rule,
            'obligation_version':obligation_version,'display_metadata':'changed' if revision=='current' and case['change_kind']=='METADATA_ONLY' else 'original'}


def manifest(ctx):
    domain=ctx['domain'];node=[]
    def add(name,value,deps=()):
        existing={n.name:n.digest for n in node}
        if any(d not in existing for d in deps):raise ValueError('dependency not defined before consumer')
        digest=identity({'value':value,'dependencies':{d:existing[d] for d in deps}})
        node.append(DependencyNode(name=name,digest=digest,depends_on=tuple(deps)))
    source={k:file_identity(v) for k,v in SOURCE_PATHS.items()}
    for key,digest in source.items():add('source:'+key,digest)
    runtime={'python':platform.python_version(),'pydantic':importlib.metadata.version('pydantic'),'sqlite':__import__('sqlite3').sqlite_version}
    add('runtime',runtime)
    add('fixture',ctx['config'])
    add('contract:previous',ctx['delta'].previous_contract_hash)
    add('contract:updated',ctx['delta'].updated_contract_hash)
    add('delta',ctx['delta'].content_hash(),('contract:previous','contract:updated'))
    add('obligations',{'required':ctx['required'],'version':ctx['obligation_version']},('delta',))
    add('normalization',{'mode':ctx['normalizer'],'source':source['normalizer']},('source:normalizer',))
    add('property',{'mode':ctx['property_rule'],'source':source[domain+'_property']},('source:'+domain+'_property',))
    for w in ctx['required']:
        plan=ctx['plans'][w]
        add('witness:'+w,[op.model_dump(mode='json') for op in plan.operations],('fixture',))
        for world in WORLDS:
            impl=domain+('_reference' if world.endswith('reference') else '_target')
            contract='contract:previous' if world.startswith('previous') else 'contract:updated'
            add('execution:'+w+':'+world,{'source':source[impl],'fault':ctx['faults'][world],
                'contract':ctx['delta'].previous_contract_hash if world.startswith('previous') else ctx['delta'].updated_contract_hash,
                'witness':[op.model_dump(mode='json') for op in plan.operations], 'fixture':ctx['config'],'runtime':runtime},
                ('source:'+impl,'source:harness',contract,'fixture','runtime','witness:'+w))
    return DependencyManifest(complete=True,nodes=tuple(node))


def _world_input(manifest_obj,witness,world):return next(n.digest for n in manifest_obj.nodes if n.name=='execution:'+witness+':'+world)

def execute_world(ctx,witness,world):
    ops=ctx['plans'][witness].operations;contract=ctx['old'] if world.startswith('previous') else ctx['new']
    fault=ctx['faults'][world]
    if ctx['domain']=='refund':
        if world.endswith('reference'):
            model=ReferenceModel(contract)
            observations=[]
            for op in ops:
                obs=model.apply(op)
                if fault!='correct':obs=_reference_fault(obs,op,contract,fault)
                observations.append(obs)
        else:
            target=RefundService(contract,fault=None if fault=='correct' else fault)
            try:observations=[target.execute(op) for op in ops]
            finally:target.db.close()
    else:
        base=ctx['base']
        if world.endswith('reference'):
            model=VersionedInventoryReference(base,contract,None if fault=='correct' else fault)
            observations=[model.apply(op) for op in ops]
        else:
            if fault=='REOPEN_COMPLETED_OUTPUT':target=ReopenCompletedTarget(base,contract)
            else:target=VersionedInventoryTarget(base,contract,
                None if fault in ('correct','FULL_ONLY') else fault,force_full_only=fault=='FULL_ONLY')
            try:observations=[target.execute(op) for op in ops]
            finally:target.close()
    return [x.model_dump(mode='json') for x in observations]


def _raw_complete(raw,ops):
    return isinstance(raw,list) and len(raw)==len(ops) and all(isinstance(x,dict) and
        x.get('operation_id')==op.operation_id and isinstance(x.get('accepted'),bool) and isinstance(x.get('reason'),str) and
        ('records' in x and 'ledger' in x if isinstance(op,TypedOperation) else all(k in x for k in ('reservations','stock','shipments')))
        for x,op in zip(raw,ops))


def normalize(raw,mode):
    if mode=='FULL':return deepcopy(raw)
    if mode=='OMIT_REASON_UNRESOLVED':
        result=deepcopy(raw)
        for x in result:x.pop('reason',None)
        return result
    raise ValueError('unsupported normalization')


def _typed(ctx,items):
    cls=Observation if ctx['domain']=='refund' else InventoryObservation
    try:return tuple(cls.model_validate_json(canonical(item)) for item in items)
    except (ValueError,TypeError):return None


def evaluate_world(ctx,witness,world,items):
    observations=_typed(ctx,items)
    if observations is None:return {'status':'UNRESOLVED','violations':[],'unresolved':['required normalized response/state missing']}
    ops=ctx['plans'][witness].operations
    if ctx['domain']=='refund':base=asdict(check_refund_delta_properties(ctx['old'] if world.startswith('previous') else ctx['new'],ops,observations))
    else:base=asdict(check_inventory_v2(ctx['base'],ops,observations))
    if ctx['domain']=='inventory' and ctx['property_rule']=='V3_STRICT':
        outcome=asdict(check_outcomes(ops,observations,'STRICT_REJECTION'))
        statuses=(base['status'],outcome['status'])
        violations=sorted(set(base['violations'])|set(outcome['violations']))
        unresolved=list(base.get('unresolved',()))+list(outcome['unresolved'])
        status='UNRESOLVED' if 'UNRESOLVED' in statuses else 'VIOLATED' if 'VIOLATED' in statuses else 'SATISFIED'
        return {'status':status,'violations':violations,'unresolved':unresolved,'base_v2':base,'outcome_v3':outcome}
    return {'status':base['status'],'violations':list(base['violations']),'unresolved':list(base.get('unresolved',())),'base_v2':base}


def assess_history(ctx,witness,worlds,properties):
    typed={world:_typed(ctx,worlds[world]) for world in WORLDS}
    if any(v is None for v in typed.values()) or any(x['status']=='UNRESOLVED' for x in properties.values()):
        return {'findings':['UNRESOLVED_OBSERVATION'],'previous_discrepancy_indices':[],
                'updated_discrepancy_indices':[],'reference_change_indices':[], 'target_change_indices':[],
                'unresolved':['required operation response or business state unavailable']}
    ops=ctx['plans'][witness].operations
    olddiff=[i for i,(a,b) in enumerate(zip(typed['previous_reference'],typed['previous_target'])) if a!=b]
    newdiff=[i for i,(a,b) in enumerate(zip(typed['updated_reference'],typed['updated_target'])) if a!=b]
    project=refund_projection if ctx['domain']=='refund' else inventory_projection
    oldnew=[i for i,(op,a,b) in enumerate(zip(ops,typed['previous_reference'],typed['updated_reference'])) if project(a,op)!=project(b,op)]
    targetchange=[i for i,(op,a,b) in enumerate(zip(ops,typed['previous_target'],typed['updated_target'])) if project(a,op)!=project(b,op)]
    rp=properties['updated_reference'];tp=properties['updated_target']
    findings=[]
    if rp['status']=='VIOLATED' and tp['status']=='VIOLATED' and not newdiff:findings.append('SHARED_SEMANTIC_VIOLATION')
    elif rp['status']=='VIOLATED' and tp['status']!='VIOLATED':findings.append('ORACLE_CONFLICT')
    elif tp['status']=='VIOLATED' and rp['status']!='VIOLATED':findings.append('APPLICATION_PROPERTY_VIOLATION')
    if newdiff:
        findings.append('MISSING_CHANGE' if oldnew and targetchange!=oldnew else 'APPLICATION_DISCREPANCY')
    elif oldnew and targetchange==oldnew and not findings:findings.append('EXPECTED_CHANGE')
    elif not oldnew and not targetchange and not findings:findings.append('BOUNDED_PRESERVATION')
    elif not findings:findings.append('UNRESOLVED_RELATION')
    return {'findings':findings,'previous_discrepancy_indices':olddiff,'updated_discrepancy_indices':newdiff,
            'reference_change_indices':oldnew,'target_change_indices':targetchange,'unresolved':[]}


def _layer_or_compute(kind,input_id,compute,old_layer,method,counters,decisions,label):
    if method in ('B3_EXACT_LAYER','PROPOSED_TYPED') and valid_layer(old_layer) and old_layer['input_identity']==input_id:
        decisions.append({'layer':label,'decision':'REUSE_EXACT_INPUT','lineage_sha256':old_layer['sha256']})
        counters['reused_'+kind]+=1
        return deepcopy(old_layer)
    payload=compute();counters['computed_'+kind]+=1
    decisions.append({'layer':label,'decision':'RECOMPUTE_'+kind.upper(),
                      'reason':'ABSENT_OR_CHANGED_INPUT' if old_layer else 'NO_PRIOR_LAYER',
                      'prior_sha256':old_layer.get('sha256') if isinstance(old_layer,dict) else None})
    return seal_layer(kind,input_id,payload)


def run_revision(ctx,method='PROPOSED_TYPED',prior=None,manifest_override=None,trusted_prior_sha256=None):
    if method not in METHODS:raise ValueError('unsupported method')
    started=perf_counter();actual_manifest=manifest(ctx);m=manifest_override or actual_manifest
    if not isinstance(m,DependencyManifest):m=DependencyManifest.model_validate_json(canonical(m))
    stale_manifest=m!=actual_manifest
    prior_valid=valid_record(prior) and trusted_prior_sha256==prior.get('integrity_sha256') if prior is not None else False
    decisions=[];counters={k:0 for k in ('executed_worlds','candidate_operations','reference_operations','computed_raw','reused_raw','computed_normalized','reused_normalized','computed_property','reused_property','computed_finding','reused_finding')}
    if prior is not None and not prior_valid:decisions.append({'layer':'all','decision':'REJECT_PRIOR_INTEGRITY'})
    if not m.complete:
        decisions.append({'layer':'all','decision':'FULL_FALLBACK_INCOMPLETE_MANIFEST'})
        m=actual_manifest;prior_valid=False
    elif stale_manifest:
        decisions.append({'layer':'all','decision':'REJECT_STALE_MANIFEST'})
        m=actual_manifest;prior_valid=False
    global_input=identity({'manifest':m.model_dump(mode='json'),'required':ctx['required']})
    if method=='B1_GLOBAL' and prior_valid and prior.get('global_input_identity')==global_input:
        result=deepcopy(prior);result['method']=method;result['revision']=ctx['revision'];result['decisions']=[{'layer':'all','decision':'REUSE_EXACT_GLOBAL_INPUT','lineage_sha256':prior['integrity_sha256']}];result['counters']=counters;result['elapsed_seconds']=perf_counter()-started
        return seal_record(result)
    if method in ('B0_FULL','B1_GLOBAL'):
        prior_valid=False
    histories={}
    for witness in ctx['required']:
        plan=ctx['plans'][witness];old_history=prior.get('histories',{}).get(witness,{}) if prior_valid else {}
        world_layers={}
        for world in WORLDS:
            old_world=old_history.get('worlds',{}).get(world,{})
            exec_input=_world_input(m,witness,world)
            old_raw=old_world.get('raw');raw_reusable=prior_valid and valid_layer(old_raw) and old_raw['input_identity']==exec_input and _raw_complete(old_raw['payload'],plan.operations)
            if method=='B0_FULL' or not raw_reusable:
                raw=seal_layer('raw',exec_input,execute_world(ctx,witness,world))
                counters['executed_worlds']+=1;counters['computed_raw']+=1
                counters['reference_operations' if world.endswith('reference') else 'candidate_operations']+=len(plan.operations)
                decisions.append({'layer':witness+':'+world+':raw','decision':'FRESH_EXECUTION',
                                  'reason':'B0_OR_CHANGED_OR_INCOMPLETE_EXECUTION_INPUT','prior_sha256':old_raw.get('sha256') if isinstance(old_raw,dict) else None})
            else:
                raw=deepcopy(old_raw);counters['reused_raw']+=1
                decisions.append({'layer':witness+':'+world+':raw','decision':'REUSE_EXACT_EXECUTION','lineage_sha256':old_raw['sha256']})
            norm_input=identity({'raw':raw['sha256'],'mode':ctx['normalizer'],'source':file_identity(SOURCE_PATHS['normalizer'])})
            norm=_layer_or_compute('normalized',norm_input,lambda:normalize(raw['payload'],ctx['normalizer']),
                old_world.get('normalized') if prior_valid else None,method if method!='B2_EXECUTION' else 'B0_FULL',counters,decisions,witness+':'+world+':normalized')
            prop_input=identity({'normalized':norm['sha256'],'rule':ctx['property_rule'],
                'source':file_identity(SOURCE_PATHS[ctx['domain']+'_property']),
                'contract':ctx['delta'].previous_contract_hash if world.startswith('previous') else ctx['delta'].updated_contract_hash,
                'operations':[x.model_dump(mode='json') for x in plan.operations]})
            prop=_layer_or_compute('property',prop_input,lambda:evaluate_world(ctx,witness,world,norm['payload']),
                old_world.get('property') if prior_valid else None,method if method!='B2_EXECUTION' else 'B0_FULL',counters,decisions,witness+':'+world+':property')
            world_layers[world]={'raw':raw,'normalized':norm,'property':prop}
        finding_input=identity({'worlds':{w:{'normal':world_layers[w]['normalized']['sha256'],'property':world_layers[w]['property']['sha256']} for w in WORLDS},
            'delta':ctx['delta'].content_hash(),'witness':plan.declaration.content_hash(),
            'obligation_version':ctx['obligation_version'],'classifier':file_identity(SOURCE_PATHS['classifier'])})
        old_finding=old_history.get('finding') if prior_valid else None
        finding=_layer_or_compute('finding',finding_input,lambda:assess_history(ctx,witness,
            {w:world_layers[w]['normalized']['payload'] for w in WORLDS},
            {w:world_layers[w]['property']['payload'] for w in WORLDS}),old_finding,
            method if method!='B2_EXECUTION' else 'B0_FULL',counters,decisions,witness+':finding')
        histories[witness]={'witness_id':plan.declaration.witness_id,'worlds':world_layers,'finding':finding}
    coverage={w:histories[w]['finding']['payload']['findings']!=['UNRESOLVED_OBSERVATION'] for w in ctx['required']}
    result={'schema_version':1,'scope':'UNSIGNED_V2D_EXPERIMENT','case_id':ctx['case']['id'],
            'revision':ctx['revision'],'domain':ctx['domain'],'method':method,'manifest':m.model_dump(mode='json'),
            'global_input_identity':global_input,'delta_identity':ctx['delta'].content_hash(),
            'required_witnesses':list(ctx['required']),'histories':histories,'coverage':coverage,
            'unresolved':[] if all(coverage.values()) else ['required observation or witness coverage unresolved'],
            'decisions':decisions,'counters':counters,'elapsed_seconds':perf_counter()-started,
            'lineage_prior_sha256':prior['integrity_sha256'] if prior_valid else None}
    return seal_record(result)


def semantic_projection(record):
    return {'required_witnesses':record['required_witnesses'],'coverage':record['coverage'],'unresolved':record['unresolved'],
            'histories':{k:{'worlds':{w:{'observations':h['worlds'][w]['normalized']['payload'],
                    'property':h['worlds'][w]['property']['payload']} for w in WORLDS},
                    'finding':h['finding']['payload']} for k,h in record['histories'].items()}}
