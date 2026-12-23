"""ZYRA spam training. Load only joblib files you generated locally."""
from pathlib import Path
import joblib, sys
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC
from sklearn.pipeline import make_pipeline
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

root = Path(__file__).resolve().parent
source = root/'datasets'/'spam_features.joblib'
target = root/'models'/'spam_model.joblib'

def score(name, model, pair):
    X,y = pair
    predictions = model.predict(X)
    tn,fp,fn,tp = confusion_matrix(y,predictions,labels=[0,1]).ravel()
    p,r,f,_ = precision_recall_fscore_support(y,predictions,average='binary',zero_division=0)
    print(f'{name}: precision {p:.2%}, recall {r:.2%}, F1 {f:.2%}')
    print(f'  Spam found {tp}/{tp+fn}, missed {fn}, legitimate flagged {fp}/{tn+fp}')
    return f,-int(fp)

def train():
    if not source.is_file():
        sys.exit('Run python prepare_spam.py first from the project folder.')
    data = joblib.load(source)
    models = {
        'Multinomial NB':MultinomialNB(alpha=0.1),
        'Logistic regression':LogisticRegression(class_weight='balanced',max_iter=1000),
        'Linear SVM':LinearSVC(class_weight='balanced',random_state=42)
    }
    results = {}
    print('Validation results')
    for name,model in models.items():
        model.fit(*data['train'])
        results[name] = score(name,model,data['validation'])
    winner = max(results,key=results.get)
    print('Selected by validation F1, then fewer false alarms:',winner)
    target.parent.mkdir(exist_ok=True)
    with target.open('xb') as out:
        joblib.dump(make_pipeline(data['vectorizer'],models[winner]),out,compress=3)
    print('Saved',target)
    print('Held-out test')
    score(winner,joblib.load(target).steps[-1][1],data['test'])

def practice():
    if not target.exists(): sys.exit('Run python train_spam.py first.')
    pipeline = joblib.load(target)
    while True:
        text = ' '.join(input('Fictional subject and body (Enter to exit): ').casefold().split())
        if not text: break
        if not pipeline[0].transform([text]).nnz:
            print('No familiar terms. Review manually.')
        else:
            print('Likely spam' if pipeline.predict([text])[0] else 'Predicted non-spam')

if __name__=='__main__':
    if sys.argv[1:]==['--practice']: practice()
    elif target.exists(): print('Existing model kept. Run python train_spam.py --practice')
    else: train()
