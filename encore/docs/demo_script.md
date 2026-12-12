# Demo video and deck: what to show and what to claim

The lead demo is the finance desk handover. Task 544 on the catalog mockup is the second task, shown briefly at the end.

## Clips

All clips are recorded by script, so they can be redone after any change.

```sh
uv run python scripts/record_desk.py --scene all --judge jev    # four desk scenes
uv run python scripts/record_demo.py --scene all --judge jev    # task 544 scenes
uv run python scripts/make_video.py                             # cuts out/demo/final.mp4
```

| Scene | Case | What it shows |
|---|---|---|
| `desk_handover` | `recon-vague-pdf` | Subject "October documents". Quiet until the attachment is open, then one plan, Tab, 51 clicks and fields, every step confirmed by the page |
| `desk_lookalike` | `invoice-lookalike` | The same subject from another carrier, an invoice attached: a different process and a different plan |
| `desk_stop` | `recon-northwind-oct` | Esc in the middle of the run; the panel says what is left |
| `desk_quiet` | `none-newsletter` | A newsletter is read and archived; nothing is shown at any point |
| `main` | `wb-544-selene-hoodie` | Task 544: a question on a close call, quotes typed into the description, saved after Enter |

To keep the video current without thinking about it, `bash scripts/watch_demo.sh` checks every three minutes whether anything that changes what the video shows was edited, and then runs `bash scripts/refresh_demo.sh`: it re-records the scenes (with Jev once a key is in `.env`, otherwise the keyword baseline, scripted answers only as a last resort), keeps a take only if its scene passed, and rebuilds `out/demo/final.mp4`. The result is noted in `out/demo/REFRESHED.txt`. The voice-over and live script are in [walkthrough.md](walkthrough.md).

Each desk take also writes `out/demo/desk_<scene>.json`, a timeline of what happened when, including every judged moment's probabilities, which the cut shows in the "What Encore believes" panel. The cut is made from that timeline and from `docs/video_shots.json`, which holds the shot order and the captions and is meant to be edited by hand.

The timeline names the judge of the take. `rehearsal-script` means scripted answers and `stub` means the keyword baseline; the cut labels such takes on screen ("Rehearsal take" or "Keyword baseline take: no model"). Only a take with `jev` or `openai` in its timeline may be presented as the model deciding. `openai` is the OpenAI model read through log-probabilities (`gpt-6-luna`) that stands in until there is a Jev key; call it that, not Jev.

## The story in five sentences

1. The process is documented and the tools can run it, yet nobody stops in the middle of a task to write a prompt. What is missing is the moment of handover.
2. Encore watches the last minute of work and keeps a probability for each documented process. A vague email could be three of them, so it stays quiet.
3. Opening the attachment settles it. Encore shows one plan: the steps left, what it read, a sum check, the reply it will send.
4. One approval hands over all of it. The agent works where the person can see it and counts a step only when the page confirms it. Esc stops it.
5. When there is too little left, or it cannot tell, it shows nothing.

## What to claim, and what not to

Safe to claim:

- Matching is a probability over six processes that look alike on purpose, plus a yes/no on whether a process is under way and clear. Run counts and the column headers past runs used are the priors. Weights and thresholds are fitted on the tune split only.
- The plan, the rows, the totals, the dates and the steps left are computed in code. The model only answers which process and which column.
- One approval covers the whole plan (51 actions in the lead case). A step is ticked only when the page shows the expected status.
- Esc stops the run where it is. Carrying on by hand withdraws the plan and it does not come back. At most two questions per work item. No offer when fewer than five actions are left.
- The evaluation replays recorded traces through the same code as the live loop, on three splits: tune (13 cases, thresholds fitted here), dev (8 cases, formerly held-out, read while gate wording v5 was written) and fresh (24 cases written afterwards, scored once with frozen settings).
- On fresh, the OpenAI judge named the right process on every judged moment and handed over 15 of 18, with one wrong offer and two misses. The keyword baseline fell from 0.96 to 0.69 on process and handed over 7 of 18.
- On 40 reworded scenario emails, the model chose the right process 34 times against 28 for the team's hand-written rules, and read all 4 refusals correctly against 0.
- Langfuse traces showed the gate answering "has the clerk started?". Gate wording v5, written from those traces, cut its calibration error on tune from 0.24 to 0.03, and it stayed at 0.03 on fresh.
- The column question can answer "none of these columns". On Elsa's scenarios that turned 3 wrong field fills into questions.

Do not claim:

- Any number that is not in [story.md](story.md), [experiments.md](experiments.md) or [robustness.md](robustness.md). The keyword baseline counts cue words; it is the floor, not a result.
- That Jev made any of these calls. The model numbers come from the OpenAI stand-in.
- That the timing is smart. The scripted clerk fixes when a plan can appear, and hiding the clerk's clicks from the model changed nothing.
- That the gate beats a rule that always says yes. At its threshold it is level with it (0.92 against 0.93 on fresh); its edge is saying no when nothing is clear yet.
- Dev numbers as a clean test. Lead with fresh.
- That a take shows the model deciding when its timeline says `rehearsal-script` or `stub`.
- A real mail, sheet or ERP integration. The desk is a generated mock, as Felix suggested.
- Recovery from mistakes of the agent beyond stopping and saying what is left.
- That processes are discovered. The corpus is given, as in the challenge.

## Numbers

All numbers on slides and in the README come from the stored evaluation files: `out/match_<judge>.json` for tune and dev, `out/match_*_fresh*.json` for fresh, `out/figures/summary.json` and `out/robustness/summary.json`:

```sh
uv run encore match --judge openai --build --fit        # tune and dev
uv run encore match --judge openai --split fresh        # fresh, frozen settings
python3 scripts/experiments.py                          # figures and out/figures/summary.json
uv run python scripts/readme_results.py                 # fills the results block of the README
uv run python docs/deck/build_deck.py --judge openai    # rebuilds the deck
```

The headline numbers, in this order, on the fresh split: process top-1 for the model and the baseline, right handovers out of those that should happen with the wrong ones and misses, share of the work handed over. Then calibration of the gate, the rewording test and the "none of these columns" trade. Give the interval with every count.

## Langfuse recording (bonus challenge, one minute)

With Langfuse keys in `.env`, run the evaluation and one live handover, then follow section 3 of [langfuse.md](langfuse.md): the session of one work item, one judged moment with its probabilities and cost, the handover trace with a span per step, and the evaluation moments filtered to the ones the judge got wrong.
