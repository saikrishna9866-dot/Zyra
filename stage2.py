"""ZYRA dataset preparation. Run with public or personal."""
import csv, re, sys, tarfile, shutil
from pathlib import Path
from email import policy, message_from_bytes
from urllib.request import urlopen
from html.parser import HTMLParser
from collections import Counter
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent / "datasets"
base = "https://spamassassin.apache.org/old/publiccorpus/20030228_"
fields = "thread_id subject body topic important urgent risk_review split".split()

class Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hide = False
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style"): self.hide = True
    def handle_endtag(self, tag):
        if tag in ("script","style"): self.hide = False
    def handle_data(self, data):
        if not self.hide: self.parts.append(data)

def clean(s):
    s = " ".join(s.split())
    s = re.sub(r"(?i)(?:https?://|www\.)\S+", "[link]", s)
    s = re.sub(r"\S+@\S+", "[email]", s)
    return "'" + s if s.startswith(("=", "+", "-", "@")) else s

def parse(raw):
    msg = message_from_bytes(raw, policy=policy.default)
    part = msg.get_body(preferencelist=("plain","html"))
    if not part: return "", ""
    data = part.get_payload(decode=True) or b""
    try: body = data.decode(part.get_content_charset() or "utf-8","replace")
    except LookupError: body = data.decode("utf-8","replace")
    if part.get_content_type()=="text/html":
        parser = Text()
        parser.feed(body)
        body = " ".join(parser.parts)
    return clean(str(msg.get("Subject","")))[:500], clean(body)[:12000]

def public():
    seen = set()
    stats = Counter()
    rows = []
    with TemporaryDirectory() as folder:
        for label in ("spam","easy_ham"):
            path = Path(folder)/(label+".tar.bz2")
            print("Downloading",label)
            with urlopen(base+path.name,timeout=60) as response, path.open("wb") as target:
                shutil.copyfileobj(response,target)
            with tarfile.open(path,"r:bz2") as archive:
                for entry in archive:
                    if not entry.isfile() or not re.match(r"^\d+\.",Path(entry.name).name): continue
                    if entry.size>2000000:
                        stats["oversize"]+=1
                        continue
                    try: subject, body = parse(archive.extractfile(entry).read())
                    except Exception:
                        stats["parse errors"]+=1
                        continue
                    key = (subject+" "+body).strip().casefold()
                    if not key or key in seen:
                        stats["empty or duplicate"]+=1
                        continue
                    seen.add(key)
                    spam = int(label=="spam")
                    rows.append([subject,body,spam])
                    stats["spam" if spam else "nonspam"]+=1
    if not stats["spam"] or not stats["nonspam"]: raise SystemExit("Incomplete download")
    out = root/"public_spam.csv"
    with out.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f)
        w.writerow(["subject","body","spam"])
        w.writerows(rows)
    print(dict(stats))
    print(len(rows),"messages saved to",out)
    print("Historical spam study only. Keep separate from personal.csv.")

def ask(prompt, options=None):
    while True:
        value=input(prompt+" ").strip()
        if value and (options is None or value in options): return value
        print("Enter",options or "a nonempty value")

def personal():
    path=root/"personal.csv"
    rows=[]
    if path.exists():
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            if reader.fieldnames!=fields: raise SystemExit("Check personal.csv header.")
            rows=list(reader)
    print("Use redacted text only. Blank subject ends the session.")
    while True:
        print("Saved:",len(rows),dict(Counter((r["split"],r["important"]) for r in rows)))
        subject=clean(input("Subject: "))
        if not subject: break
        body=clean(input("Short body, one line: "))
        if any((subject+" "+body).strip().casefold()==(r["subject"]+" "+r["body"]).strip().casefold() for r in rows):
            print("Duplicate skipped")
            continue
        thread=clean(ask("Conversation code (reuse for replies, e.g. t01):"))
        topic=clean(ask("Topic (work, finance, personal, promotion, etc.):"))
        imp=ask("Would missing this matter? 1 yes / 0 no:",("1","0"))
        urgent=ask("Needs attention within 24 hours? 1/0:",("1","0")) if imp=="1" else "0"
        risk=ask("Needs independent verification? 1/0:",("1","0"))
        split=next((r["split"] for r in rows if r["thread_id"]==thread),None)
        if not split: split=ask("Split (train, validation, test):",("train","validation","test"))
        row=dict(zip(fields,[thread,subject,body,topic,imp,urgent,risk,split]))
        with path.open("a",encoding="utf-8",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=fields)
            if not f.tell(): writer.writeheader()
            writer.writerow(row)
        rows.append(row)

if __name__=="__main__":
    root.mkdir(exist_ok=True)
    if sys.argv[1:]==["personal"]: personal()
    elif sys.argv[1:]==["public"]:
        if (root/"public_spam.csv").exists(): raise SystemExit("public_spam.csv already exists. Kept unchanged.")
        public()
    else: print("Run python stage2.py public or python stage2.py personal")
