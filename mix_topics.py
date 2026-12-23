"""ZYRA offline topic collection. Run python mix_topics.py --help."""
import argparse,csv,re,random,hashlib,itertools,mailbox
from email.parser import BytesParser
from email.policy import default
from pathlib import Path
from collections import Counter
from html.parser import HTMLParser

root=Path(__file__).resolve().parent
d=root/'datasets'
d.mkdir(exist_ok=True)
inbox=d/'imports'
inbox.mkdir(exist_ok=True)
real=d/'topics.csv'
synth=d/'synthetic_topics.csv'
fields='thread_id subject body topic split'.split()
# Five subjects x five follow-ups x eight introductions x five endings.
patterns={
'recruitment':('Interview invitation|Internship application|Hiring update|Candidate shortlist|Job opening','The recruiter will call you|Please share your resume|Choose an interview slot|Our hiring team will follow up|The role description is attached'),
'education':('University exam|Class schedule|Semester timetable|Course registration|Student portal','Contact the professor for help|Check the course page|The department posted new dates|Students can view the syllabus|Ask your instructor about deadlines'),
'work':('Project update|Team meeting|Client review|Sprint planning|Quarterly budget','The project lead needs feedback|Review the proposal|Share progress with the team|The meeting agenda is attached|Please check the milestones'),
'finance':('Bank statement|Card payment|Account balance|Loan installment|Deposit notice','Check your bank account|A transaction was recorded|Review your statement|Contact the bank for details|Your balance has changed'),
'personal':('Family dinner|Weekend trip|Birthday plans|Lunch together|Family reunion','Can you bring dessert|Let me know if you can come|I will pick you up|Dad wants to join us|Can you call me back'),
'promotion':('Flash sale|Exclusive discount|Special offer|Coupon inside|Seasonal deals','Save on your next purchase|Use the promo code|Shop before the sale ends|Get an extra discount|Claim your early bird offer'),
'newsletter':('Weekly digest|Monthly newsletter|Top stories|Industry roundup|Editors picks','Read this edition online|Browse our latest articles|Catch up on this week in news|Read the full issue|Explore the featured stories'),
'social':('New follower|Profile activity|Friend request|Tagged photo|New comment','Open your social feed|Check your profile|Someone mentioned you|View community updates|See who reacted to your post'),
'shopping':('Order confirmation|Delivery notice|Return request|Parcel tracking|Shipping update','Review the order details|Track the package online|Contact the seller for help|Check the delivery address|Your purchase details are available'),
'other':('Maintenance window|Service outage|Privacy policy|System update|Terms of use','Visit our help center|Service information has changed|Check the support page|See the latest service notice|Our support team can help')}
names=list(patterns)
def generate():
    intros=['Hello','Hi there','Just a reminder','A quick note','An update for you','For your information','Please note','Hello again']
    ends=['Thanks','Best regards','Thank you','Regards','All the best']
    with synth.open('x',encoding='utf8',newline='') as f:
        w=csv.writer(f); w.writerow(fields)
        for t,(ss,bs) in patterns.items():
            for i,(s,b,a,z) in enumerate(itertools.product(ss.split('|'),bs.split('|'),intros,ends)):
                w.writerow([f'syn-{t}-{i}',s,f'{a}. {b}. {z}.',t,'train'])
    print('Generated 10000 training variations in',synth)
def read(path):
    if not path.exists():return []
    with path.open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f)
        if r.fieldnames!=fields:raise SystemExit('Unexpected columns in '+str(path))
        return list(r)
def clean(s):
    s=' '.join(''.join(c if c.isprintable() else ' ' for c in s).split())
    s=re.sub(r'(?i)https?://\S+|www\.\S+|\S+@\S+|\d{4,}','[removed]',s)
    return "'"+s if s.startswith(('=','+','-','@')) else s
def key(s,b):return ' '.join((s+' '+b).casefold().split())
def digest(s):return hashlib.sha256(s.encode()).hexdigest()[:24]
class Plain(HTMLParser):
    def __init__(self):
        super().__init__();self.parts=[];self.hide=False
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hide=True
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.hide=False
    def handle_data(self,s):
        if not self.hide:self.parts.append(s)
def parse(f):
    m=BytesParser(policy=default).parse(f)
    p=m.get_body(preferencelist=('plain','html'))
    b=p.get_content() if p else ''
    if p and p.get_content_subtype()=='html':
        h=Plain();h.feed(b);b=' '.join(h.parts)
    return str(m.get('subject','')),b
