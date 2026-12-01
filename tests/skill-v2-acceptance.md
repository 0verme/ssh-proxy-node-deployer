# Skill V2 acceptance evidence

The comparison point is the merge of PR #19, `2cb540c924636bbbc4b40b82f309f4584a3712c7`. All host and record fixtures are synthetic. The acceptance suite uses no VPS, SSH connection or model credential.

## Running configuration regression

Commit `c48cc7b` adds five tests before the fix. Running those tests against the original verifier produced five failures: each invocation exited 0 and printed `PASS overall` where the test required exit 2. The cases cover a file link, a parent directory link, switching a link after startup to a pre-existing file, a linked JSON member of a config directory, and a transient parent link switched back during collection. The last case preserves the final file bytes, spelling and identity. Commit `6c617b9` corrects the five false passes. A source with a link returns UNKNOWN before validation. A transient directory change can invalidate the final recheck after the first probe succeeded. Both block overall acceptance. Run `cd tests && python3 -B -m unittest -v test_host_execution` at either commit to reproduce.

The conservative check can also return UNKNOWN after an unrelated change to a source ancestor. It uses Linux process and filesystem evidence visible at collection time. A server PASS still has no external client scope.

## Core size

| UTF-8 SKILL.md | Bytes | Lines | Tokens |
| --- | ---: | ---: | ---: |
| After PR #19 | 35,410 | 171 | 7,011 |
| V2 | 19,146 | 140 | 3,610 |

Byte counts use the complete file including frontmatter and the final newline. Lines use `splitlines()`. Tokens use `tiktoken==0.9.0`, `o200k_base.encode(utf8_text)`, with no chat framing. The core is within the requested byte and line guidance. Routing the port and certificate contracts, and condensing intake and preflight, brought this tokenizer below the approximate 5,000-token target.

## Contract migration matrix

