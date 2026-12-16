# Future GitHub publication procedure — not executed

Suggested repository name: `logicguard`. Suggested description: “Bounded verification of refund-policy transitions with reviewed contracts, replayable findings and signed local evidence.” The repository should initially contain only the reviewed [checkpoint manifest](checkpoint-paths.txt): source, tests, dependency manifests and lockfile, synthetic benchmark artifacts, sanitized application screenshots, and documentation. It must exclude private signing keys, bootstrap tokens, provider credentials, session data, runtime SQLite databases, virtual environments, `node_modules`, generated build output and caches.

**Owner decisions before public release:** choose and add a source-code license (none is declared now), approve the exact staged diff and synthetic screenshots, decide whether the public repository should include all historical experimental artifacts, and authorize publication. Dependency licenses are separately listed in [the disclosure](AI_AND_OPEN_SOURCE_DISCLOSURE.md). No license is assigned here.

## Local checkpoint, after owner review

Use the commands in [LOCAL_RELEASE_CHECKPOINT.md](LOCAL_RELEASE_CHECKPOINT.md). The package metadata is `0.1.0`, so the proposed local commit is `release: prepare LogicGuard 0.1.0 Round 2 candidate`. After that commit and only with owner approval, an optional matching local tag is:

```bash
git tag -a v0.1.0 -m "LogicGuard 0.1.0 Round 2 candidate"
git status --short
git log -1 --oneline
git tag --list v0.1.0
```

Do not use these commands to imply an official published release or competition submission.

## Remote publication, only after separate authorization

Create an empty public repository named `logicguard` under the chosen owner account, without automatically adding a README, license or `.gitignore`. Confirm the account and repository URL. From the reviewed local checkout:

```bash
git remote -v
git remote add origin git@github.com:OWNER/logicguard.git
git push -u origin main
# Only if the optional local tag was approved and created:
git push origin v0.1.0
```

Replace `OWNER` with the actual account. Review any existing `origin` before using `git remote add`; never overwrite a remote blindly. If HTTPS is preferred, use the corresponding GitHub URL through the owner's normal credential manager, not a token embedded in a URL or command.

After the push, inspect the GitHub repository visibility and file list. Run `gh repo view OWNER/logicguard --json name,visibility,url` and confirm `visibility` is `PUBLIC` only if public release was authorized. Inspect the Actions run triggered by that push and report its actual conclusion. The current workflow runs backend tests, frontend checks and a **base-scope** synthetic CI command; local enhanced-scope CI is documented in [JUDGE_GUIDE.md](../docs/JUDGE_GUIDE.md). Do not claim remote enhanced CI or workflow success until separately exercised.

Finally, clone the public repository into a new directory and follow the exact [judge guide](../docs/JUDGE_GUIDE.md): fresh Python environment, editable install, `npm ci`, build, local token and signing keys outside the checkout, offline PASS/BLOCK/HOLD examples and safe shutdown. Verify that no runtime secrets or private data appear in the public file list or release assets. Record the actual clone URL, commit, test results and Actions URL in the submission checklist. No remote repository, push, Actions run, release or clone verification occurred in Phase 8C.
