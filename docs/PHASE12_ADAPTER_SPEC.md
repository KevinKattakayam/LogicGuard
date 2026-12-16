# Phase 12 experimental local application adapter

## Existing seam and deliberate isolation

`backend.app.verification.engine.ExecutionAdapter` already expresses `reset` and `apply(TypedOperation) -> Observation`. Its V1 executor constructs `SQLiteAdapter` directly; replay, diagnosis, release gate and signing use that trusted local path. Phase 12 reuses the typed contract, original CTDWS plans, reference model and observation comparator in a **separate experimental runner**. No production route, V1 scope, approval, signing or release decision calls this adapter.

## Versioned boundary

`AdapterConfig` version 1 fixes `INDEPENDENT_REFUND_REST_V1`, the seven reviewed operation-to-path mappings, the approved contract hash, target version, declared target-source SHA-256, two-second request timeout and a transport mode. It rejects arbitrary paths and remote destinations. `LOOPBACK_HTTP` allows only an explicit unprivileged `127.0.0.1` port; it has not been exercised in the restricted environment. `IN_PROCESS` uses httpx ASGI transport and **does not open a network socket**. The target-source digest is measured by the trusted local benchmark harness; it is not remote runtime attestation.

Each operation is serialized from a validated `TypedOperation` to the target's separate `Command` schema. Requests use POST allowlisted paths; final state uses GET `/v1/state`. Redirects are refused. Requests over 16 KiB and responses over 64 KiB are rejected. The response schema requires operation identity, status, reason, active policy, complete refund records, settlement entries and applicable provenance. The adapter normalizes these into `Observation`. A separate quiescent final-state read is compared after the plan. No missing required business field is filled with an invented default.

`run_plan` resets the fixture, verifies the resulting empty old-policy state, evaluates the same operations through the independent reference, compares every normalized result, and checks final state. `replay` resets twice and requires the same operation index, affected fields, operation response and final business state. Retained records bind contract hash, adapter configuration hash, declared target build hash, trace ID, expected and actual observations, coverage status and replay status. These records are unsigned and inspection-only.

| Failure | Experimental classification |
| --- | --- |
| Completed matching responses and final state | `MATCH` for that trace only |
| Completed semantic response or final-state mismatch | `DISCREPANCY`; replay assessed separately |
| Transport exception, timeout or refused redirect | `UNRESOLVED_TRANSPORT_FAILURE` |
| Invalid or oversized target response | `UNRESOLVED_INVALID_TARGET_RESPONSE` |
| Missing final state or operation provenance | `UNRESOLVED_UNSUPPORTED_OBSERVATION` |
| Failed reset acknowledgement | `UNRESOLVED_RESET_FAILURE` |
| Cancelled request or unknown post-cancellation effects | `UNRESOLVED_INCOMPLETE_CANCELLED` |
| Missing operation mapping, contract identity mismatch or oversized request | unresolved adapter mapping failure |

The in-process timeout uses an async deadline. It cannot forcibly interrupt a synchronous target body that blocks its own event loop; the target here has bounded, local operations. Cancellation is best effort and never converts an uncertain operation into a business verdict. The harness is not a sandbox for arbitrary applications. A target or adapter that lies consistently about both operation responses and final state can conceal defects; independent observation access would be needed to reduce that trust. No unrestricted API discovery, OpenAPI-based semantics inference, remote credential handling or production endpoint access is supported.

## Independent target

`target.py` implements a separate FastAPI application and in-memory state machine with an `RLock`. It imports approved contract values and types, but does not import the V1 refund service or reference evaluator. State comprises refund records, a settlement list, active policy, operation identities and action count. Reset recreates the declared empty fixture. Supported semantics are creation, approval, rejection, payment, retry, policy activation and observation under the approved sample contract. Account ownership, payment-time rechecking, aggregate caps, idempotency, terminal states and policy provenance are implemented independently. This target is disposable and has no durable storage; its fault selector exists only at local app construction and has no REST route.

The four injected faults are: old-policy approval of a pending refund after activation; a second settlement on retry; active-cap bypass; and approval of a rejected refund after activation. Each can also occur in a sequential transition trace. They are authored faults, not discovered defects in an external production application.
