# V10.1 publication to the existing LogicGuard repository

The reviewed public remote is `https://github.com/KevinKattakayam/LogicGuard.git`. At inspection, its default and only branch was `main`, tip `f05e079c28bf509fe78fe478a0aad3fb289c3beb`, following `c46e8c5`. Its current tree contains a README and five Oscar pilot files. The proposed PR retires the pilot files from the new tip; the prior commits remain accessible in Git history. Existing historical public contents are outside the clean source manifest.

## After validation, licensing, attribution and inventory approval

Use a new checkout. The exact tip check intentionally stops if the reviewed branch has changed. Review the new tip and update the publication plan before continuing in that case. If approved license or notice files are added, refresh the reviewed inventory and checksums first.

```bash
set -euo pipefail
lg_workspace="${LG_WORKSPACE:?Set LG_WORKSPACE to the directory containing both candidate folders}"
lg_candidate="$lg_workspace/logicguard-v10.1"
lg_review="$lg_workspace/logicguard-v10.1-validation"
(cd "$lg_candidate" && sha256sum --strict -c "$lg_review/SHA256SUMS")
lg_publish=$(mktemp -d "$HOME/LogicGuard-publication.XXXXXX")
git clone --single-branch --branch main https://github.com/KevinKattakayam/LogicGuard.git "$lg_publish"
cd "$lg_publish"
test "$(git rev-parse HEAD)" = f05e079c28bf509fe78fe478a0aad3fb289c3beb
git switch -c release/v10.1
git rm -- .github/workflows/oscar-pilot.yml requirements.txt scripts/pilot_settings.py scripts/probe.py scripts/run_pilot.py
rsync -a --files-from="$lg_review/INCLUDED.txt" "$lg_candidate/" ./
sha256sum --strict -c "$lg_review/SHA256SUMS"
git --literal-pathspecs add --pathspec-from-file="$lg_review/INCLUDED.txt"
diff -u <(LC_ALL=C sort "$lg_review/INCLUDED.txt") <(git ls-files | LC_ALL=C sort)
git diff --cached --check -- . ':(exclude)benchmarks/raw/phase11b_compatibility_before.xml'
git diff --cached --stat
git diff --cached
```

The whitespace check excludes one byte-preserved historical XML fixture with known trailing spaces. The checksum and staged file list still cover it.

After reviewing the staged diff and approving the publication branch and PR:

```bash
git commit -m "release: publish LogicGuard V10.1 competition candidate"
git push -u origin release/v10.1
gh pr create --repo KevinKattakayam/LogicGuard --base main --head release/v10.1 \
  --title "Publish LogicGuard V10.1 competition candidate" \
  --body "Replace the pilot tree with the reviewed LogicGuard source and a manual static judge workflow. Preserve existing commit history."
```

Review and merge through the repository's normal pull request process. No history rewrite is involved.

## Deploy after separate approval

In Settings → Pages, select **GitHub Actions** as the source. Review the `github-pages` environment deployment rules and restrict deployment to the default branch. The workflow is manual and uploads only `frontend/judge-dist/`.

```bash
gh workflow run judge-pages.yml --repo KevinKattakayam/LogicGuard --ref main
gh run list --repo KevinKattakayam/LogicGuard --workflow judge-pages.yml --event workflow_dispatch --limit 3
# Substitute the run ID printed above.
gh run watch RUN_ID --repo KevinKattakayam/LogicGuard --exit-status
gh api repos/KevinKattakayam/LogicGuard/pages --jq .html_url
```

Use the actual reported URL to verify the public page, its two assets, and `health.txt`. Confirm that the threshold control works and the public API routes are unavailable. With the standard project URL, relative asset references resolve beneath `/LogicGuard/`. The validation script checks that property and restricts the uploaded artifact to the HTML, generated JS/CSS, and a health probe. The application server and its local credentials remain on the owner workstation.
