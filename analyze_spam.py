"""ZYRA offline review. All output is aggregate data."""
import csv
from pathlib import Path
from statistics import median

root = Path(__file__).resolve().parent
source = root / 'datasets' / 'public_spam.csv'
if not source.is_file():
    raise SystemExit(f'Expected CSV at {source}')
with source.open(encoding='utf-8-sig', newline='') as file:
    reader = csv.DictReader(file)
    if reader.fieldnames != ['subject','body','spam']:
        raise SystemExit('Expected subject,body,spam in this order.')
    rows = list(reader)
if not rows or any(None in r or r['spam'] not in ('0','1') for r in rows):
    raise SystemExit('Empty CSV or malformed rows. Check the original file.')
n = len(rows)
texts = [' '.join((r['subject']+' '+r['body']).casefold().split()) for r in rows]
checks = {'Missing subject':sum(not r['subject'].strip() for r in rows),
          'Missing body':sum(not r['body'].strip() for r in rows),
          'Both missing':texts.count(''),
          'Repeated messages after case and space normalization':n-len(set(texts))}
html = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>ZYRA dataset review</title>
<style>body{max-width:680px;margin:5vh auto;padding:0 20px;color:#182e42;font:17px/1.6 system-ui}h1{line-height:1.15}h2{font-size:21px;margin-top:32px}b{color:#006c64}i{display:block;height:14px;border-radius:4px}p{border-bottom:1px solid #d7e4ec;padding-bottom:12px}small{color:#405569}</style>
<b>ZYRA &nbsp; / &nbsp; STAGE 2.2</b>"""
html += f'<h1>{n:,} emails in the public spam dataset</h1>'
for label,name,color in [('0','Non-spam','#00776f'),('1','Spam','#ce603a')]:
    group = [r for r in rows if r['spam']==label]
    share = len(group)/n
    words = median(len(r['body'].split()) for r in group) if group else 'N/A'
    line = f'{name} | {len(group):,} ({share:.1%})'
    print(line)
    html += f'<h2>{line}</h2><i style="width:{share:.3%};background:{color}"></i><small>Median body length in words &nbsp; {words}</small>'
html += '<h2>Data quality</h2>'
for name,count in checks.items():
    print(name,count)
    html += f'<p><b>{count}</b> &nbsp; {name}</p>'
baseline = sum(r['spam']=='0' for r in rows)/n
html += f'<h2>Why accuracy alone misleads</h2>Calling every message non-spam would score {baseline:.1%} accuracy while catching zero spam. Measure spam recall and count legitimate messages flagged by mistake. Keep related messages together and use a shuffled, stratified split because the source groups rows by label.<br><br><small>Source · Apache SpamAssassin public corpus, 2003 archives. These labels describe spam status only.</small></html>'
out = root/'spam_report.html'
out.write_text(html,encoding='utf-8')
print('Report saved to',out)