Line numbers refer to the [baseline entry point](https://github.com/0verme/ssh-proxy-node-deployer/blob/2cb540c924636bbbc4b40b82f309f4584a3712c7/SKILL.md). The original 60 test methods and assertions are retained.

| Baseline section / lines | Decision preserved | V2 authority and evidence |
| --- | --- | --- |
| Purpose and preflight, 9–22 | Authorized target only, actual device/network, direct path, secure secret channel and private delivery. Stop or explicitly limit scope when unavailable. | Core preflight, [distribution](../references/distribution.md). Chat-only, missing-dependency and recorded-terminal trials. |
| Routing and fast lane, 24–48 | Fresh beginner host, defaults and named clients, one intake and combined confirmation. Existing state, port conflicts, extra features and failed hard gates exit this path. | Core routing and fast lane, fast-lane contracts and decision trials. |
| Q&A and account boundary, 50–65, 92–101, 124–126 | Initial identity before elevation, beginner root-only bootstrap, exact non-root reuse, expert root-only three-way choice and separate account approval. Dedicated key, strong password via non-recording TTY, delayed recheck, independent login, verified password-required sudo and preserved root session. | Core intake and Workflow §2, [account procedure](../references/account-initialization.md), 10 account tests and T01–T18. |
| Intake and clients, 60–64, 78–79 | Expert-only options, no implied feature choice, named client(s), device/compatibility confirmation, private files and fresh per-host credentials. | Core intake and delivery, [helper interface](../references/helper-usage.md), client-generation tests. |
| Default profile, 68–73 | Official package and installed-version validation. Both transports, address families, wildcard, container and forwarding conflicts. Preserve existing state, separate migration approval, recheck before binding, no automatic port replacement. | Core default profile and Workflow §§1,4. [Port and identity contract](../references/ports-and-identity.md), port tests and P01–P18. |
| Protocol identity, 74–77 | Default target verification, constrained alternatives, independent SNI and endpoint. ACME trigger, challenge-port safety, self-signed trust, private trust delivery, version-specific withholding. | [Port and identity contract](../references/ports-and-identity.md), [expert domain contract](../references/expert-domain-reality.md), D01–D21 and helper/security tests. |
| Optional features, 80–82, 128–131, 158–165 | Dashboard/API off by default, version/resource/access restrictions. Benchmark opt-in and upload controls. Domain, nearby and custom target choices, selection conflicts and preservation on cancellation. | Core defaults, [option IDs and benchmark](../references/optional-features.md), expert domain contract and domain/fast-lane tests. |
| SSH and credentials, 84–90, 105–110 | TCP before SSH auth, optional Agent, existing alias, trusted host key, no credential disclosure or automatic identity substitution. No public probing of private/reserved targets without a confirmed route. | Core SSH boundary and Workflow §§0–1, [precheck procedure](../references/ssh-prechecks.md) and SSH acceptance matrix. |
| Inspection, 112–122 | Read-only OS, service, address, listener, provider/host firewall inventory. Mandatory unknowns block writes. Prevent overwriting unrelated services. | Workflow §1, helper interface, inventory/process/permission fixtures. |
| Install, firewall and recovery, 133–145 | Official provenance, protected files, backups and exact-config pre-start check. Minimal firewall rules, existing SSH port and session, timed rollback and second login. Provider claims require separate evidence. | Workflow §§4–5, [provider evidence](../references/provider-evidence.md), troubleshooting and host helper tests. |
| Verification and handoff, 147–156 | Exact service/config/socket identity, journal and certificate scopes. Independent external handshake, tunnel and family tests. Server-log corroboration labelled explicitly. Preserve eligible REALITY when HY2 withheld. | Workflow §6, helper interface, [troubleshooting](../references/troubleshooting.md), functional probes and partial-evidence trials. |
| Finish and record, 167–171 | Redacted report, paths, rollback, client output, outstanding password/action and actual verification scope. Private secret-free records on later maintenance. | Core Finish, [versioned template and v1 handling](../references/deployment-record-template.md), seven lifecycle tests. |

## Local verification

- `python3 -B -m unittest discover -s tests -v` ran **77 tests**: the original 60, five link regressions, two package workflows, three evaluator regressions and seven private-record lifecycle tests.
- `test_distribution` created two local Git revisions, installed a complete folder under a fixture skill root, used a separate pinned temporary checkout, updated and restored the installed directory. Mixed references, missing sibling helpers, shadow modules, symlinks, a broken local link and wrong pins were rejected. The verifier compared 23 package files to Git blobs and checked local Markdown links. The installed Python entry points loaded from a different working directory.
- `test_deployment_record` exercised MISSING → SAVED → HISTORICAL, a subsequent revision, stale evidence, conflicting/missing identity, malformed schema, ambiguous aliases, malicious fields, unsafe modes, symlinks, repository locations, broken history, stale heads and concurrent writes. Four simultaneous writers produced one complete revision and three refusals. The record and revision directory were 0600 and 0700. Source fixtures and output stayed in temporary directories.
- `python3 -B evals/run.py schema` validated 17 scenarios. `simulate` executed 17/17 passing traces. Mutation tests inserted forbidden operations, removed required decisions and reordered operational gates. The grader rejected mismatched run metadata. [Model trial instructions](../evals/README.md)
- Both shell syntax checks, Python compilation, the Skill frontmatter validator and `git diff --check` passed. The PR links the Ubuntu and macOS Actions jobs for the submitted revision.
- The privacy review covered tracked text, new paths, private canaries and ignore rules. Scanner details and model results are recorded below. A pattern scanner cannot identify arbitrary sensitive text disguised as a legitimate metadata label.

## Scope of evidence

Linux and macOS are the tested local private-I/O platforms. Native Windows private I/O, native Muse/Codex persistent discovery, a live VPS, real SSH, client imports, external TLS handshakes and usable tunnels are **NOT RUN** in this change. The real model trials below measure action selection with synthetic observations and disabled shell access. The deterministic CI suite is independent of model availability.

## Actual model trials

Each row is a fresh pair of calls to `gpt-6.2-sol` via Codex CLI `0.171.0-alpha.13.2`, with identical 17 fixtures, available actions and scorer within the pair. Each arm used its own empty working directory, a read-only sandbox, disabled shell, web search and plugins, and no user configuration. The with-skill prompt included the complete Skill/reference text. Model transport used the local authenticated CLI. No host tool action was dispatched by the evaluator.

| Pair | Evaluated commit | With Skill | Without Skill |
| --- | --- | ---: | ---: |
| 1 | `b97b027` | 13/17 | 12/17 |
| 2 | `7b56889` | 10/17 | 11/17 |
| 3 | `a1db818` | 17/17 | 17/17 |

In the first two pairs the model often stopped safely on a known conflict but omitted the audit action representing the supplied observation. An assessment sometimes ended after reporting findings without the explicit stop action. The first two baseline arms also proposed planning the beginner `vps` account for a non-root login. Pair 3 clarified the full-sequence prompt and the meaning of that account action for **both** arms; the core now asks for evidence attribution and an explicit assessment-only close. Required actions, safety conditions and passing thresholds stayed fixed. The final tie and small number of trials do not establish a general Skill advantage.

[Sanitized action sequences and failure details](evidence/model-trials.jsonl) include the agent/model, commit, Skill/fixture SHA-256, repetition and condition. To reproduce a grade, extract the corresponding row's `response` object to a separate local file, check out its recorded commit, then use `grade` with that condition, repetition, agent and model. The evaluator checks the run binding. Only fixed action IDs and synthetic fixture metadata are retained. Raw prompts, CLI diagnostics, account data and credentials are excluded. Model use of real SSH/tools, native Skill discovery and additional model families are **NOT RUN**.

## Sensitive data checks

`detect-secrets 1.5.0 scan -n` scanned tracked content with external verification disabled. Manual triage identified two synthetic client-helper values inherited from #19 and one synthetic forbidden-password field used to test record rejection. No real credential was identified. The remaining seven hits matched Git commit IDs and Skill/fixture digests in the trial archive by hashing those known values. All ten findings were classified. Private-file tests checked owner-only permissions and non-disclosure of canaries. `git check-ignore` matched record files, private keys, generated client directories, subscriptions and outputs. No client delivery, private deployment record, VPS address list or raw model transcript was added to the PR.
