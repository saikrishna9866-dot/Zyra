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
    if mode in ('public','spam'):
        path=d/'public_spam.csv'
        if not path.exists():raise SystemExit('Missing datasets/public_spam.csv')
        with path.open(encoding='utf-8-sig',newline='') as f:
            rows=[r for r in csv.DictReader(f) if r['spam']==str(int(mode=='spam'))]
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
import streamlit as st
import plotly.graph_objects as go
import joblib,sys,subprocess,shutil
from datetime import datetime
st.set_page_config(page_title="ZYRA | Dataset manager",layout="wide")
st.markdown("""<style>.stApp, [data-testid=stHeader]{background:#101622;color:#eef4ff}
.stMainBlockContainer{max-width:1160px;padding-top:3rem}
[data-testid=stVerticalBlockBorderWrapper],[data-testid=stMetric]{background:#192334;border-radius:14px;padding:16px}
[data-testid=stMetricValue]{color:#63e4bf}
.stApp label p,[data-testid=stCaptionContainer] p{color:#afc4db!important}
.stApp h1,.stApp h2,.stApp h3{color:white}
</style>""",unsafe_allow_html=True)
st.caption('ZYRA    /    LOCAL WORKSPACE')
st.title('Dataset manager')
rows=read(real)
groups={r['thread_id']:r['split'] for r in rows}
seen={key(r['subject'],r['body']) for r in rows}
log=d/'topic_progress.txt'
done=set(log.read_text().split()) if log.exists() else set()
@st.cache_data
def count(path,stamp,label):
    with open(path,encoding='utf-8-sig',newline='') as f:
        return sum(1 for r in csv.DictReader(f) if r.get('spam','0')==label)
def size(path,label='0'):
    return count(str(path),path.stat().st_mtime_ns,label) if path.exists() else 0
def store(data,extension):
    if extension not in ('.eml','.mbox'):raise ValueError('Unsupported file')
    path=inbox/(hashlib.sha256(data).hexdigest()+extension)
    if path.exists():return 0
    with path.open('xb') as f:f.write(data)
    return 1
for c,(label,value) in zip(st.columns(5),[('Topic labels',len(rows)),('Topics covered',f'{len(set(r["topic"] for r in rows))} / 10'),('Public non-spam',size(d/'public_spam.csv')),('Public spam',size(d/'public_spam.csv','1')),('Synthetic',size(synth))]):
    c.metric(label,f'{value:,}' if isinstance(value,int) else value)
feedback=d/'spam_reviews.csv'
reviews={}
if feedback.exists():
    with feedback.open(encoding='utf8',newline='') as f:
        reviews={r['id']:r['status'] for r in csv.DictReader(f)}
done.update(reviews)
page=st.radio('Section',['Review','Import','Coverage','Train','Spam CSV'],horizontal=True,label_visibility='collapsed')
if 'notice' in st.session_state:st.success(st.session_state.pop('notice'))
if page=='Import':
    st.subheader('Import personal messages')
    st.write('Select permitted files only. Original emails including attachments stay on disk in datasets/imports. Remove them there when finished. For large MBOX files, copy directly into that folder.')
    uploads=st.file_uploader('Email files',type=['eml','mbox'],accept_multiple_files=True)
    if st.button('Save to local imports',disabled=not uploads,type='primary'):
        total=sum(store(u.getvalue(),Path(u.name).suffix.lower()) for u in uploads)
        st.success(f'{total} new files saved. Choose Review → Personal.')
