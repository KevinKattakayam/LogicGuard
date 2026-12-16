# Proposed local release checkpoint — not created

Project metadata declares `0.1.0`; the proposed commit message is `release: prepare LogicGuard 0.1.0 Round 2 candidate`. The exact reviewed path list is [checkpoint-paths.txt](checkpoint-paths.txt). It contains the current modified and new source, tests, documentation, synthetic raw artifacts and sanitized screenshots. No files were staged, committed or tagged in Phase 8C. If a source license or any other file is added later, update and review the manifest before staging.

From the repository root, after the owner inspects the manifest and authorizes a local commit:

```bash
git status --short
cat submission/checkpoint-paths.txt
git add --pathspec-from-file=submission/checkpoint-paths.txt
git diff --cached --name-only
diff -u submission/checkpoint-paths.txt <(git diff --cached --name-only)
git diff --cached --stat
git diff --cached --check
if git diff --cached --name-only | rg '(^|/)(\.env[^/]*|[^/]+\.(db|pem|key)|node_modules|\.venv|__pycache__|\.pytest_cache|dist)(/|$)'; then
  printf 'Private or generated path is staged; unstage and inspect it.\n' >&2
  exit 1
fi
gitleaks protect --staged --redact --no-banner
# Review any alert, including the known synthetic public key_id digest.
git diff --cached
git commit -m "release: prepare LogicGuard 0.1.0 Round 2 candidate"
git status --short
git log -1 --oneline
```

A Gitleaks alert must be investigated; the preserved Phase 7 `key_id` value is a public signing-key identifier digest, not private key material. Do not automatically suppress unrelated alerts. Review screenshots for the synthetic-only contents described in [publication instructions](PUBLICATION_INSTRUCTIONS.md).

An optional local tag requires a separate owner decision after the commit:

```bash
git tag -a v0.1.0 -m "LogicGuard 0.1.0 Round 2 candidate"
git tag --list v0.1.0
git status --short
```

Neither commit nor tag publishes anything. Do not push, create a remote, deploy or submit as part of the local checkpoint. LogicGuard's own source currently has no declared license; choosing one belongs to the owner.
