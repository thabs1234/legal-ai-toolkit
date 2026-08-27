#!/usr/bin/env python3
"""
legal-ai-toolkit  --  free-only AI-for-lawyers toolkit for THABANG LEHAU (freelance, Johannesburg)
Maps the 10 paid "AI tools for lawyers" capabilities to keyless/offline methods.
No paid SaaS, no API keys, no external LLM calls. The reasoning layer is your own
Hermes agent session; this CLI is the offline plumbing (SAFLII fetch, docx drafting,
summarising, WhatsApp staging).

Subcommands:
  summarise <file.txt|.docx>      extractive summary (offline, stdlib only)
  research  <case name|SAFLII url> SA case-law lookup via SAFLII (+ Wikipedia extlink finder)
  draft     <engagement|agreement|status> <Client>   generate a .docx from a template
  stage     <client_phone> <message...>              stage a WhatsApp draft to the outbox queue

All files land under ./output/ and ./queue/. Nothing is auto-sent (WhatsApp stays GATED).
"""
import sys, os, re, gzip, io, time, http.cookiejar, urllib.request, urllib.parse, json, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
QUEUE = os.path.join(HERE, "queue")
os.makedirs(OUT, exist_ok=True)
os.makedirs(QUEUE, exist_ok=True)

UA = "Mozilla/5.0 (Windows NT 10.0; Win64) Chrome/120 Safari/537.36"

# ---------------- shared HTTP w/ SAFLII retry (Cloudflare 403 is intermittent) ----------------
def saflii_get(url, tries=4):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            r = op.open(req, timeout=30)
            data = r.read()
            if "gzip" in r.headers.get("Content-Encoding", ""):
                data = gzip.GzipFile(fileobj=io.BytesIO(data)).read()
            html = data.decode("utf-8", "ignore")
            if "Just a moment" not in html and len(html) > 3000:
                return html
            last = "blocked-page"
        except Exception as e:
            last = repr(e)
        time.sleep(2)
    return None

# ---------------- docx read ----------------
def read_docx(path):
    import docx
    d = docx.Document(path)
    return "\n".join(p.text for p in d.paragraphs if p.text.strip())

# ---------------- offline extractive summariser ----------------
STOP = set("the a an and or of to in on for with as is are be by from this that it its at we our "
           "will can may not no their his her your you which who what when where why how".split())
KEYWORDS = ["legal","client","south african","act","court","law","contract","agreement","case",
            "citation","right","constitutional","conclude","held","declared","invalid","unconstitutional",
            "matter","party","claim","evidence","dismiss","appeal","judgment","order","terms","liability",
            "breach","obligation","payment","fee","engage","confidential"]

def sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if len(p.strip()) > 25]

def summarise_text(text, n=3):
    sents = sentences(text)
    if not sents:
        return "(no sentences long enough to summarise)"
    scored = []
    for s in sents:
        low = s.lower()
        kw = sum(1 for k in KEYWORDS if k in low)
        # also count distinctive token overlap (non-stopword rare words)
        toks = [w for w in re.findall(r"[a-z]{4,}", low) if w not in STOP]
        distinct = len(set(toks))
        score = kw * 2 + min(distinct, 12) * 0.5 + min(len(s), 300) * 0.002
        scored.append((score, s))
    scored.sort(reverse=True)
    top = [s for _, s in scored[:n]]
    return " ".join(top)

# ---------------- SAFLII research ----------------
def wikipedia_saflii_url(case_name):
    q = urllib.parse.quote(case_name)
    api = f"https://en.wikipedia.org/w/api.php?action=query&prop=extlinks&titles={q}&format=json&ellimit=50"
    try:
        req = urllib.request.Request(api, headers={"User-Agent": UA})
        raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
        data = json.loads(raw)
        links = []
        pages = data.get("query", {}).get("pages", {})
        for p in pages.values():
            for e in p.get("extlinks", []):
                u = e.get("*", "")
                if "saflii.org" in u and "/za/cases/" in u and u.endswith(".html"):
                    links.append(u)
        return links[0] if links else None
    except Exception as e:
        return None

RATIO_HINTS = re.compile(r"ratio|held|declared|invalid|unconstitutional|developed the common law|"
                         r"fair trial|right to life|dignity|order|dismiss|appeal|liable|breach", re.I)

def research(case):
    url = None
    if "saflii.org" in case:
        url = case
    else:
        print(f"[research] looking up '{case}' via Wikipedia external links...")
        url = wikipedia_saflii_url(case)
        if url:
            print(f"[research] found SAFLII url: {url}")
        else:
            print("[research] no SAFLII url auto-found. Try a direct SAFLII url, e.g. "
                  "https://www.saflii.org/za/cases/ZACC/2007/9.html")
            return
    html = saflii_get(url)
    if not html:
        print("[research] SAFLII fetch failed after retries (Cloudflare blocked). Try again later "
              "or open the URL manually.")
        return
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = re.sub(r"&[a-z]+;", " ", txt)
    txt = re.sub(r"\s+", " ", txt)
    ratio_sents = [s for s in sentences(txt) if RATIO_HINTS.search(s)]
    summary = " ".join(ratio_sents[:4]) if ratio_sents else summarise_text(txt, 4)
    fn = re.sub(r"[^a-z0-9]+", "_", case.lower())[:50] + "_saflii.md"
    out = os.path.join(OUT, fn)
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# SAFLII Research: {case}\n\n")
        f.write(f"Source: {url}\n\n")
        f.write(f"Jurisdiction: South Africa (SAFLII primary source)\n\n")
        f.write("## Holding / ratio (extractive, unverified — confirm against the full judgment)\n\n")
        f.write(summary + "\n\n")
        f.write("---\n*Educational/study aid only. NOT formal legal advice. Verify all citations "
                "against the primary SAFLII source before use.*\n")
    print(f"[research] saved -> {out}")
    print("\nHOLDING EXTRACT:\n" + summary)

