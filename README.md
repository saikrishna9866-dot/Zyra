# ZYRA starter

This is the offline training step of the roadmap. It does not access Gmail, modify mail, generate replies or upload data. Use Python 3.11 or 3.12 and a terminal in this unzipped folder. Install dependencies once with internet access. Use only fictional text in command-line arguments because the shell can retain them.

## Windows PowerShell

```
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe train.py examples.csv --subject "Please confirm your interview today"
```

## macOS or Linux

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python train.py examples.csv --subject "Please confirm your interview today"
```

## Use your own labels

On Windows replace python in the following commands with .\.venv\Scripts\python.exe if your environment is not activated.

1. Keep examples.csv separate. Its 29 fictional messages simply check that the program runs. Expect 21 train, 4 validation and 4 test messages. No accuracy claim follows from those numbers.
2. Copy emails_template.csv to mine.csv. Use a local editor, save as UTF-8 CSV and keep the header. Import data as plain text to avoid spreadsheet formula execution. Quote text containing commas, quotes or line breaks using CSV conventions. No attachments, secrets or unnecessary personal data.
3. Give each conversation a made-up thread_id. Add subject and body (at least one). Use a short topic such as work, personal, recruitment, education, finance, newsletter, promotion or other.
4. Use 1 for yes and 0 for no. important = would missing this matter to you? urgent = important and needs attention within 24 hours of receipt. risk_review = independently verify before acting. A routine sale ending today is not urgent. Only important is predicted by this script. The other labels are for later.
5. Assign split as train, validation or test, roughly 70%, 15%, 15% by conversation. Reserve recent conversations for test. Include both important and routine examples in each part. Keep related templates together. Review near-duplicates manually. The script rejects exact repeated text and conversations shared across parts.
6. Try these commands on your own data.

```
python train.py mine.csv
python train.py mine.csv --threshold 0.4
```

Compare missed important messages and routine messages flagged on validation. Pick a threshold, then use the test set once. Substitute your chosen number below. When you change the model after seeing test results, use a fresh test period.

```
python train.py mine.csv --threshold 0.4 --test --save personal-v1.joblib
```

The saved file contains a dictionary with model and threshold. Save to a new filename each time. Only open model files you trained yourself. Keep the model private since its vocabulary can contain sensitive text. Record the installed versions with python -m pip freeze > versions.txt alongside the model. The model learns from the subject and body only. It does not know who sent the email or check whether the sender is trustworthy.

If the output reports a missing class, add more real labeled conversations. Do not copy one email into multiple splits. If it reports no usable words, include meaningful text. Use a local disk with restricted access. Do not commit private files to source control or sync them to a shared drive.

## Stage 1 practice

After setup, run python practice.py using the same Python interpreter as train.py.
Try "Please confirm your interview today" and "Save on your next order".
Predict the result before pressing Enter. Then try your own fictional subject.
Find one mistake and write down why it matters. A blank line exits.
The score is a ranking signal. The script uses 0.5 as the cutoff and asks for
manual review when every word is unfamiliar. Nothing you type is saved by the script.