elif page=='Spam CSV':
    import io
    st.subheader('Import labeled spam data')
    st.write('Choose a CSV with text or subject and body, plus label, label_num or spam. Ham = non-spam (0), spam = 1. Existing datasets and models stay unchanged.')
    upload=st.file_uploader('Labeled email CSV',type=['csv'])
    if upload is None:st.stop()
    def convert(raw):
        try: text=raw.decode('utf-8-sig')
        except UnicodeDecodeError:text=raw.decode('cp1252')
        csv.field_size_limit(10000000)
        src=csv.DictReader(io.StringIO(text,newline=''))
        cols={c.strip().lower():c for c in src.fieldnames or []}
        labels=[cols[c] for c in ('spam','label','label_num','v1') if c in cols]
        body=next((cols[c] for c in ('text','body','message','v2') if c in cols),None)
        if not labels or not body:raise ValueError('Unrecognized headers. Check the required columns above.')
        lut={'spam':1,'ham':0,'non-spam':0,'0':0,'1':1,'0.0':0,'1.0':1}
        pool={};ambiguous=set();total=0
        with (d/'public_spam.csv').open(encoding='utf-8-sig',newline='') as f:
            for r in csv.DictReader(f):
                pool[key(r['subject'],r['body'])]=(r['subject'],r['body'],int(r['spam']))
        original=set(pool)
        for r in src:
            total+=1
            if None in r or None in r.values():raise ValueError(f'Malformed record {total}')
            values={lut.get(r[c].lower().strip()) for c in labels}
            if len(values)!=1 or None in values:raise ValueError(f'Unknown or conflicting labels in record {total}')
            y=values.pop()
            s=r.get(cols.get('subject'),'')
            b=r[body]
            if not s and b.lower().startswith('subject:'):
                s,_,b=b[8:].partition('\n')
            s,b=clean(s)[:500],clean(b)[:12000]
            k=key(s,b)
            if not k:continue
            if k in pool and pool[k][2]!=y:ambiguous.add(k)
            else:pool[k]=(s,b,y)
        for k in ambiguous:pool.pop(k,None)
        return total,len(pool.keys()-original),len(ambiguous),list(pool.values())
    try: total,added,conflict,merged=convert(upload.getvalue())
    except (ValueError,OSError,csv.Error) as err:
        st.error(str(err));st.stop()
    positives=sum(r[2] for r in merged)
    st.write(f'{total:,} incoming rows · {added:,} new unique messages · {conflict:,} conflicting texts excluded')
    st.write(f'Combined dataset · {positives:,} spam · {len(merged)-positives:,} non-spam')
    st.caption('Review the label mapping before training. This creates a separate local copy containing email text with partial redaction. Only use data you have permission to process.')
    if st.button('Train separate spam model',type='primary',disabled=not added):
        import tempfile
        scripts=[root/'prepare_spam.py',root/'train_spam.py']
        if not all(p.exists() for p in scripts):st.error('Place prepare_spam.py and train_spam.py beside this dashboard.');st.stop()
        folder=Path(tempfile.mkdtemp(prefix='spam_run_',dir=d))
        (folder/'datasets').mkdir()
        with (folder/'datasets/public_spam.csv').open('w',encoding='utf8',newline='') as f:
            writer=csv.writer(f);writer.writerow(['subject','body','spam']);writer.writerows(merged)
        st.write('Run folder',str(folder))
        with st.spinner('Preparing features and comparing classifiers…'):
            for script in scripts:
                shutil.copyfile(script,folder/script.name)
                run=subprocess.run([sys.executable,'-X','utf8',script.name],cwd=folder,capture_output=True,encoding='utf8')
                st.code(run.stdout)
                if run.returncode:st.error(run.stderr);st.stop()
        st.success('Candidate saved in '+str(folder/'models/spam_model.joblib'))
        st.caption('The review screen still uses the original model. This run has a new test split. Compare both models on the same fresh mail before switching.')
elif page=='Coverage':
    st.subheader('Spam decisions')
    totals=Counter(reviews.values())
    st.write(f"Spam · {totals['Spam']}    |    Non-spam · {totals['Non-spam']}    |    Unsure · {totals['Unsure']}")
    st.caption('Only decisions saved with this version are counted. Public dataset totals stay unchanged.')
    st.subheader('Reviewed emails by topic')
    fig=go.Figure()
    for part,color in zip(['train','validation','test'],['#5fe0bb','#9795ff','#f7c46e']):
        counts=Counter(r['topic'] for r in rows if r['split']==part)
        fig.add_bar(y=names,x=[counts[t] for t in names],orientation='h',name=part.title(),marker_color=color)
    fig.update_layout(barmode='stack',height=415,template='plotly_dark',paper_bgcolor='#101622',plot_bgcolor='#101622',margin=dict(t=10,b=20),xaxis=dict(tickformat='d',minallowed=0),legend=dict(orientation='h'))
    st.plotly_chart(fig,theme=None)
    st.caption('Each conversation stays in one split. Synthetic examples are excluded from this chart.')
elif page=='Train':
    st.subheader('Compare topic models')
    active={r['topic'] for r in rows}
    missing=[f'{t} ({part})' for t in sorted(active) for part in ('train','validation') if not any(r['topic']==t and r['split']==part for r in rows)]
    if len(active)<2:st.info('Label at least two topics.')
    if missing:st.info('Still needed for training or validation — '+', '.join(missing))
    if not synth.exists():st.warning('Run python mix_topics.py init first.')
    st.write('Compare reviewed examples alone with a mix of reviewed and synthetic examples. Test rows stay reserved. Existing model files are kept. Scores describe this run.')
    if st.button('Train and compare',type='primary',disabled=bool(missing) or len(active)<2 or not synth.exists()):
        with st.spinner('Training both classifiers…'):
            result=subprocess.run([sys.executable,'-X','utf8',str(root/'mix_topics.py'),'train'],capture_output=True,encoding='utf8',cwd=root)
        if result.returncode:st.error(result.stderr)
        else:st.session_state.results=result.stdout
    if 'results' in st.session_state:st.code(st.session_state.results)
