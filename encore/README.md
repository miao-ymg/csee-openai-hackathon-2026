# Encore

Task autocomplete for knowledge work, built for the Marble Cognition track of the CSEE x OpenAI Hackathon.

Encore sits in the browser tab where someone is working. It recognises a repeated task in progress, decides from the evidence on screen whether it knows what comes next, and offers to finish the job with real mouse and keyboard input. It asks when the next step is a close call and says nothing when it has nothing useful to add.

Work in progress. Team interfaces are in [docs/contracts.md](docs/contracts.md).

```sh
uv sync
uv run playwright install chromium
uv run pytest
uv run encore eval
```
