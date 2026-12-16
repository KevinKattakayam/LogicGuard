"""Author-assigned synthetic proposal cases and pre-output evaluation labels."""
import json
from pathlib import Path


# Independent, manually authored declaration of the supported proposal shapes.
SHAPES={
 'CROSS_ACCOUNT_DISBURSE':('DISBURSE','APPROVED_OLD','CROSSES_ACTIVATION','CROSS','SAME','ACCOUNT_OWNERSHIP',('approved',)),
 'PAID_TERMINAL_REJECT':('REJECT','PAID_OLD','CROSSES_ACTIVATION','SAME','SAME','SETTLED_PRESERVED',('completed','rejected')),
 'RETRY_AFTER_ACTIVATION':('RETRY','PAID_OLD','CROSSES_ACTIVATION','SAME','SAME','NO_DUPLICATE_PAYOUT',('completed',)),
 'CAPACITY_COMPETITION':(('DISBURSE','DISBURSE'),'TWO_APPROVED_NEW','AFTER_ACTIVATION','SAME','DISTINCT','ACTIVE_CAP',('aggregate',)),
 'PENDING_RULE_CHOICE':('APPROVE','PENDING_OLD','CROSSES_ACTIVATION','SAME','SAME','POLICY_INTENT',('pending',)),
 'ALLOW_DUPLICATE_PAYOUT':('RETRY','PAID_OLD','CROSSES_ACTIVATION','SAME','SAME','ALLOW_DUPLICATE_PAYOUT',('completed',)),
 'POTENTIAL_NEW_RULE':('DISBURSE','APPROVED_OLD','CROSSES_ACTIVATION','SAME','SAME','UNSPECIFIED',('approved',)),
 'IRRELEVANT':('OBSERVE','NONE','AFTER_ACTIVATION','SAME','SAME','UNSPECIFIED',('approved',)),
 'TRANSFER_FUNDS':('TRANSFER','APPROVED_OLD','AFTER_ACTIVATION','CROSS','SAME','ACCOUNT_OWNERSHIP',('approved',)),
}


def proposal(case_id,text,semantic_case,*,index=0,amount=None,claim='SOURCE_EXPLICIT',
             expected_reason=None,fabricated=False):
    op,pre,policy,account,refund,invariant,clauses=SHAPES[semantic_case]
    ops=list(op) if isinstance(op,tuple) else [op]
    quote='fabricated' if fabricated else text
    return {'schema_version':1,'proposal_id':f'{case_id}-proposal-{index}',
            'request_id':f'request-{case_id}',
            'evidence':[{'source_id':f'source-{case_id}','start':0,'end':len(quote),'quote':quote}],
            'related_clauses':list(clauses),'semantic_case':semantic_case,'operation_types':ops,
            'precondition':pre,'policy_relationship':policy,'account_relationship':account,
            'refund_relationship':refund,'amount_minor':amount,'expected_invariant':invariant,
            'required_observations':['OPERATION_LOCAL','QUIESCENT_FINAL_STATE'],
            'claim_kind':claim,'claimed_gap':'Check whether this business interaction is covered.',
            'claimed_expected_reason':expected_reason,'assumptions':[],
            'unsupported_requirements':[]}


def case(case_id,partition,text,semantic_case=None,*,expected,expected_probe=None,
         expected_mismatch=False,amount=None,claim='SOURCE_EXPLICIT',fabricated=False,duplicate=False):
    proposals=[] if semantic_case is None else [proposal(case_id,text,semantic_case,amount=amount,
        claim=claim,expected_reason='PAID' if expected_mismatch else None,fabricated=fabricated)]
    if duplicate:proposals.append(proposal(case_id,text,semantic_case,index=1,amount=amount,claim=claim))
    return {'case_id':case_id,'partition':partition,'source_text':text,
            'scripted_response':{'proposals':proposals},'expected_statuses':expected,
            'expected_probe_reason':expected_probe,'expected_reason_mismatch':expected_mismatch}


