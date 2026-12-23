"""ZYRA - Train a personal importance classifier on a local CSV. No Gmail connection."""
import argparse
import csv
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix
from sklearn.pipeline import make_pipeline


def load(path):
    splits = {part: [] for part in ('train', 'validation', 'test')}
    threads, texts = {}, {}
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        required = {'thread_id','subject','body','topic','important','urgent','risk_review','split'}
        if set(reader.fieldnames or []) != required or len(reader.fieldnames) != len(required):
            raise ValueError('Use the exact header from emails_template.csv.')
        for line, row in enumerate(reader, 2):
            if None in row or None in row.values():
                raise ValueError(f'Row {line}: wrong number of columns.')
            row = {k: v.strip() for k,v in row.items()}
            part, thread = row['split'], row['thread_id']
            text = ' '.join((row['subject']+' '+row['body']).split())
            if not thread or not text or part not in splits:
                raise ValueError(f'Row {line}: check thread_id, subject/body and split.')
            if any(row[k] not in ('0','1') for k in ('important','urgent','risk_review')):
                raise ValueError(f'Row {line}: each flag must be 0 or 1.')
            if row['urgent']=='1' and row['important']=='0':
                raise ValueError(f'Row {line}: mark urgent only for important messages.')
            if threads.setdefault(thread, part) != part:
                raise ValueError(f'Row {line}: a thread crosses splits.')
            key = text.casefold()
            if key in texts:
                raise ValueError(f'Rows {texts[key]} and {line}: duplicate text.')
            texts[key] = line
            splits[part].append((text, int(row['important']), line))
    return splits


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('file', type=Path)
    p.add_argument('--test', action='store_true', help='Use the reserved test rows once choices are fixed')
    p.add_argument('--threshold', type=float, default=0.5)
    p.add_argument('--subject', default='')
    p.add_argument('--body', default='')
    p.add_argument('--save', type=Path, help='Save a private local model to a NEW file')
    args = p.parse_args()
    if not 0 <= args.threshold <= 1:
        p.error('Choose a threshold from 0 to 1.')
    try:
        data = load(args.file)
    except (OSError, ValueError, csv.Error) as exc:
        p.error(str(exc))
    part = 'test' if args.test else 'validation'
    for key in ('train', part):
        if {label for _,label,_ in data[key]} != {0,1}:
            p.error(f'Include both important and routine examples in {key}.')
    x,y,_ = zip(*data['train'])
    model = make_pipeline(TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True),
                          LogisticRegression(class_weight='balanced', max_iter=1000, random_state=42))
    try:
        model.fit(x, y)
    except ValueError as exc:
        p.error(str(exc))
    messages, actual, ids = zip(*data[part])
    selected = model.predict_proba(messages)[:,1] >= args.threshold
    tn, fp, fn, tp = confusion_matrix(actual, selected, labels=[0,1]).ravel()
    print(f'Trained on {len(x)} messages. Evaluated on {len(messages)} ({part}). Threshold {args.threshold:g}')
    print(f'Important found: {tp}/{tp+fn} (recall {tp/(tp+fn):.1%}). Routine flagged: {fp}/{fp+tn}.')
    print('Precision:', f'{tp/(tp+fp):.1%}' if tp+fp else 'undefined (no selections)')
    print('Missed important CSV records (header counts as 1):',
          [i for i,flag,truth in zip(ids,selected,actual) if truth and not flag])
    if tp+fn < 50:
        print('Few important examples. Use this as a workflow check only.')
    if args.subject or args.body:
        score = model.predict_proba([args.subject+' '+args.body])[0,1]
        print(f'Importance score: {score:.3f}. Highlight:', 'yes' if score>=args.threshold else 'no')
    if args.save:
        import joblib
        try:
            with args.save.open('xb') as output:
                joblib.dump({'model':model,'threshold':args.threshold},output)
        except OSError as exc:
            p.error(str(exc))


if __name__ == '__main__':
    main()
