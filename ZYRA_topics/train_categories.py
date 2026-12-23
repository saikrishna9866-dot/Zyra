"""Run locally with python train_categories.py or add --practice."""
import csv,sys,joblib
from collections import Counter
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline
from sklearn.metrics import classification_report,confusion_matrix
from sklearn.svm import LinearSVC
root=Path(__file__).resolve().parent
model=root/'category_trial.joblib'
if '--practice' in sys.argv:
    if not model.exists():sys.exit('Run python train_categories.py first.')
    clf=joblib.load(model)
    while True:
        s=input('Subject and body (Enter exits): ').strip()
        if not s:break
        print(clf.predict([s])[0] if clf[0].transform([s]).nnz else 'Review manually')
    sys.exit()
with (root/'zyra_topics_50000.csv').open(encoding='utf-8-sig',newline='') as f:
    rows=list(csv.DictReader(f))
labels=sorted({r['topic'] for r in rows})
counts=Counter((r['topic'],r['split']) for r in rows)
assert len(labels)==10 and len(rows)==len({r['thread_id'] for r in rows})==len({r['body'].casefold() for r in rows})==50000
for t in labels:assert [counts[t,k] for k in ['train','validation','test']]==[4000,500,500]
def split(k):
    return list(zip(*[(r['subject']+' '+r['body'],r['topic']) for r in rows if r['split']==k]))
clf=make_pipeline(TfidfVectorizer(ngram_range=(1,2),min_df=3,sublinear_tf=True),LinearSVC(random_state=42))
clf.fit(*split('train'))
for k in ['validation','test']:
    x,y=split(k)
    pred=clf.predict(x)
    report=classification_report(y,pred,labels=labels,digits=4,zero_division=0)
    print(k,report)
    (root/(k+'_metrics.txt')).write_text(report,encoding='utf8')
    with (root/(k+'_matrix.csv')).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Actual / predicted',*labels])
        for name,row in zip(labels,confusion_matrix(y,pred,labels=labels)):w.writerow([name,*row])
joblib.dump(clf,model,compress=3)
print('Synthetic trial only. Saved',model)