# ---------------- docx drafting ----------------
TEMPLATES = {
    "engagement": (
        "ENGAGEMENT LETTER\n\n"
        "Date: {{DATE}}\nClient: {{CLIENT}}\nMatter: {{MATTER}}\n\n"
        "1. We confirm our retainer to assist you with the above matter on a freelance basis. "
        "I am an independent freelancer and not a law firm.\n"
        "2. Scope: {{SCOPE}}\n"
        "3. Fee: {{FEE}}. Invoices are payable within 7 days. \n"
        "4. Confidentiality: all information shared is kept confidential.\n"
        "5. You may terminate this engagement at any time in writing.\n\n"
        "Kind regards,\nThabang Lehau\nFreelance Legal Services | Johannesburg\nWhatsApp: [REDACTED]\n"
    ),
    "agreement": (
        "SERVICE AGREEMENT\n\n"
        "Date: {{DATE}}\nParties: {{CLIENT}} and Thabang Lehau (freelance)\nMatter: {{MATTER}}\n\n"
        "1. Term: this agreement commences on {{DATE}}.\n"
        "2. Services: {{SCOPE}}\n"
        "3. Consideration: {{FEE}}.\n"
        "4. Each party remains independent.\n"
        "5. Governing law: South Africa.\n\n"
        "Signed,\n____________________     ____________________\n{{CLIENT}}            Thabang Lehau\n"
    ),
    "status": (
        "MATTER STATUS REPORT\n\n"
        "Date: {{DATE}}\nClient: {{CLIENT}}\nMatter: {{MATTER}}\n\n"
        "Progress: {{SCOPE}}\nNext step: {{FEE}}\n\n"
        "Prepared by Thabang Lehau (freelance), Johannesburg.\n"
    ),
}

def draft(kind, client):
    if kind not in TEMPLATES:
        print(f"[draft] unknown type '{kind}'. Use one of: {', '.join(TEMPLATES)}")
        return
    today = datetime.date.today().isoformat()
    body = TEMPLATES[kind]
    body = (body.replace("{{DATE}}", today).replace("{{CLIENT}}", client)
                 .replace("{{MATTER}}", "{{MATTER}}").replace("{{SCOPE}}", "{{SCOPE}}")
                 .replace("{{FEE}}", "{{FEE}}"))
    import docx
    d = docx.Document()
    for line in body.split("\n"):
        d.add_paragraph(line)
    fn = f"draft_{kind}_{re.sub(r'[^a-z0-9]+','_',client.lower())[:40]}.docx"
    path = os.path.join(OUT, fn)
    d.save(path)
    print(f"[draft] saved -> {path}\nFill the {{MATTER}}, {{SCOPE}}, {{FEE}} placeholders, then send.")

# ---------------- WhatsApp staging (GATED, never auto-send) ----------------
def stage(phone, message):
    path = os.path.join(QUEUE, "whatsapp_outbox.txt")
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] TO:{phone} STATUS:STAGED_NOT_SENT\n{message}\n{'='*40}\n")
    print(f"[stage] draft appended to {path}\nGATED: not sent. Verify the business WhatsApp "
          f"gateway is connected, then send manually or via the publisher outbound lane.")

# ---------------- CLI ----------------
def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "summarise":
        if len(sys.argv) < 3:
            print("usage: legalkit.py summarise <file.txt|.docx>"); return
        p = sys.argv[2]
        text = read_docx(p) if p.endswith(".docx") else open(p, encoding="utf-8").read()
        out = summarise_text(text, 3)
        dest = os.path.join(OUT, "summary_" + os.path.splitext(os.path.basename(p))[0] + ".txt")
        open(dest, "w", encoding="utf-8").write(out)
        print(f"[summarise] -> {dest}\n\n{out}")
    elif cmd == "research":
        if len(sys.argv) < 3:
            print("usage: legalkit.py research <case name|SAFLII url>"); return
        research(" ".join(sys.argv[2:]))
    elif cmd == "draft":
        if len(sys.argv) < 4:
            print("usage: legalkit.py draft <engagement|agreement|status> <Client>"); return
        draft(sys.argv[2], " ".join(sys.argv[3:]))
    elif cmd == "stage":
        if len(sys.argv) < 4:
            print("usage: legalkit.py stage <client_phone> <message...>"); return
        stage(sys.argv[2], " ".join(sys.argv[3:]))
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
