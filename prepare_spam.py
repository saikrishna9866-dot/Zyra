"""ZYRA offline preparation for public_spam.csv. No model fitting beyond TF-IDF."""
import csv, re, joblib
from pathlib import Path
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.feature_extraction.text import TfidfVectorizer

root = Path(__file__).resolve().parent / 'datasets'
source = root / 'public_spam.csv'
if not source.is_file():
    raise SystemExit(f'Missing {source}. Place prepare_spam.py next to train.py.')
texts, labels, groups = [], [], []
seen = {}
with source.open(encoding='utf-8-sig', newline='') as f:
    reader = csv.DictReader(f)
    if reader.fieldnames != ['subject','body','spam']:
        raise SystemExit('Expected subject,body,spam')
    for n,row in enumerate(reader,2):
        if None in row or None in row.values() or row['spam'] not in ('0','1'):
            raise SystemExit(f'Invalid row {n}')
        subject,body = [' '.join(row[k].casefold().split()) for k in ('subject','body')]
        text = (subject+' '+body).strip()
        y = int(row['spam'])
        if not text: continue
        if text in seen:
            if seen[text]!=y: raise SystemExit(f'Conflicting labels at row {n}')
            continue
        seen[text]=y
        # Thread IDs are unavailable. Use matching subjects after reply prefixes as a proxy.
        key = re.sub(r'^(?:(?:re|fwd|fw)\s*:\s*)+', '', subject)
        groups.append(key or text)
        texts.append(text)
        labels.append(y)

# Seven folds, five for training and one each for validation and testing.
folds = StratifiedGroupKFold(7,shuffle=True,random_state=42).split(texts,labels,groups)
_,test = next(folds)
_,validation = next(folds)
held = set(test) | set(validation)
train = [i for i in range(len(texts)) if i not in held]
parts = {'train':train,'validation':validation,'test':test}
vectorizer = TfidfVectorizer(ngram_range=(1,2), min_df=2, max_features=30000, sublinear_tf=True)
vectorizer.fit([texts[i] for i in train])
data = {'vectorizer':vectorizer}
used = set()
for name,ids in parts.items():
    keys = {groups[i] for i in ids}
    if used & keys: raise SystemExit('Group overlap')
    used.update(keys)
    y = [labels[i] for i in ids]
    if len(set(y)) != 2: raise SystemExit('Both labels required in each split')
    X = vectorizer.transform([texts[i] for i in ids])
    data[name] = (X,y)
    print(f'{name}: {len(y)} messages, {sum(y)} spam')
out = root / 'spam_features.joblib'
with out.open('wb') as f:
    joblib.dump(data,f,compress=3)
print(f'Prepared {len(texts)} messages. Features: {len(vectorizer.vocabulary_)}')
print('Saved',out)
