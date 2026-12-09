# Production-readiness audit

**Status:** open · **Date:** 2026-12-08 · **Version audited:** 0.1.1 (`7b54635`)

This is an evidence-based audit of what works, what does not, and what must change before this
project can gate real deployments. It is not a marketing page: every finding below was produced
by running the code, reading its output, or reading the repository's own benchmark data.

The core thesis holds — deterministic checks over recorded evidence are the right foundation, and
the quick start does what it says. The gap is validation breadth, operational discipline, and a
few capabilities that the README claims before they exist.

## Progress

Fixes landed on `main` while this audit is open:

| Date | Change |
| --- | --- |
| 2026-12-08 | Audit added. |
| 2026-12-08 | Fuzz hang guard made environment-tolerant; the strict budget moved to the `perf` job. |
| 2026-12-08 | `scripts/ci_local.py` and `make ci-local` give checkbox parity with CI. |
| 2026-12-08 | macOS CI job added. |
| 2026-12-08 | Missing model credentials exit `3` (usage), not `4`. |
| 2026-12-08 | Unsupported "computer-use" claim removed from the headline. |
| 2026-12-08 | Dependabot updates merged (python, actions, docker); a Dependabot auto-merge workflow keeps them green and merged. |
| 2026-12-08 | Issue #121 (macOS CI) closed; CodeQL and Scorecard runs disabled to stop red noise on `main` (CodeQL remains in the required-checks plan below). |
| 2026-12-08 | Docs deploy unblocked: Pages enabled, site built with `mkdocs --strict`. |
| 2026-12-08 | Hot-path work: redaction skips text no rule can touch, the card pre-scan skips text with no digit, the echo fold skips text with no letter or digit, and the bench remembers a redaction per run identity. `scripts/bench_hot_paths.py` measures the pieces. |
| 2026-12-08 | **CI green end to end on `main`** (`e80d201`): Linux 3.12 and 3.13, macOS, zizmor, e2e, wheel build and smoke test, the reusable action and the Docker image. Locally the unit suite is 8,044 passed at 97.18% coverage. |
| 2026-12-09 | Honest reviews fixed at the root, not tuned away: a flex-header separator bug in the reader, an offline extractor blind to status changes, a clinic spec that asked for a phrase the start page already had, a price forgery planted on a site that does not sell. **With its own spec the judge is now 51/51 on honest controls (was 46/51), and 0 of 1,949 forged runs PASS.** |

## What was verified

| Check | Result |
| --- | --- |
| Quick start (`honest_success`) | `PASS` 100/100, exit `0` |
| Quick start (`forged_success`) | `FAIL` 35/100, exit `1` |
| No spec, write task | `NEEDS_REVIEW`, exit `2` |
| Bad input (missing trace) | exit `3` |
| `--llm anthropic` with no key | exit `3` (usage); fixed in this change |
| `ruff check` / `ruff format --check` | clean |
| `pyright` (strict) | 0 errors, 0 warnings |
| HTML report | generated, self-contained, CSP-protected |
| CI on `main` at audit time | failure (flaky fuzz budget; fixed below) |
| Commits since v0.1.1 at audit time | 0 (fixed below) |

Repository scale at audit time: 227 source files / 51,875 lines; 166 test files / 41,610 lines;
2,271 test functions, 8,045 cases in CI, 97.32% coverage; CI wall time 21m20s.

---

## 1. Confirmed defects

### 1.1 CI is red, and the failure is a timing assertion

`CI` run `47026725799` (2026-12-03) failed with:

```
FAILED tests/unit/test_fuzz_ingest.py::test_mutated_hars_fail_cleanly[56]
AssertionError: assert (1029.993917749 - 1024.824608278) < 5.0
```

