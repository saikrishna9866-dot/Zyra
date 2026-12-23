"""Offline ZYRA report. Use only your own locally generated joblib files."""
from pathlib import Path
import joblib
import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, accuracy_score
root = Path(__file__).resolve().parent
try:
    model = joblib.load(root/'models/spam_model.joblib')
    data = joblib.load(root/'datasets/spam_features.joblib')
except FileNotFoundError as e:
    raise SystemExit(f'Missing {e.filename}. Save evaluate_spam.py beside train_spam.py.')
vec = data['vectorizer']
if model[0].vocabulary_ != vec.vocabulary_ or not np.array_equal(model[0].idf_,vec.idf_):
    raise SystemExit('The feature file and model use different TF-IDF settings. Restore the matching pair.')
X,y = data['test']
pred = model[-1].predict(X)
tn,fp,fn,tp = confusion_matrix(y,pred,labels=[0,1]).ravel()
p,r,f,_ = precision_recall_fscore_support(y,pred,average='binary',zero_division=0)
metrics = [('Accuracy',accuracy_score(y,pred)),('Spam precision',p),('Spam recall',r),('Spam F1',f)]
html = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ZYRA | Spam evaluation</title>
<style>body{max-width:680px;margin:5vh auto;padding:0 18px;font:17px/1.5 system-ui;color:#152f48}b{color:#066b63}table{width:100%;text-align:center}td,th{padding:12px 4px}td{background:#ffedd9;font-size:24px}td.ok{background:#d7f4ea}meter{width:100%;height:22px;accent-color:teal}small{color:#506478}</style>"""
html += f"""<b>ZYRA &nbsp; / &nbsp; STAGE 4</b><h1>Spam detection results</h1>
{type(model[-1]).__name__} · {len(y)} held-out emails
<p>ZYRA caught <b>{tp} of {tp+fn}</b> spam messages and missed {fn}. It flagged <b>{fp} of {fp+tn}</b> legitimate messages.</p>
<table><tr><th>Actual label</th><th>Predicted non-spam</th><th>Predicted spam</th></tr>
<tr><th>Non-spam</th><td class=ok>{tn}</td><td>{fp}</td></tr>
<tr><th>Spam</th><td>{fn}</td><td class=ok>{tp}</td></tr></table>"""
for name,val in metrics:
    print(name,format(val,'.2%'))
    html += f'<p>{name} <b>{val:.2%}</b><meter aria-label="{name}" value="{val}"></meter></p>'
html += '<small>Historical SpamAssassin data. Performance on current Gmail messages may differ. Use a fresh test set if you tune the model based on these results.</small></html>'
out=root/'spam_evaluation.html'
out.write_text(html,encoding='utf-8')
print('Missed spam',fn,'False alarms',fp)
print('Saved',out)
