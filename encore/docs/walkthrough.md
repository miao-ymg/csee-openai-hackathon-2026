# Walkthrough scripts

What to say over the demo video, on stage with the desk open, and when judges ask questions. Spoken lines are in quote blocks. Everything in square brackets is a stage direction and is not read out.

Two rules hold for every section, from [demo_script.md](demo_script.md):

1. Every take in the video carries a label at the top of the frame: "Keyword baseline take: no model" or, for scripted answers, "Rehearsal take". Most desk takes are still keyword baseline takes, so never say the model picked anything in a take with that label, and never read a number off the belief bars aloud.
2. Live, the desk runs on the OpenAI judge (`--judge openai`): an OpenAI model whose answers are read from log-probabilities, standing in until we have a Jev key. Call it that, not Jev. Quote only numbers from [story.md](story.md) or [experiments.md](experiments.md), and say which split they come from. The fresh split is the one to lead with.

## 1. Voice-over for the video

Word budgets are 2.3 spoken words per second of each shot in the cut as printed by `uv run python scripts/make_video.py --plan` on 12 Dec (1:21.9 in total). The cut is being reworked, so start each line on the event named under "Cue". If a shot changes length, rerun `--plan` and recount: seconds × 2.3. The criterion next to each shot is the one it most likely gets a label for; it is not read out.

### `title` · card · 3.0 s · 7 words

On screen: the title card, "Encore".
Cue: as the card fades in.

> This is Encore, from team Con-Fusion.

### `desk` · Fit · 5.5 s · 13 words

On screen: the Harbour inbox, nothing open yet.
Cue: on the first frame of the desk.

> This clerk gets about fifty commission statements a month, all in different formats.

### `vague` · Timing · 8.2 s · 19 words

On screen: the Brightwater Life email, "October documents", no panel.
Cue: on the click that opens the email.

> That subject fits three processes. A guess now would be wrong more often than right, so it waits.

[If the belief panel is in this shot, leave a beat after "three processes" so the low bars are seen. Say nothing about their values.]

### `plan` · Trust · 14.0 s · 32 words

On screen: the statement opens, the panel appears with five steps, the columns it read, the sum check and the reply.
Cue: on the click that opens BWL-0001182.pdf.

> The columns give it away: policy, premium, commission, a total line. Only one process fits. Before it touches anything you see the plan, and the rows add up to the statement's total.

[If the reworked shot gets about 4 s longer for the belief panel, open with this line: "One bar shoots up as soon as the attachment opens." That is 10 more words.]

### `run` · Depth · 14.0 s · 32 words

On screen: Tab, the agent's cursor fills the Commission tracker, exports, imports into the ERP, replies, archives; the panel ticks steps off. Shown at 2.4× speed.
Cue: on the Tab press.

> Tab. One key hands over 51 clicks and fields, right there in the page. A step gets its tick only once the page confirms it, like the ERP saying six rows imported.

### `done` · Fit · 5.0 s · 11 words

On screen: the inbox with the email archived, the panel reading "All steps done in ... s, each confirmed by the page" (about half a minute).
Cue: when the panel turns to Done.

> That took about half a minute, and there are about fifty a month.

### `lookalike` · Timing · 8.0 s · 18 words

On screen: Ironbridge Underwriters, the same subject, an invoice attached; the panel offers "Schedule payment of a carrier's premium invoices".
Cue: on the click that opens the Ironbridge email.

> Same subject again. This time the attachment is a premium invoice, so the plan is to schedule payments.

### `stop` · Trust · 6.5 s · 15 words

On screen: the Northwind run, Esc, the panel reads "Stopped when you pressed Esc" and "5 steps are left for you. Nothing was undone."
Cue: on the Esc press.

> Esc stops it on the spot. Nothing's rolled back, and it says what's left.

### `quiet` · Timing · 7.0 s · 16 words

On screen: a Brightwater Life newsletter is read and archived. No panel at any point. Shown at 1.5× speed.
Cue: on the click that opens the newsletter.

> Brightwater again, but it's their newsletter. A panel here would be noise, so there isn't one.

### `catalog` · 6.7 s · 15 words

On screen: task 544 on the catalog mockup, review quotes typed into a product description.
Cue: on the first frame of the shot.