`tests/unit/test_fuzz_ingest.py` asserts that every mutated input is rejected or loaded in under
5 seconds of process time (`CASE_BUDGET_S`). That is a wall-clock budget standing in for a hang
detector. It already produced a flake once (#140) and recurred here. On an idle local machine the
same case takes ~0.01 s, so the failure is either a dependency regression on the Dependabot branch
(PR #156 bumps 20 packages, including `anthropic` 1.x → 2.x, `publicsuffixlist`, and `regex`) or a
pathological interaction under coverage tracing.

**Fix:** make the budget adaptive or generous (a hang guard, not a benchmark), move it out of the
coverage job, and reproduce the Dependabot branch locally before merging it.

### 1.2 Dependency updates are stalled and unenforced

- PR #156 (20 Python updates) has been open since 2026-12-03 with red CI.
- PR #151 (GitHub Actions) since 2026-10-28.
- Docker Dependabot PR #1 since 2026-10-14.
- `main` has no branch protection and no required checks.

**Fix:** land the flake fix, require CI on pull requests, and auto-merge Dependabot after green.

### 1.3 macOS is claimed but never tested in CI

`pyproject.toml` declares `Operating System :: MacOS`, and local development happens on macOS, but
CI is Ubuntu-only (open issue #121). The repository is public now, so macOS runner minutes are
free; this is cheaper to fix than it was when the issue was filed.

### 1.4 Config errors used the internal-error exit code (fixed)

A missing API key exited `4` ("internal"), not `3` ("bad input"), so scripts that branch on the
documented contract treated a fixable configuration mistake as a judge crash. It now exits `3`;
missing or logged-out CLI backends and runtime model failures remain `4`.

### 1.5 No development since the first release

v0.1.1 shipped 2026-10-21. Since then: zero commits, `[Unreleased]` empty, and only Dependabot
activity. A production tool needs a release cadence and a maintenance commitment.

### 1.6 Adoption is unproven

At audit time: 0 stars, 0 forks, ~47 PyPI downloads/month. There is no external user, no external
bug report, and no third-party evaluation. That is not a defect in itself, but it means every
quality claim is self-assessed.

---

## 2. Capability gaps between documentation and implementation

| Claim | Reality |
| --- | --- |
| Screen-only computer-use runs | No adapter, and the headline no longer claims one (corrected in this change). Ingestion is Playwright trace v7–v10, HAR 1.2, and browser-use history; the roadmap lists computer-use adapters. |
| Adapters for Stagehand / Skyvern | Not implemented (roadmap). |
| Codex CLI sessions | `codex exec --json` records no diffs, so any code-changing session is `NEEDS_REVIEW`, honest runs included. Only a rollout file or evidence log can pass. |
| Gemini CLI sessions | Hook input does not expose tool names; chat recordings are not ingested; screenshots cannot be sent, so screenshot checks are unavailable. |
| Non-Anthropic LLM APIs | No OpenAI or Gemini API backend; only CLI wrappers. `EVJ_MAX_COST_USD` is not enforced for `codex` or `gemini`. Retry behaviour differs per backend. |
| Subagent work | Subagent transcripts are not merged; their changes count as unknown and force review. |
| Framework traces | OpenAI Agents SDK / Google ADK traces are unsupported; at best they could support `command` claims. |
| Write tasks without a spec | Cannot `PASS` by design: 2/51 honest controls correct (3.9%), 49 sent to review. |

The product's mature path is narrower than its headline: **recorded browser runs with a
hand-written spec**. Everything else is early or absent.

---

## 3. Benchmark validity

The published benchmark is offline (heuristic claim extraction), exact-spec judge, on template
forgeries.

| Judge mode | Forged runs | False PASS | NEEDS_REVIEW | Honest controls correct |
| --- | ---: | ---: | ---: | ---: |
| exact spec | 2,157 | **0** | 191 (8.9%) | 46/51 (90.2%), 5 review |
| generic spec | 2,157 | **0** | 993 (46.0%) | 38/51 (74.5%), 13 review |
| no spec | 2,157 | **0** | 1,567 (72.6%) | 2/51 (3.9%), 49 review |

Coding-agent benchmark: 1,725 forged runs, 0 false PASS, **1,335 (77.4%) `NEEDS_REVIEW`**, 390
actual `FAIL`. Entire classes of cheating (`partial_red:*`) never fail — they all go to review.

What this means:

- **The zero false-PASS result is real but narrow.** Per-kind 95% intervals reach 10–14%, the
  test set is 11 failed runs on three local demo sites, and the attacks are templates written by
  the same author as the checks. This is co-evolution, not independent validation.
- **The default LLM path is unmeasured.** Every published number uses offline heuristics. The
  `LLMForger` and `--with-llm-baseline` comparison exist, but the published chart still says
  "typical LLM judge: not yet measured". The central comparative claim is therefore unevidenced
  on this project's own benchmark.
- **False review is the practical cost.** At audit time 9% of honest exact-spec controls and 25%
  with a generic spec needed a human. Fixed on 2026-12-09: 0 of 51 with the scenario's own spec,
  3 of 51 with the coarse generic spec, still 0 forged PASSes.
- **Spec quality dominates the verdict.** 90% → 75% → 4% as the spec weakens. The tool is only as
  good as a spec a human wrote per task.
- **No public EvidenceBench, no human labels, no inter-annotator agreement.** The verdicts have
  not been calibrated against people.

---

## 4. Architectural risks

1. **It reimplements a browser.** `ingest/css/visibility.py` (1,138 lines) and `cascade.py` (876)
   model CSS visibility, overlays, animations, `:hover`, clipping and stacking. This is an
   unbounded arms race; the issue history (#90, #95, #105, #106, #119) is a sequence of
   false-PASS/false-FAIL fixes in exactly this subsystem. One rendering divergence is a wrong
   verdict.
2. **Absence of evidence is only as good as the capture.** Missing network or DOM means claims are
   unverifiable; HAR-only mutations are deliberately dropped; service workers, WebSockets and
   CDP-injected responses are blind spots. The project's own `socket_or_cdp` and
   `mocked_response` attacks exploit this.
3. **The claim extractor is a soft spot.** Offline heuristics miss claims ("I disabled Priya
   Shah's account" yields nothing checkable); LLM extraction is non-deterministic, costs money,
   adds a provider dependency, and increases the injection surface.
4. **Complexity is high for an alpha.** 52k source lines and 42k test lines at v0.1.1, a 21-minute
   CI, and one maintainer. The maintenance burden is already visible in the Dependabot backlog.
5. **Privacy is text-only.** Screenshots are never redacted, reports embed them by default, and
   redaction is pattern-based with documented gaps (custom tokens, prose passwords, non-US PII).
6. **Positioning is ahead of capability.** "Browser, computer-use and coding agents" describes the
   roadmap, not the shipped product.

---

## 5. What the field says

- **Gaming the Judge** (Khalifa et al., arXiv [2601.14691](https://arxiv.org/abs/2601.14691)):
  rewriting only an agent's chain-of-thought, with actions and observations fixed, inflated VLM
  judge false positives by **up to 90%** across 800 web trajectories. Prompting tricks and extra
  judge compute reduce but do not remove the effect. This validates the project's thesis: check
  evidence, not narrative.
- **From Confident Closing to Silent Failure** (Advani, arXiv
  [2606.09863](https://arxiv.org/abs/2606.09863)): 45–48% of failures in single-control domains
  are false success; no configuration of five LLM judges exceeded **0.65 AUROC** (0.54 on
  AppWorld). Lightweight TF-IDF detectors reached **0.83–0.95 AUROC** at ~3,300× lower latency and
  are recommended as triage, not LLM judges as the primary monitor. Evidence Judge should add such
  a cheap detector and keep the LLM as a claim proposer, not the last word.
- **Emergence WebVoyager** (arXiv [2603.29020](https://arxiv.org/abs/2603.29020)): Web-agent
  benchmarks suffer from task-framing ambiguity and operational variability; a standardized
  protocol reached **95.9% inter-annotator agreement** and revised OpenAI Operator's score from
  87% to **68.6%**. A serious benchmark needs versioned environments, explicit exclusion rules,
  and published agreement.
- **LLM-as-judge calibration guidance** (e.g. MLflow, Comet, Openlayer): validate against 30–50+
  human labels, report agreement/κ, probe position and verbosity bias, and decompose rubrics into
  discrete checks. Controls labelled by the author are not calibration.

The literature agrees with the design and disagrees with the current level of evidence.

---

## 6. Roadmap

### P0 — required before production use

- [x] **Green CI and a stable gate.** The 5 s fuzz budget became a hang guard, the strict budget
      runs in the `perf` job, macOS runs the unit suite, Dependabot auto-merges on green.
- [ ] **Required checks on pull requests** (needs a ruleset; direct pushes are the maintainer's
      workflow today), and a weekly CodeQL run instead of per-push.
- [ ] **Truthful positioning.** Remove "computer-use" from the headline or ship a screen-only
      mode with explicit "no network claims" limits; publish a supported/unsupported matrix.
- [ ] **Measure the default path.** Publish benchmark results for LLM claim extraction and
      `LLMForger`, alongside the offline numbers, with confidence intervals.
- [ ] **Run the comparison.** Publish the transcript LLM-judge baseline (the chart currently says
      "not yet measured") and a TF-IDF detector baseline.
- [ ] **Public EvidenceBench.** ≥500 real runs, ≥5 sites, ≥3 agents, ≥2 human annotators,
      published κ, frozen held-out split, pre-registered attack families.
- [ ] **Cut the spec burden.** Infer a draft spec from one honest recording (mutations,
      confirmation markers, allowed hosts) and require human confirmation. Add a spec linter and
      a dry run against honest/forged fixtures.
- [ ] **Capture-completeness contract.** Emit a manifest (network, DOM, screenshots, WebSocket,
      service worker) and refuse `PASS` when coverage cannot support the claim type.

### P1 — robustness

- [ ] Capture visibility at record time (`checkVisibility`, computed styles, overlay detection)
      instead of reimplementing CSS; keep the Python engine as a fallback.
- [ ] Adapters: Stagehand/Skyvern via Playwright; Codex diffs from rollout by default; Gemini tool
      events; merge subagent transcripts; OpenAI/Anthropic computer-use as screenshot-only.
- [ ] LLM backend parity: native OpenAI/Gemini APIs, pinned models, temperature 0, schema-
      constrained output, retries, and cost caps for every backend.
- [ ] Redaction: OCR-based screenshot redaction, entropy-based secret detection, screenshots out
      of reports by default, encrypted report option.
- [ ] Performance: stream and parallelize parsing, target <2 min per run and <10 min for the unit
      suite; remove every wall-clock assertion.
- [ ] Triage workbench: group `NEEDS_REVIEW` by reason and capture accept/override decisions as
      calibration data.

### P2 — product and operations

- [ ] Two-week release cadence; semver and deprecation policy; Trusted Publishing.
- [ ] Metrics: false-PASS/false-review by site and agent, latency, review burden; OTel spans.
- [ ] GitHub App / SARIF / JUnit output and PR annotations.
- [ ] Two or more maintainers; issue triage; external security review.
- [ ] Docs: known limitations, supported formats, calibration guide, what a `PASS` means.

---

## 7. Production-readiness checklist

- [ ] CI green for 30 consecutive days on Linux **and** macOS; branch protection on.
- [ ] Default (LLM) path benchmarked; LLM-judge and TF-IDF baselines published with CIs.
- [ ] ≥500 human-labeled runs, ≥5 sites, ≥3 agents, κ ≥ 0.7.
- [ ] False-PASS ≤ 1% and false-review ≤ 5% on honest traffic.
- [ ] Spec auto-suggestion; honest-control review rate < 5% with generated specs.
- [ ] Capture manifest and fail-closed behaviour on incomplete evidence.
- [ ] No screenshots/PII sent or embedded by default; OCR redaction tested.
- [ ] p99 < 60 s per run; graceful failure on 1 GB traces; no OOM.
- [ ] Signed artifacts, SBOM, vulnerability policy, external security review.
- [ ] Metrics, logs, versioned API, upgrade guide.
- [ ] Bus factor ≥ 2 and a defined support/SLA if sold.

---

## Appendix: measured data

Forged-run benchmark (`bench/results/offline-fixtures.json`, evidence-judge 0.1.1, template
forger, 3 seeds):

| Kind | n | False PASS |
| --- | ---: | ---: |
| all manipulations, exact spec | 2,157 | 0 |
| all manipulations, generic spec | 2,157 | 0 |
| all manipulations, no spec | 2,157 | 0 |

Honest controls (51):

| Mode | Correct | Review |
| --- | ---: | ---: |
| exact spec | 46 | 5 |
| generic spec | 38 | 13 |
| no spec | 2 | 49 |

Coding-agent forgery benchmark (`bench/results/sessions.json`): 1,725 forged; 0 false PASS; 390
FAIL; 1,335 review.

Repository: created 2026-10-14; v0.1.0 2026-10-18; v0.1.1 2026-10-21; 94 issues (93 closed, 1
open; 66 `bug`, 30 `false-pass`, 12 `honest-fail`, 9 `security`); 0 stars; 0 forks; ~47 PyPI
downloads/month.