else:
    mode=st.radio('Queue',['Public','Spam','Personal'],horizontal=True).lower()
    if mode in ('public','spam') and not (d/'public_spam.csv').exists():st.info('Add datasets/public_spam.csv first.');st.stop()
    for s,b in candidates(mode):
        s,b=clean(s)[:150],clean(b)[:450]
        k=key(s,b);uid=digest(mode+k)
        if k and k not in seen and uid not in done:break
    else:st.info('Queue empty. Select another source or import messages.');st.stop()
    thread='mix-'+mode+'-'+digest(re.sub(r'^(?:(?:re|fw|fwd):\s*)+','',s.casefold()) or k)
    @st.cache_resource
    def load_local(path,stamp):
        return joblib.load(path)
    suggestion=None
    for filename in ['topics_mixed','topics_real','topic_model','topic_demo']:
        path=root/'models'/(filename+'.joblib')
        if path.exists():
            try:
                m=load_local(str(path),path.stat().st_mtime_ns)
                if m[0].transform([k]).nnz:
                    suggestion=str(m.predict([k])[0])
                    break
            except Exception:st.warning('Could not read '+filename)
    left,right=st.columns([3,2])
    with left:
        st.subheader('Review excerpt')
        st.caption('Check for personal details before saving. Edit or remove any sensitive text.')
        subject=st.text_input('Subject',s,key='s'+uid)
        body=st.text_area('Message',b,height=205,key='b'+uid)
    with right:
        st.subheader('Classify message')
        spam_path=root/'models'/'spam_model.joblib'
        if spam_path.exists():
            try:
                clf=load_local(str(spam_path),spam_path.stat().st_mtime_ns)
                if clf[0].transform([k]).nnz:
                    st.caption('Spam model suggests ' + ('spam' if clf.predict([k])[0] else 'non-spam'))
            except Exception:
                st.caption('Spam prediction unavailable. Review manually.')
        status=st.radio('Spam status',['Spam','Non-spam','Unsure'],index={'spam':0,'public':1,'personal':2}[mode],horizontal=True,key='spam'+uid)
        include=st.checkbox('Also save a topic',value=status!='Spam',key='include'+uid+status)
        if not include:st.caption('Only the spam decision and message identifier will be recorded.')
        st.caption('Suggestion from '+filename if suggestion else 'Choose a topic manually')
        topic=st.selectbox('Category',names,index=names.index(suggestion) if suggestion in names else None,key='t'+uid,disabled=not include)
        group=st.selectbox('Conversation',['Automatic']+list(groups),key='g'+uid,disabled=not include)
        if group!='Automatic':thread=group
        if include and topic:
            i=len({r['thread_id'] for r in rows if r['topic']==topic})
            part=groups.get(thread,{3:'validation',7:'test',9:'validation'}.get(i%10,'train'))
            st.caption('Destination • '+part)
        save=st.button('Approve and next',type='primary',disabled=include and not topic)
        skip=st.button('Skip permanently')
        if save or skip:
            if read(real)!=rows or (log.exists() and uid in log.read_text().split()):st.rerun()
            if save and include:
                subject,body=clean(subject),clean(body)
                if not key(subject,body) or key(subject,body) in seen:st.error('Empty or duplicate entry.');st.stop()
                if real.exists() and not (d/'topics.before-dashboard.csv').exists():shutil.copyfile(real,d/'topics.before-dashboard.csv')
                with real.open('a',encoding='utf8',newline='') as f:
                    w=csv.writer(f)
                    if not f.tell():w.writerow(fields)
                    w.writerow([thread,subject,body,topic,part])
            if save:
                with feedback.open('a',encoding='utf8',newline='') as f:
                    w=csv.writer(f)
                    if not f.tell():w.writerow(['id','queue','status','topic_id'])
                    w.writerow([uid,mode,status,digest(key(subject,body)) if include else ''])
            with log.open('a') as f:f.write(uid+'\n')
            st.session_state.notice='Saved • '+status+(' / '+topic if include else '') if save else 'Skipped'
            st.rerun()
