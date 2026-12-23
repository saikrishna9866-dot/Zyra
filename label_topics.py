"""Local ZYRA topic labeling. No network access."""
import csv,sys
from pathlib import Path
from collections import Counter
topics='recruitment education work finance personal promotion newsletter social shopping other'.split()
header='thread_id subject body topic split'.split()
path=Path(__file__).resolve().parent/'datasets'/'topics.csv'
if not path.exists(): sys.exit('Place this script beside topics.py and run python topics.py demo first.')
threads={}
seen=set()
groups=set()
counts=Counter()
def register(row):
    thread,s,b,t,part=row
    key=' '.join((s+' '+b).casefold().split())
    if not key or key in seen or not thread or t not in topics or part not in ('train','validation','test') or threads.get(thread,part)!=part:
        sys.exit('Invalid or repeated entry. Check topics.csv.')
    threads[thread]=part
    seen.add(key)
    groups.add((thread,t))
    counts[t,part]+=1

with path.open(encoding='utf-8-sig',newline='') as f:
    reader=csv.reader(f)
    if next(reader,None)!=header: sys.exit('Unexpected header. Check topics.csv.')
    for n,row in enumerate(reader,2):
        if not row: continue
        if len(row)!=5: sys.exit(f'Check row {n}')
        register([x.strip() for x in row])
def report():
    print('Topic           Train  Validation  Test')
    for t in topics:
        print(f'{t:15} {counts[t,"train"]:5} {counts[t,"validation"]:10} {counts[t,"test"]:5}')
    active={t for _,t in groups}
    ready=len(active)>=2 and all(counts[t,'train'] and counts[t,'validation'] for t in active)
    print(len(seen),'messages in',len(threads),'conversations.')
    print('Split coverage ready for a trial.' if ready else 'Need at least two topics with training and validation examples for each active topic.')
def clean(text):
    text=text.strip()
    return "'"+text if text.startswith(('=','-','+','@')) else text
report()
if '--status' in sys.argv: sys.exit()
print('Use only redacted text. Blank subject exits. Use the same code for replies or similar templates.')
while True:
    s=clean(input('Subject: '))
    if not s: break
    b=clean(input('Short body (one line, optional): '))
    if ' '.join((s+' '+b).casefold().split()) in seen:
        print('Duplicate skipped.')
        continue
    print(' | '.join(f'{i} {t}' for i,t in enumerate(topics,1)))
    choice=input('Topic number: ').strip()
    while choice not in [str(i) for i in range(1,11)]:
        choice=input('Choose 1 to 10: ').strip()
    t=topics[int(choice)-1]
    thread=clean(input('Conversation code (Enter for new): '))
    if not thread:
        i=len(threads)+1
        while f'zy{i}' in threads: i+=1
        thread=f'zy{i}'
    index=sum(topic==t for _,topic in groups)%10
    part=threads.get(thread,{3:'validation',7:'test',9:'validation'}.get(index,'train'))
    print(thread,t,part)
    if input('Save? Enter=yes, n=skip: ').strip(): continue
    row=[thread,s,b,t,part]
    register(row)
    with path.open('a',encoding='utf-8',newline='') as f: csv.writer(f).writerow(row)
    print('Saved.',len(seen),'total.')
report()
