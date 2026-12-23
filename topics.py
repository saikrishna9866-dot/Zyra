"""ZYRA offline topic demo and local training. Only load trusted local models."""
import sys,csv,joblib
from pathlib import Path
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

samples = {
'recruitment':'Interview invitation for software engineer|Please confirm your interview slot|Your job application was shortlisted|Internship offer letter|Recruiter requests your resume',
'education':'University exam schedule|Submit your course assignment|Semester results available|Your class timetable changed|Scholarship application deadline',
'work':'Team project meeting tomorrow|Please review the client proposal|Budget approval needed|Project status report|Team meeting agenda',
'finance':'Your bank statement is ready|Credit card bill due|Payment failed on your account|Salary credited to bank account|Loan payment reminder',
'personal':'Family dinner this weekend|Happy birthday from grandma|Can you pick me up|Our holiday photos|Lunch with friends',
'promotion':'Flash sale ends tonight|Save 50 percent today|Exclusive discount coupon|Shop our special offers|Limited time deal',
'newsletter':'Weekly news digest|Top stories this week|Monthly newsletter|Editor picks for this issue|Technology roundup',
'social':'New follower on Instagram|Someone liked your photo|Friend request received|You were tagged in a post|New comment on your post',
'shopping':'Your order has shipped|Package out for delivery|Return request approved|Order confirmation and receipt|Your parcel has arrived',
'other':'Scheduled maintenance notice|New privacy policy|Account settings updated|Service outage resolved|Terms of use updated'}
root=Path(__file__).resolve().parent
data=root/'datasets'
models=root/'models'
data.mkdir(exist_ok=True)
models.mkdir(exist_ok=True)
file=data/'topics.csv'
header=['thread_id','subject','body','topic','split']
if not file.exists():
    with file.open('x',encoding='utf-8',newline='') as f: csv.writer(f).writerow(header)
mode=sys.argv[1:] or ['demo']
if mode not in (['demo'],['train'],['practice']):
    sys.exit('Use python topics.py demo, train or practice')
demo=mode==['demo']
out=models/('topic_demo.joblib' if demo else 'topic_model.joblib')
if demo:
    rows=[(s,t) for t,items in samples.items() for s in items.split('|')]
    print('Demo only. 50 fictional subjects across 10 topics.')
    print('Topics:',', '.join(samples))
elif mode==['train']:
    rows,valid=[],[]
    threads,seen={},set()
    with file.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=header: sys.exit('Expected '+','.join(header))
        for i,r in enumerate(reader,2):
            if None in r or None in r.values(): sys.exit(f'Check columns on row {i}')
            thread,s,b,t,part=[r[k].strip() for k in header]
            text=' '.join((s+' '+b).split())
            if not thread or not text or t not in samples or part not in ('train','validation','test'):
                sys.exit(f'Check fields on row {i}. Topics: '+', '.join(samples))
            if threads.setdefault(thread,part)!=part or text.casefold() in seen:
                sys.exit(f'Duplicate or split conversation at row {i}')
            seen.add(text.casefold())
            if part=='train': rows.append((text,t))
            elif part=='validation': valid.append((text,t))
    classes={t for _,t in rows}
    if len(classes)<2 or classes!={t for _,t in valid}:
        sys.exit('Include at least two topics and the same topics in train and validation.')
else:
    if not out.exists(): sys.exit('Train on topics.csv first.')
    model=joblib.load(out)
if mode!=['practice']:
    model=make_pipeline(TfidfVectorizer(ngram_range=(1,2),stop_words='english'),LogisticRegression(class_weight='balanced',max_iter=1000))
    X,y=zip(*rows)
    model.fit(X,y)
    if not demo:
        Xv,yv=zip(*valid)
        print('Validation only. Test rows reserved.')
        print(classification_report(yv,model.predict(Xv),zero_division=0))
    if out.exists() and not demo: sys.exit('Existing model kept. Use practice or rename it before saving another version.')
    joblib.dump(model,out)
    print('Saved',out)
while True:
    text=input('Email text (Enter to exit): ').strip()
    if not text: break
    if not model[0].transform([text]).nnz: print('Unfamiliar vocabulary. Review manually.')
    else: print('Suggested topic:',model.predict([text])[0])
