# GITHUB_REVIEW2_UPLOAD_REPORT — morning review2 (2026-11-10) audit archive

Prepared 2026-11-09 (America/Los_Angeles, PST). Read-only archive task; no development performed.

## 1. Private repository URL
https://github.com/Zwuji5588-ctrl/quant-desk-morning-review2-20261110
(new, separate repository created with `gh repo create --private` under the user's own account Zwuji5588-ctrl; it did not exist before. The formal `quant-desk` repository was not used.)

## 2. Visibility
`gh api repos/Zwuji5588-ctrl/quant-desk-morning-review2-20261110` → `"private": true, "visibility": "private"`.

## 3. Branch
`archive/morning-review2-20261110` (the only branch; also the default branch of this new repo).
Commit 1: `90340c334c8d3ff609989fb3acb44d18783b7399` — "archive: preserve morning review2 audit evidence" (pack + UPLOAD_MANIFEST.md).
Commit 2: follow-up commit adding this report only (normal push, no force push).

## 4. Upload time
2026-11-09 18:54:04 PST (2026-11-10 02:54:04 UTC) — push of commit 1.

## 5. Uploaded file count
- Source pack: 51 files = 50 files listed in SHA256SUMS + SHA256SUMS itself (the "50 files" in the instruction = the SHA256SUMS-listed set).
- Uploaded from the pack: **50 of 51** (49 of the 50 SHA256SUMS-listed files + SHA256SUMS unchanged).
- Added at repo root (outside the pack dir): `UPLOAD_MANIFEST.md` (commit 1), `GITHUB_REVIEW2_UPLOAD_REPORT.md` (commit 2).
- Directory structure preserved under `morning_20261110_review2_full_pack/` (01_git … 09_test_sources, README.md, LOG_PROVENANCE.md, FILE_LIST.txt, SHA256SUMS). Raw logs uploaded byte-identical, including the RED/failure records.

## 6. Excluded files and reason
| Path | Type | Reason |
|---|---|---|
| `01_git/sprint_morning-20261110-data-gates_full.bundle` (49,279,760 B, sha256 04165c5b…2dbd) | Git bundle, full branch history (100 commits, 2,099 objects) | Its object history still contains `real_holdings/snapshot.json` (real-asset snapshot) and nested archives/bundles (`reports/phase3_handoff/bundles/*.tar.gz`, `*.git.bundle`, `reports/phase3_wpn/bundles/*.git.bundle`) — the paths removed from the GitHub copy by the 2026-11-06 filter-repo migration. Contents were not opened or copied. Excluded (not rewritten), per "sensitive/uncertain = exclude". |
Exclusion list and per-file status: `UPLOAD_MANIFEST.md` at repo root. SHA256SUMS was NOT edited.

## 7. Post-upload per-file SHA256 verification
Method: fresh `git clone` of the archive branch into a new temp dir (`/tmp/verify_clone.Fmgr`), then file-content SHA256 (not Git blob SHA-1):
- `sha256sum -c SHA256SUMS` inside the pack dir: **49 OK, 0 mismatch, 1 missing** (= the excluded full bundle, expected).
- Every uploaded pack file (50 incl. SHA256SUMS) compared against the locally extracted original: **50/50 identical, 0 mismatches**.
- Git blob SHA vs file SHA256 are different things: table of `sha256 | git blob sha1 | path` saved at `/workspace/morning_20261110_github_upload/verify_sha256_vs_gitblob.txt`; the SHA256 comparison above is what proves content identity.

## 8. Original ZIP SHA256
`/workspace/morning_20261110_review2_full_pack/morning_20261110_review2_full_pack.zip` → `6ca833189008c5262d6f24e7c8c2ddce96abc314f4669f8ec99b990dee34dc5c` — **MATCH** before extraction and again after push. The ZIP was not uploaded itself (the instruction asks for its contents); it was not modified. Its internal SHA256SUMS also verified OK (50/50) at extraction.

## 9. Git tip
- Local worktree `/workspace/quant-desk-morning1110` HEAD = `c194df06db9febd04367423198268ed0d2e8270a` (tree 5e3cc764…).
- Uploaded incremental bundle `git bundle list-heads` → `c194df06db9febd04367423198268ed0d2e8270a refs/heads/sprint/morning-20261110-data-gates` — **MATCH**.
- Fetching the uploaded bundle onto ba690a5 yields commit c194df0 with tree `5e3cc7640c2b42b1bd3934e5cc43d0c5653fe091` = local worktree tree — **MATCH**.

## 10. Git bundle verification
- Incremental bundle (uploaded copy, from the fresh clone): v2, sha1, 1 ref (c194df0), prerequisite `ba690a5abe7ffdfbe2c5bcef43d024a94a942e0e`, 56 objects (4 commits / 23 blobs / 29 trees).
- `git bundle verify` inside a repo containing ba690a5 (local scan repo built from the original, non-uploaded full bundle): **"is okay"**.
- `git bundle verify` in a repo without ba690a5: "Repository lacks these prerequisite commits" — expected for a thin incremental bundle; auditors need a repository containing ba690a5 (not included in this upload because the full bundle was excluded).
- Full bundle: verified locally before exclusion (fetch OK, 100 commits); not uploaded.

## 11. Sensitive-information scan
- Full-bundle history (all objects, `git rev-list --objects --all`, 1,447 unique paths): sensitive paths found → `real_holdings/snapshot.json`, nested `.tar.gz`/`.git.bundle` archives → bundle EXCLUDED. No `.env`, `.pem`, `.key`, `id_rsa`, `*.sqlite`/`*.db` paths found. gitleaks 8.30.1 over its 100 commits: 0 findings (gitleaks does not judge real-asset data, hence the path-based exclusion).
- Incremental bundle: all 56 packed objects = exactly `ba690a5..c194df0` objects; paths limited to `reports/morning_20261110/*`, `scripts/*`, `src/jobs/*`, `src/paper/*`, `tests/*`; gitleaks (4 commits): 0 findings; regex scan of all 23 blobs: 0 hits.
- All other pack files (patches, reports, original/rerun logs, red/green logs, formal recheck, instructions, test sources, JSON, README/LOG_PROVENANCE/FILE_LIST/SHA256SUMS): gitleaks `dir`: 0 findings; regex scan (private keys, AWS/GitHub/OpenAI/Slack/Google key formats, api key/secret, password, token, mnemonic/seed, bearer/authorization, real_holdings/snapshot.json/holdings, account numbers, 身份证/助记词/私钥/密码/验证码/手机号/银行卡, e-mail addresses): 1 hit, false positive (`@pytest.fixture` in patch 0001 matched the e-mail pattern).
- Account rows in `07_formal_recheck/FORMAL_READONLY_RECHECK.txt` are the simulated paper accounts (10000.0), not real accounts. No secret content is reproduced in this report.

## 12. Any file not uploaded?
Yes — exactly one: `01_git/sprint_morning-20261110-data-gates_full.bundle` (reason in §6). All other 50 pack files uploaded. The outer ZIP itself and its `.sha256` sidecar were not uploaded (contents uploaded instead).

## 13. Formal repo / database / ledger changes
None. Read-only checks after upload: `/workspace/quant-desk` HEAD `7c3e4b7f86b3a1ddeea3d8718d5bb06b7f5cd853` (branch master, last reflog entry 2026-11-05 17:52 PST, unchanged); HOLD registry sha256 `4a2a2ddb…7c19` = baseline; 32 formal ledgers vs `formal_ledgers_sha256.txt`: 32/32 OK; `db/desk.sqlite` sha256 `4349b2c7…b849` = value recorded in the review2 formal recheck (mtime 2026-11-09 16:06 PST, from the routine collectors run, before this task). No push to the quant-desk repo, no PR, no merge, no Builder run, no HOLD/ledger/8-pending/account change, $0 spent.
