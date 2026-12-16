# Run cancellation and interruption

States are QUEUED, RUNNING, CANCELLATION_REQUESTED, CANCELLED, COMPLETED and FAILED. Cancellation changes the database state transactionally, then terminates the tracked worker process. The manager commits a result only through `finish_if_active`; a cancellation request wins over an uncommitted completion. A run completed before the cancellation transaction is no longer cancellable. Cancelled/failed runs have no PASS, bundle or signed attestation. Temporary job files are removed by the manager. On restart, unfinished jobs are marked FAILED / INTERRUPTED rather than resumed or treated as complete.

Tests cover running cancellation, worker timeout and crash, concurrent admission, and restart marking. Cancellation is bounded local-process termination; it does not yet support a remote worker or container runtime. The UI reports actual states and provides a Cancel button only while QUEUED or RUNNING.
