# Sources, scope and measurement

This investigation uses the event brief in [CHALLENGE_CONTEXT.md](../CHALLENGE_CONTEXT.md), the existing [primary-source register](../research/dataset_analysis/sources.md), and new analysis of the underlying releases. Data and product decisions remain separate. The studies provide workflow examples and, in some cases, target outcomes. The shortlist describes feasible experiments and estimated build scope.

| Source | What was directly inspected | Role in the decision |
|---|---|---|
| WONDERBREAD | All 2,928 converted captures and event arrays, the original release's media and file indexes, structured benchmark definitions, and selected raw clips. | Strongest evidence of repeated professional browser tasks with a known goal and independent field checks. |
| PSAI | All 3,267 projected rows across 16 shards, release media references and sizes, event metadata by projection, and selected recordings. | Broad source for workplace apps and transferable tasks. Outcome checks need local fixtures. |
| A11y-CUA Full and Reduced | Mirrored paths, full video index, structured per-session logs and metadata for 1,320 indexed sessions; representative paired footage. | Actual differences in interaction paths, including keyboard-first and mouse approaches. Human success remains self-reported. |
| GUIOpsBench | All public ZIP directories and all 942 completion JSON records, 941 packaged SOPs, and sampled QA/grounding labels. | Agent trace evaluation reference. The 17,245 QA or grounding member IDs appear at a separate grain in the sample index. |
| SOP-Bench | All 14 test configurations, matching schema/output fields, and the conflicted seller-email source tree. | Output and branch fixture ideas. The cases provide defined actions or labels rather than observed human GUI executions. |
| Marble examples | Two browser desks, two workflow graphs, six synthetic rollouts and the two small recorded invoice examples. | Fast focus or fallback with transparent synthetic provenance. |

[WONDERBREAD and Marble audit](wonderbread_marble_appendix.md) · [PSAI and A11y-CUA audit](psai_a11y_appendix.md) · [GUIOpsBench public archive](https://drive.google.com/drive/folders/158Mzb67Oxt52x2w2OVGVNCv7dRYuxXMu) · [SOP-Bench harness](https://github.com/amazon-science/SOP-Bench)

## Join, deduplication and scoring

- The task catalog carries source configuration and split, stable task identity, original text when individually published, and evidence derived from all matching recordings. The recording catalog keeps its own key and joins via `task_key`. For SOP-Bench, its test and alternate conflict-branch row IDs are local, stable source ordinals.
- WONDERBREAD uses the canonical 2,928 capture IDs, reconciling archive aliases against the release. The wider 606-ID task index includes eight archive-only WebArena cases for discovery. These do not inflate the canonical capture count. The separately mirrored Gold, Debug and HF representations do not create extra executions.
- PSAI uses `unique_data_id` for one capture and `taskId` for the template. The result is 3,167 captures over 2,700 template IDs after dropping 100 exact repeated capture IDs. A11y-CUA joins Full and Reduced using cohort, participant or agent condition, and task number.
- Marble cases use each rollout ID in the catalog and retain the upstream workflow ID. GUIOpsBench preserves the public completion run IDs and archive provenance. Published QA and grounding items are not complete workflows and have their own index.
- Explicit candidate membership groups task variants by goal. The remaining WebArena and SOP entries use author templates or configurations. Semantic intent rules group additional desktop, cloud and web tasks. Unassigned task buckets remain visible and are excluded from the count of classified families.
- An indexed asset is a verified named file, not a visual confirmation of end-to-end content. Paired means a video and event log for the same recording. Synchronized means identifiable UI transitions align with event times after checking the relevant offset. Sample findings are a minimum, with unmatched cases unknown.
- The recording verdict is a source label or a checked outcome when stated in `outcome_basis` or `quality_basis`. A success toast or participant self-report is distinct from an independent output assertion. Where a known trace has an apparent problem, retain the original result context and the separately documented visual finding.
- All scores are prioritization judgments. The first three 1–5 values derive from indexed human captures, confirmed videos and aligned examples. The remaining ten scores are 30-hour scope estimates. [Weights and controls](ranked_workflows.md#scoring-rubric) · [Membership](scripts/candidates.py)

## Quality scale for inspected human demonstrations

| Quality | Requirements |
|---|---|
| Excellent | Complete human run with a clear task, usable actions and an outcome independently checkable from supplied evidence. |
| Good | Complete, understandable human interaction with enough evidence to reconstruct it; independent oracle or alignment may be limited. |
| Partial | Some useful steps, with meaningful missing content or an incomplete or incorrect outcome for the assigned task. |
| Poor | Evidence is insufficient to learn a reliable workflow. |
| Unknown | Indexed asset without substantive inspection adequate for a quality grade. |

Some recordings and logs contain sensitive-looking account, system or study strings. The derived excerpts omit raw typed values, screenshots, trace DOM payloads and private system identifiers. Published credential strings in A11y task 5 are redacted; the task and associated source pointers remain traceable. Datasets' own authors or licenses govern further use of source media.

## Environment and feasibility

WebArena publishes a setup route for its seeded web applications. The original demonstration deployments were not recreated here. PSAI points to real applications or websites; pages, subscriptions and desktop installations may differ. The A11y-CUA study used controlled Windows applications and assistive settings. GUIOpsBench records cloud interfaces that need isolated environments for replay. SOP-Bench provides mock tools for procedural cases, and Marble supplies small offline browser fixtures. The shortlist sizes a local graphical prototype and avoids relying on real accounts, irreversible writes or a live original benchmark host. [WebArena setup](https://github.com/web-arena-x/webarena) · [Marble tools and sample desks](https://github.com/marble-company/make-it-hackathon)

See [reproduction commands](scripts/README.md) for metadata requests, joins and rebuild order.

## Computer-use options for a later spike

| Candidate surface | Testable option | Remaining dependency |
|---|---|---|
| WebArena-style stores and GitLab | Use Playwright to drive a browser opened on a scoped local fixture. Compare deterministic selectors with a tool loop that acts on screenshots and visible controls. | Seed stable order/project IDs, readback state and branch examples. Product permissions stay separate from the driver. |
| A11y-CUA or PSAI cross-app Office workflows | Try a local browser-based miniature of the two relevant surfaces first. A desktop route would need an available OS image or licensed compatible apps and observable accessibility state. | Clipboard behavior, keyboard focus and actual artifact persistence need verification on the chosen environment. |
| Marble practice desks | Use the organizer's local browser surface for a fast branch/receipt replay. The documented desktop example uses Cua and an OpenAI Agents SDK starter. | Before using it, confirm reusable code terms and the available runner or sandbox. |
| GUIOpsBench | Static screenshots and trajectory references support offline analysis. A live GUI replay needs authorized provider accounts or a recreated fixture. | Provisioning, UI availability and costs dominate the 30-hour feasibility estimate. |

[OpenAI computer-use guide](https://developers.openai.com/api/docs/guides/tools-computer-use) · [Marble browser and Cua examples](https://github.com/marble-company/make-it-hackathon)