def candidates(mode):
    if mode=='public':
        path=d/'public_spam.csv'
        if not path.exists():raise SystemExit('Missing datasets/public_spam.csv')
        with path.open(encoding='utf-8-sig',newline='') as f:
            rows=[r for r in csv.DictReader(f) if r['spam']=='0']
        random.Random(42).shuffle(rows)
        for r in rows:yield r['subject'],r['body']
    else:
        for path in sorted(inbox.rglob('*')):
            if not path.is_file():continue
            try:
                if path.suffix.lower()=='.eml':
                    with path.open('rb') as f:yield parse(f)
                elif path.suffix.lower()=='.mbox':
                    box=mailbox.mbox(str(path),create=False)
                    try:
                        for k in box.iterkeys():
                            try:
                                with box.get_file(k) as f:yield parse(f)
                            except Exception:print('Skipped unreadable message')
                    finally:box.close()
            except Exception:print('Skipped unreadable import')
def review(mode):
    log=d/'topic_progress.txt'
    done=set(log.read_text().split()) if log.exists() else set()
    print('Use only permitted text. Redaction is partial. Skip sensitive mail. No attachments opened.')
    print(' | '.join(f'{i} {n}' for i,n in enumerate(names,1)))
    for s,b in candidates(mode):
        s,b=clean(s)[:150],clean(b)[:450]
        k=key(s,b);id_=digest(mode+k)
        if not k or id_ in done or k in seen:continue
        print('\n',s,'\n',b)
        ans=input('Topic 1-10, s skip permanently, Enter quit: ').strip()
        if not ans:break
        if ans!='s':
            if ans not in map(str,range(1,11)):print('Deferred');continue
            t=names[int(ans)-1]
            choice=input('Save displayed excerpt locally? y=yes, e=edit, Enter=defer: ').strip().lower()
            if choice not in ('y','e'):continue
            if choice=='e':
                new=input('Replacement subject (blank defers): ').strip()
                if not new:continue
                s,b=clean(new),clean(input('Redacted body: '))
                if not s or key(s,b) in seen:continue
            thread='mix-'+mode+'-'+digest(re.sub(r'^(?:(?:re|fw|fwd):\s*)+','',s.casefold()) or k)
            override=input('Related conversation? Enter existing thread code or leave blank for automatic grouping: ').strip()
            if override:
                if override not in groups:print('Unknown code, deferred');continue
                thread=override
            i=len({r['thread_id'] for r in rows if r['topic']==t})
            part=groups.get(thread,{3:'validation',7:'test',9:'validation'}.get(i%10,'train'))
            row=dict(zip(fields,[thread,s,b,t,part]))
            with real.open('a',encoding='utf8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields)
                if not f.tell():w.writeheader()
                w.writerow(row)
            groups[thread]=part;rows.append(row);seen.add(key(s,b))
            print('Saved',t,thread,part)
        with log.open('a') as f:f.write(id_+'\n')
        done.add(id_)
    print('Review ended. Personal imports go in',inbox)
def train():
    import joblib
    from sklearn.pipeline import make_pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import classification_report
    tr=[r for r in rows if r['split']=='train']
    va=[r for r in rows if r['split']=='validation']
    counts=Counter(r['topic'] for r in tr)
    if len(counts)<2 or set(counts)!={r['topic'] for r in va}:
        raise SystemExit('Need at least two topics with matching train and validation coverage.')
    pool=read(synth);rng=random.Random(42)
    if not pool:raise SystemExit('Run init first.')
    added=[]
    for t,n in counts.items():
        options=[r for r in pool if r['topic']==t and key(r['subject'],r['body']) not in seen]
        rng.shuffle(options)
        added.extend(options[:min(n,50)])
    def xy(rs):return [key(r['subject'],r['body']) for r in rs],[r['topic'] for r in rs]
    x,y=xy(va)
    for tag,batch in [('real',tr),('mixed',tr+added)]:
        m=make_pipeline(TfidfVectorizer(ngram_range=(1,2)),LogisticRegression(max_iter=1000,class_weight='balanced'))
        m.fit(*xy(batch))
        print(tag,len(batch),'training rows. Real validation only.')
        print(classification_report(y,m.predict(x),zero_division=0))
        folder=root/'models';folder.mkdir(exist_ok=True)
        path=folder/f'topics_{tag}.joblib'
        if not path.exists():joblib.dump(m,path)
        else:print('Existing file kept',path)
parser=argparse.ArgumentParser()
parser.add_argument('mode',choices=['init','public','personal','status','train'])
mode=parser.parse_args().mode
rows=read(real);seen=set();groups={}
for r in rows:
    tid=r['thread_id'];part=r['split'];k=key(r['subject'],r['body'])
    if not tid or not k or k in seen or groups.setdefault(tid,part)!=part or part not in ('train','validation','test') or r['topic'] not in names:raise SystemExit('Check duplicates, topics and splits in topics.csv')
    seen.add(k)
if mode=='init':
    if not synth.exists():generate()
    print('Synthetic rows',len(read(synth)))
    print('Imports folder',inbox)
    ignore=d/'.gitignore'
    if not ignore.exists():ignore.write_text('*\n')
elif mode in ('personal','public'):review(mode)
elif mode=='train':train()
print('Reviewed messages:',len(rows))
for t in names:
    print(t,dict(Counter(r['split'] for r in rows if r['topic']==t)))
