# Scam Investigator (LLM agent)

Gives a suspicious message to an LLM that checks links and asks this project's own classifier for a second opinion, then returns a verdict with exact quotes as evidence.

```mermaid
flowchart LR
  M[Message] --> K[Mask long numbers]
  K --> P[Prompt with 6 similar<br>labelled messages]
  P --> L[Gemini]
  L -- check_link --> T[Tools]
  L -- score_with_classifier --> T
  T --> L
  L --> V[submit_verdict]
  V --> C{Quotes really in<br>the message?}
  C -- no --> L
  C -- yes --> R[Verdict and advice]
```

## Techniques

| Technique | What it does | Code |
|---|---|---|
| Dynamic few-shot | Retrieves the 3 closest scams and 3 closest genuine messages with character TF-IDF | `tools.py` |
| Tool use | The model chooses when to check a link or ask the classifier | `core.py` |
| Structured output | The verdict arrives as a function call with fixed fields | `prompts.py` |
| Evidence check | A quote that isn't in the message is sent back to be corrected | `core.py` |
| Prompt injection defence | The message is JSON-quoted, labelled as untrusted and tested with attacks | `prompts.py`, `data/injection.tsv` |
| Evaluation | Three variants compared with the original detector on the same messages | `evaluate.py` |

## Run it

Needs Python 3.10+, Node 18+ and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
pip install -r agent/requirements.txt
$env:GEMINI_API_KEY="your key"        # Windows PowerShell
# export GEMINI_API_KEY="your key"    # macOS or Linux
python -m agent "Your SBI KYC expired. Update at http://sbi-kyc.example"
```

If it gets stuck or shows an error, run `python agent/check_gemini.py`. It checks your key and finds a free model that answers.

Never put the key in a file that you commit. Set `GEMINI_MODEL` to try another model.

## Evaluation

```bash
python -m agent.evaluate --set dev --show    # tune the prompt on these 30 messages
python -m agent.evaluate --set holdout       # run once, when the prompt is final
python -m agent.evaluate --set injection     # 8 scams that give the model orders
```

| Variant | Similar examples | Tools |
|---|---|---|
| `zero_shot` | no | no |
| `few_shot` | yes | no |
| `agent` | yes | yes |

Results are saved to `reports/llm_results.json`. After changing a prompt, raise `VERSION` in `prompts.py`.

### Results

Not measured yet. Run the commands above and paste the tables here.

## Privacy

Unlike the web app, the agent sends the message to Google. Numbers of 6 or more digits are masked first, but names, links and short codes are not. On Gemini's free tier, Google may use the content to improve its products, so don't paste real private messages.

## Limits

- The test sets are small (40 and 8 messages), so a difference of one or two messages means little.
- LLM answers can vary between runs.
- It reads the link's address only and never opens it.

Tests need no API key: `pip install pytest`, then `python -m pytest agent/tests`.
