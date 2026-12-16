# Bounded local worker execution

Each verification run launches a separate allowlisted Python subprocess through `backend.app.orchestration.worker`. The API sends a fixed JSON job file in a temporary directory and reads only an atomically renamed bounded result file. It never accepts arbitrary executable paths, URLs or image names. The worker receives a minimal environment without the server's optional LLM credential or signing key. Candidate fixtures are independent in-memory SQLite instances. The worker rechecks source manifest identity before and after execution. Two concurrent runs are allowed by default; trace and operation limits remain enforced by the assurance engine. Worker wall timeout is 60 seconds, then termination and bounded kill escalation.

The subprocess is a lifecycle and fault-containment boundary, **not** a security sandbox. It has the same OS user and may read accessible host files. Docker 29.10.0 was reachable during Phase 6 inspection, but no pinned LogicGuard base image was present; a restricted container worker was not built or validated. The API does not silently claim container mode. Container isolation, non-root/read-only runtime, network denial and resource-limit tests remain a separate Phase 7 prerequisite.

Phase 8B rechecked `docker info` as the normal user; it exited 1 with permission denied at `/var/run/docker.sock`. No privilege change, image pull or container run was attempted. Restricted execution remains optional and unimplemented for this release candidate.
# Phase 7 status

Docker daemon access was confirmed with development-environment escalation,
but no controlled Python base image was installed (`docker image ls python`
returned no rows). No image was pulled or substituted from unrelated local
images. Container execution remains unimplemented. The actual worker is a
bounded subprocess under the same host user, with synthetic per-run SQLite
state; the browser test exercised cancellation using a test-only 1.5-second
worker delay. This is not container or process-credential isolation.