> The same core runs a second task, quoting what customers liked on a product page.

### `end` · card · 4.0 s · 9 words

On screen: the end card.
Cue: as the card appears.

> Keyword baseline in these takes. Model results come next.

## 2. Live walkthrough, about 3 minutes

### Before you go on

1. Terminal on the left with a large font, browser on the right. Run `uv run encore desk --case recon-vague-pdf --judge openai`. Without a working key, leave out `--judge`, it runs on the keyword baseline, and you say so.
2. The terminal prints one line per judged moment, for example `working 0.44 | <process> 0.17 vs <process> 0.17 -> QUIET (...)`. That line is what you point at when you talk about probabilities.
3. Have `out/demo/final.mp4` open in a player, paused at the `plan` shot. That's the fallback.
4. Rehearse it once today. In the recorded run the plan comes up as the attachment opens: the statement's headers single out one process, so the "clear" number jumps past its bar. One model call can vary between runs, so if it does not, click Sheets and say "Going to Sheets settles it."
5. Don't type anywhere while the plan is up. The first keystroke withdraws it for that email.

### 0:00 · Inbox, nothing clicked

[Point at the inbox list.]

> This is a mock finance desk at an insurance broker. The clerk gets about fifty commission statements a month, each carrier in its own format, and what happens next is always the same five steps. It's written down, and the tools could do it. Nobody stops in the middle of a task to write a prompt for it, though.

[Point at the terminal.]

> On the left is Encore's log, one line per judged moment. The judge is an OpenAI model that answers with probabilities. It stands in until we have a Jev key.

### 0:35 · Open the vague email

[Click the Brightwater Life email with the subject "October documents". Point at the subject, then at "Please find the monthly file attached."]

> Here's a vague one. October documents, monthly file attached. That could be a commission statement, a premium invoice or a cancellation notice. In the log the second number, whether it's clear which process this is, stays low. So it shows nothing.

[Pause two seconds on the empty screen.]

> That's on purpose. Offering something now would be wrong more often than right, and people stop reading a helper like that.

### 1:05 · Open the attachment

[Click "Open BWL-0001182.pdf". Point at the column headers, then at the total line at the bottom.]

> Now the attachment. Policy ID, GWP, which is the premium, commission amount, and a total at the bottom. That's a commission statement, and reconciliation in the log is now close to 1. That settles it, and the plan comes up.

### 1:25 · The plan

[Point at each part of the panel, top to bottom, as you name it.]

> Here's the plan. Five steps left, 51 clicks and fields. This is how it read this carrier's columns: GWP is the premium, Comm amt is the commission. The six rows add up to 1,866.29, same as the statement's own total line. Here's the reply it'll send, and these two steps are marked because they leave the desk.

[Pause three seconds and let people read.]

> If I started typing now, it would back off on my first keystroke and not come back for this email.

### 2:05 · Tab

[Press Tab.]

> Tab. That's the only approval.

[Point at the cursor labelled Agent, then at the panel as steps tick off.]

> It works in the same page, with a pointer and the keyboard, so you can watch it. A step only gets ticked when the page shows the status it expects, and if it doesn't, the agent stops. On that plan, the judge only answered which process and which column. Everything else was computed in code.

[When the ERP shows "Imported 6 rows · total commission 1,866.29", point at it.]

> That's the ERP's own message. Esc would stop the run at any point and tell me what's left.

### 2:40 · Done

[Point at "All steps done in ... s" and the three "The page says" lines.]

> Done in about half a minute, and each of these lines is what the page said.

[Press Esc to close the panel.]

### 2:50 · Close

> The desk is a mock. We tested the same loop on 24 fresh cases that nobody tuned on, with settings frozen first. The model named the right process every time and handed over 15 of the 18 it should, with one wrong offer. A keyword baseline handed over 7.

### If there's time left

To show Esc live, press it while the agent is entering rows in the Commission tracker. The panel says "Stopped when you pressed Esc" and how many steps are left. Say:

> It stops right there. Whatever it already entered stays, and the panel says what's left for me.

To show it staying quiet, close the panel with Esc after the run, then open the Broker Bulletin Weekly newsletter and archive it. This path is not in the recorded traces, so try it once before you go on. Say:

> A newsletter. There's nothing to hand over, so nothing comes up.

### If something goes wrong live

[Switch to `final.mp4` at the `plan` shot. The video carries its own rehearsal label; add nothing about a model.]

> The live desk is acting up, so here's the recorded take of this exact case.

## 3. The 30-second version

> Encore watches a finance clerk's last minute of work and keeps a probability for each of six look-alike processes. An email that only says October documents fits three, so it stays quiet. The attachment settles it, and Encore shows one plan. One key hands over 51 clicks and fields, each confirmed by the page, and Esc stops it. On 24 fresh cases nobody tuned on, it handed over 15 of the 18 it should, with one wrong offer, where a keyword baseline managed 7.

## 4. Questions judges will likely ask

### How does it know when to step in?

> On every click it asks two things about what's on screen: which of the six processes this is, and whether the email and attachment point to exactly one of them. It shows a plan only when both clear 0.90 in the current fit, the top process is well ahead of the runner-up, and at least five clicks or fields are left to hand over. The second question is there because a choice between six can't say "none of these".

### What if it picks the wrong process?

> Then the wrong name is at the top of the plan, next to columns and a reply that don't fit, and nothing has happened yet. Esc dismisses it, and if you just keep typing it withdraws on the first keystroke and stays away for that email. When we fit the thresholds, one wrong offer costs as much as three right ones, so it's tuned to keep quiet when it's unsure. On the fresh cases it made one wrong offer: the right process, but it read the commission from the gross earnings column when it should have been net. It was very sure, and it should have asked. That's the next thing we fix.

### Why is one approval for 51 actions safe?

> You approve a plan you can read: the process, the columns it read, a sum check against the statement's own total, the reply, and which steps leave the desk. Everything it types is computed in code from the attachment, and during the run a step only counts when the page shows the status it expects. If the page doesn't, or you press Esc, it stops there and tells you what's left.

### What happens with a carrier format it has never seen?

> The process is usually still clear from the attachment; it's the columns that are new. Headers that past runs used act as a prior, a header it has never seen is the judge's call, and if that call is close it asks you one question, like "Which column is the commission?". It asks at most two per email, and if it would need more it stays out of it.

### Why a decision model and not a chat model?

> We need a number we can put a threshold on. A decision model like Jev answers each question as a probability over the options. Without a Jev key this week, we read the same probabilities from an OpenAI model's token log-probabilities, so we can pool it with the run counts and use a fixed rule, fitted on labelled traces, to decide when to speak. A chat model hands you a sentence like "probably the statement", and there's nothing to fit a threshold to.

### What's real and what's mocked?

> The desk is a mock we generated, one page with Mail, Sheets and an ERP and invented data, so there's no real integration. The capture, the matching, the plan and the agent clicking and checking the page are the real code, and the evaluation replays traces through that same code. In the video the calls come from the keyword baseline, or from scripted answers where the label says so. The same companion also runs, without changes, on the team's Cedarbridge ERP with Elsa's scenarios.

### How accurate is it?

> The number we trust most comes from 24 fresh cases we wrote after the last change and scored once, with settings frozen first. There the model named the right process on every judged moment and handed over 15 of the 18 cases it should, with one wrong offer and two misses. The keyword baseline dropped from 96% to 69% on process and handed over 7. Eighteen cases is small, so the interval on 15 of 18 runs from about 61% to 94%. On 40 reworded emails the model chose the right process 34 times, against 28 for the team's hand-written rules, and it got all four refusals right where the rules got none.

### Is it really intelligent?

> Partly, and we can say which part. Choosing the process comes from the model, and it holds on material it has never seen: the fresh cases and the reworded emails. Timing is not shown yet. Our scripted clerk opens the email and then the attachment, so when the plan appears is mostly set by the script, and hiding the clerk's clicks from the model changed nothing. The other pieces of our team's system decide with hand-written rules.

### Is that real computer use?

> Inside the browser, yes. The agent moves a pointer, clicks and types through the browser's own mouse and keyboard events, on controls it finds on the live page at that moment, and nothing is replayed from recorded coordinates. It doesn't drive the whole operating system, and the desk around it is a mock.
