# UPI Scam Detector

Paste an SMS or WhatsApp message and see how likely it is to be a scam, which words gave it away, and what to do next. It works with English, Hindi and Hinglish, and the AI model runs inside your browser, so messages never leave your device.

![A fake electricity message marked as a likely scam](docs/scam.png)

## Features

- **Risk score** from a trained machine learning model
- **Highlighted reasons**, such as "Asks for a secret code" or "Wants a payment first"
- **Link check** for look-alike bank names, short links and disguised addresses
- **Clear next steps**, including the 1930 cyber fraud helpline
- **English and Hindi** interface
- **Quiz** to practise spotting scams
- **Private:** no account, no server and no tracking

| Hindi | Quiz |
|---|---|
| ![Hindi result](docs/hindi.png) | ![Quiz](docs/quiz.png) |

## Run it

There is nothing to install. Download the project and double-click `index.html`.

## How it works

```mermaid
flowchart LR
  M[Message] --> W[Words and word pairs]
  M --> T[17 tactics and signs<br>in 3 languages]
  M --> L[Link check]
  W --> A[TF-IDF and<br>logistic regression]
  T --> A
  A --> S[Risk score]
  T --> S
  L --> S
  S --> R[Verdict, reasons and advice]
```

1. `training/train.py` trains the model in Python with scikit-learn and exports its weights to `js/model.js`.
2. `js/detector.js` runs the same model in the browser. A test checks that both give the same scores.
3. A few requests, such as "enter your PIN to receive money", are never genuine, so they always get a high score.

## Results

"Flagged" means the app says "Be careful" or "Likely a scam".

| Test | Scams flagged | Genuine messages cleared |
|---|---|---|
| **New, deliberately tricky Indian messages** | **15 of 20** | **15 of 20** |
| Same messages, model trained on public data only | 9 of 20 | 9 of 20 |
| Public SMS Spam Collection, held-out 20% | 126 of 131 | 876 of 904 |
| Indian messages, 5-fold cross-validation | 125 of 125 | 131 of 142 |

**The first row is the most realistic one.** Those messages were written after the model's settings were fixed. The cross-validation row is too optimistic, because the tactics were written with those messages in view. All the numbers are in `reports/results.json`.

It mostly misses scams that sound like ordinary conversation, such as a caller asking you to "read out the number that came".

## LLM agent

[`agent/`](agent/README.md) is an optional command-line version in which an LLM investigates the message. It retrieves similar examples, calls tools for links and the classifier, and must quote its evidence. An evaluation script compares it with the model above.

The agent sends the message to the Gemini API. The web app does not, and still runs fully in your browser.

## Data

- **Public:** [SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection) by Almeida, Hidalgo and Yamakami (CC BY 4.0). The training script downloads it.
- **Indian messages:** 307 examples written for this project, covering scams such as KYC, refund, electricity, parcel, job, loan and "digital arrest". They are not real people's messages, and the phone numbers and links are made up.

## Train it again

```bash
pip install -r training/requirements.txt
python training/train.py
node training/report.js
node --test tests/*.test.js
```

## Limits

- It misses some scams and wrongly flags some genuine messages. "No common scam signs" does not mean a message is safe.
- The Indian messages are few and written by hand. Real messages, shared with permission and with personal details removed, would improve it most.
- It reads text only, not screenshots, calls or QR codes.

If you have lost money, call **1930** or report it at [cybercrime.gov.in](https://cybercrime.gov.in) straight away.

## Author

[Yash Jaiswal](https://github.com/Yashjaiswal01). MIT licensed. Font: Anek (SIL Open Font License).
