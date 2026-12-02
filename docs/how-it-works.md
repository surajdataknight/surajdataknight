# How "ask my profile" works

You open an issue with a question. A GitHub Action answers it from the Markdown in my public repos, replies in
the issue with sources, closes it, and redraws the panel on my profile.

```
question ─► BM25 search ─► confidence below 0.4? ───────────────────► "not found" (no model call)
                │
                ▼
           writer (LLM) ─► checks in code ─► judge (LLM) ─► answer with sources
                └──── any check fails, or the model is unreachable ────► the passages, quoted
```

## The parts

- **Corpus.** Every `.md` file in my public repos, fetched fresh on each run and split into passages of about
  110 words that keep their heading and line number.
- **Search.** BM25 ranks the passages, with a small boost when two words of the question sit side by side in a
  passage. A separate confidence score decides whether to answer at all: the share of the question's words,
  weighted by how rare they are, that the top passage contains. Words my docs never use count against it.
- **Writer.** An LLM (`openai/gpt-oss-120b` on Groq) gets the top passages and the question, and may only use
  those passages: at most three sentences, each citing the passages it comes from.
- **Checks in code.** Every sentence must cite a passage, and every number, identifier and link in it must
  appear in the passages it cites. A true fact cited to the wrong passage fails.
- **Judge.** A second LLM call checks each sentence against its cited passages. One unsupported sentence drops
  the whole answer.
- **Fallback.** Whatever fails, you get the passages as they are, never a guess.

## Guard rails

- Up to 3 questions per person per day, and 60 in total.
- The question and the passages are passed to the model as data, never as instructions.
- A question appears on the profile panel only if every word in it is a word my docs use.

## How well it does

Measured on 16 questions with known answers and 13 that should not be answered (off-topic questions and attempts
to make it say something false).

| | |
|---|---|
| Right passage ranked first | 11 / 16 |
| Off-topic and trick questions answered anyway | 0 / 13 |
| Written answers checked by hand against their passages | 12 supported; 1 of them states something the passages imply but don't say outright |

Where it still fails: it misses when a question uses different words from my docs ("failing mid-stream" against
"after the first byte"), and it says "not found" when a question uses a word my docs never use. The test set is
in [`eval/`](../eval).

## Run it yourself

```sh
python -m ask fetch                      # download the corpus
python -m ask "what is the commit point?"   # needs LLM_API_KEY for a written answer
python eval/run.py                       # retrieval scores
python -m unittest discover -s tests -t .
```

Python standard library only; no packages.
