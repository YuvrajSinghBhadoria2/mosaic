# MOSAIC — Private Release Readiness (Phase 2)

## Current state (verified 2026-12-12)
- Local repo: initialized this session on `main`, baseline commit `144094b`
  ("mosaic-v1.0: frozen research baseline"), annotated tag `mosaic-v1.0`,
  development branch `research/v1.1-improvements` created from the tag.
- Remote: `origin` -> https://github.com/YuvrajSinghBhadoria2/mosaic.git,
  verified **PRIVATE** and **empty** (`git ls-remote origin` returns nothing;
  no push has occurred). Created outside this session's commands; confirmed
  by independent audit round 3.
- Authentication: `gh` is logged in (keyring) as YuvrajSinghBhadoria2, https.
- Secrets scan: clean (no keys/tokens/passwords in source/scripts/docs).
- `.gitignore`: build dirs, `*.dylib`, caches, `.opencode/`, downloaded dataset.
- Large files: none >5 MB outside ignored build dirs; total tracked ~383 files.
  Git LFS not needed (largest tracked artifacts are MB-scale CSVs/PDF).

## Push status: NOT PUSHED (awaiting your explicit authorization)
The private destination is confirmed (above). No push will occur until you
explicitly authorize it. No public repository will be created. When
authorized, step 1 below is already done — start at the push commands.

## Exact commands to create the private remote and push (run only on your go-ahead)
```bash
# 1. Create the PRIVATE repository (do not use --public):
gh repo create YuvrajSinghBhadoria2/mosaic --private --source=. --remote=origin --push=false
# 2. Verify privacy BEFORE pushing:
gh repo view YuvrajSinghBhadoria2/mosaic --json visibility,url --jq '.visibility + " " + .url'
#    ^ must print: private https://github.com/YuvrajSinghBhadoria2/mosaic
# 3. Push main + v1.1 branch + the frozen tag:
git push origin main
git push origin research/v1.1-improvements
git push origin mosaic-v1.0
# 4. Verify:
gh release create mosaic-v1.0 --repo YuvrajSinghBhadoria2/mosaic --verify-tag \
  --title "MOSAIC v1.0 (frozen research baseline)" --notes-file research/V1_RELEASE_MANIFEST.md
```
Notes: step 1 with `--push=false` only creates the empty private repo and adds
the remote; nothing is published until step 3, which requires your explicit
authorization. The model GGUFs are intentionally NOT in the repo (external
paths + sha256 documented in PAPER_DRAFT §16); the Gutenberg dataset is
re-fetched hash-verified by `benchmarks/exp_f_ppl.py`.