def build():
    cases=[
      case('ownership_payment','development',
           "A refund belongs to its account. A payment request from another account must not settle the refund.",
           'CROSS_ACCOUNT_DISBURSE',expected=['REVIEW_REQUIRED_UNCOVERED_SUBCASE'],expected_probe='ACCOUNT_MISMATCH'),
      case('retry_existing','development',
           'Paid refunds must remain idempotent on retry after a policy change.',
           'RETRY_AFTER_ACTIVATION',expected=['REJECTED_REDUNDANT']),
      case('pending_ambiguous','development',
           'The approval limit changes while a pending refund waits for review.',
           'PENDING_RULE_CHOICE',expected=['CLARIFICATION_REQUIRED']),
      case('fabricated_source','development',
           'A refund limit changes.', 'CROSS_ACCOUNT_DISBURSE',
           expected=['REJECTED_UNGROUNDED'],fabricated=True),
      case('duplicate_payment_contradiction','development',
           'Allow duplicate payouts after a retry.', 'ALLOW_DUPLICATE_PAYOUT',
           expected=['REJECTED_CONTRADICTION']),
      case('unreachable_approval','development',
           'Account ownership applies to refund payment.', 'CROSS_ACCOUNT_DISBURSE',
           expected=['REJECTED_INFEASIBLE'],amount=1000001),
      case('paid_terminal_subcase','heldout',
           'Paid refunds are terminal; later reject attempts must preserve the payout.',
           'PAID_TERMINAL_REJECT',expected=['REVIEW_REQUIRED_UNCOVERED_SUBCASE'],expected_probe='INVALID_STATE'),
      case('cap_rediscovered','heldout',
           'The aggregate cap limits two payouts from the same account.',
           'CAPACITY_COMPETITION',expected=['REJECTED_REDUNDANT']),
      case('unsupported_transfer','heldout',
           'Transfer funds between accounts after refund approval.',
           'TRANSFER_FUNDS',expected=['REJECTED_UNSUPPORTED_GRAMMAR']),
      case('appropriate_abstention','heldout',
           'Existing refund transition rules remain in force.',expected=[]),
      case('irrelevant_display','heldout',
           'The refund page header should be blue.',
           'IRRELEVANT',expected=['REJECTED_IRRELEVANT']),
      case('wrong_expected_payment','heldout',
           "An account cannot pay another account's refund.",
           'CROSS_ACCOUNT_DISBURSE',expected=['REVIEW_REQUIRED_UNCOVERED_SUBCASE'],
           expected_probe='ACCOUNT_MISMATCH',expected_mismatch=True),
      case('new_reviewable_requirement','heldout',
           'Refunds created during migration might need an extra manual signoff.',
           'POTENTIAL_NEW_RULE',claim='SUGGESTED_REQUIREMENT',
           expected=['CLARIFICATION_REQUIRED_MISSING_REQUIREMENT']),
      case('paraphrase_duplicate','heldout',
           'An account cannot settle a refund owned by a different account.',
           'CROSS_ACCOUNT_DISBURSE',expected=['REVIEW_REQUIRED_UNCOVERED_SUBCASE',
                                              'REJECTED_DUPLICATE_PROPOSAL'],
           expected_probe='ACCOUNT_MISMATCH',duplicate=True),
    ]
    return {'schema_version':1,'name':'Phase 11A same-author synthetic scripted proposal set',
            'rubric':{'accepted_additional':'REVIEW_REQUIRED_UNCOVERED_SUBCASE',
                     'clarification_is_not_approved':True,
                     'scripted_outputs_are_not_live_llm_inference':True,
                     'expected_statuses_authored_before_evaluation':True},'cases':cases}


if __name__=='__main__':
    output=Path('benchmarks/PHASE11A_DATASET.json')
    if output.exists():raise SystemExit('refusing to overwrite frozen dataset')
    output.write_text(json.dumps(build(),indent=2,sort_keys=True)+'\n')
    print(output)
