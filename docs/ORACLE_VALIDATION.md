# Author-performed semantic oracle review

The expected outcomes in `tests/test_phase7.py` were reasoned from the approved refund clauses before invoking either implementation. This is a source-level and test-level author review, not independent external human approval.

| Case | Manually derived expectation |
| --- | --- |
| New cap increases from 900 to 1,400 minor units after 900 is paid | A further 500 is allowed; 501 is denied. The prior planner incorrectly used 500 as a claimed crossing. |
| Historical payouts total 1,300 and new cap is 1,200 | The historical PAID records and ledger remain. Any further approved payout is denied. |
| Pending 800, old limit 1,000, new limit 500 | ACTIVE_POLICY denies approval after activation; CREATION_POLICY approves under old provenance. |
| Prior approval 500, new limit 1,000, RECHECK_ON_PAYMENT | Payment remains eligible because 500 is within the new individual limit and cap. |
| Account `a1` has paid 500 and `a2` has its own approved 500 | `a2` payment is eligible under its own cap. Cross-account approval is denied. |
| Already PAID refund retried | No second payout, even after activation. |
| Rejected refund approved again | Rejection remains terminal. |
| Unsupported `REOPEN` operation | Typed input validation rejects it before execution. |

The reference model imports no candidate decision code; the candidate imports no reference decision code. Both were inspected for aggregate historical treatment, preserved approval, active recheck, account ownership, terminal states, duplicate payout and provenance. Independent source boundaries reduce common-mode risk but do not prove that the human interpretation or both implementations are correct. The cap-crossing defect was in the planner and gate coverage label, not in either business decision implementation.
