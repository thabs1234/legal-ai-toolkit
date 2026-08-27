# legal-ai-toolkit (free-only, for Thabang Lehau — freelance legal, Johannesburg)

You pasted ClickUp's "10 Best AI Tools for Lawyers" (2026). Per the FREE-ONLY mandate we
don't buy any of them. This toolkit replicates the *capabilities* with keyless / offline
methods. The reasoning layer is your Hermes agent session (already paid for) — these scripts
are the offline plumbing.

## The 10 paid tools -> free-only method here
| # | Paid tool (capability) | Free-only method in this toolkit |
|---|------------------------|----------------------------------|
| 1 | ClickUp — legal project mgmt / drafting / summaries | Local task files + `legalkit.py draft` (docx) + `summarise` |
| 2 | Lawgeex — contract review | `summarise` on the contract + manual redline (offline extractive) |
| 3 | Harvey — review legal documents | `summarise` + `research` (SAFLII) — no LLM API needed |
| 4 | Detangle.ai — summarise legal text | `legalkit.py summarise <file>` (offline, stdlib) |
| 5 | Ansarada — procurement mgmt | Local matter folders + `stage` for client comms |
| 6 | Lex Machina — find case law | `legalkit.py research <case>` -> SAFLII primary source |
| 7 | Ivo — MS Word users | `draft` generates real .docx you edit in Word |
| 8 | AI Lawyer — study aid | `research`/`summarise` + SAFLII (study use; NOT advice) |
| 9 | PatentPal — legal drafting | `draft` templates (engagement/agreement/status) |
| 10 | Humata — legal research | `research` via SAFLII (free, keyless) |

## Install
```
python -m pip install python-docx
```
(python-docx is a free library, not a service. Everything else is stdlib.)

## Usage
```
python legalkit.py summarise path/to/doc.txt        # -> output/summary_*.txt
python legalkit.py research "S v Masiya"            # SAFLII case-law lookup
python legalkit.py research https://www.saflii.org/za/cases/ZACC/2007/9.html
python legalkit.py draft engagement "John Doe"      # -> output/draft_engagement_*.docx
python legalkit.py stage 27831234567 "Hi, your matter update..."  # -> queue/whatsapp_outbox.txt
```

## Honest limits
- No paid LLM API: "AI" = offline extractive summarisation + your own agent session for reasoning.
- SAFLII is reachable but Cloudflare intermittently 403s; the fetch retries automatically.
- WhatsApp drafts are STAGED only (GATED) — they are never auto-sent. Verify the business
  WhatsApp gateway is connected before sending.
- Output is educational/study aid, NOT formal legal advice. Verify all citations.
