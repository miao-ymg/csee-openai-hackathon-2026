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

The timeline names the judge of the take. `rehearsal-script` means scripted answers and `stub` means the keyword baseline; the cut labels such takes on screen ("Rehearsal take" or "Keyword baseline take: no model"). Only a take with `jev` in its timeline may be presented as the model deciding.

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
- The evaluation replays recorded traces of 21 cases, 192 judged moments, through the same code as the live loop.

Do not claim:

- Any accuracy of a model before the Jev run exists. The keyword baseline counts cue words; it is the floor, not a result.
- That a take shows the model deciding when its timeline says `rehearsal-script` or `stub`.
- A real mail, sheet or ERP integration. The desk is a generated mock, as Felix suggested.
- Recovery from mistakes of the agent beyond stopping and saying what is left.
- That processes are discovered. The corpus is given, as in the challenge.

## Numbers

All numbers on slides and in the README come from `out/match_<judge>.json`:

```sh
uv run encore match --judge jev --fit       # writes out/match_jev.json and eval/fitted_desk_jev.json
uv run python scripts/readme_results.py     # fills the results block of the README
uv run python docs/deck/build_deck.py       # rebuilds the deck from the same file
```

The headline numbers, in this order: wrong handovers (must be zero), right handovers out of those that should happen, share of the work handed over, after which action the plan is offered, and process top-1 with Brier score on the held-out split. Next to them, the ablation: past runs alone, the judge alone, both.

## Langfuse recording (bonus challenge, one minute)

With Langfuse keys in `.env`, run the evaluation and one live handover, then follow section 3 of [langfuse.md](langfuse.md): the session of one work item, one judged moment with its probabilities and cost, the handover trace with a span per step, and the evaluation moments filtered to the ones the judge got wrong.
