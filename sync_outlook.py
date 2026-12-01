"""Read mail straight from the classic Outlook desktop app (Windows) and
append new messages to data/raw/mail/outlook.jsonl. Safe to re-run: only
messages not seen before are added, so it doubles as an incremental sync."""
import json
import re
from pathlib import Path

import win32com.client   # pip install pywin32

OUT = Path("data/raw/mail/outlook.jsonl")
LIMIT = 300                                   # newest messages per folder
FOLDERS = {"Inbox": (6, "[ReceivedTime]"), "Sent": (5, "[SentOn]")}

# cut quoted reply history ("-----Original Message-----", "From: ... Sent: ...")
QUOTED = re.compile(
    r"\n(?:-{2,}\s*Original Message\s*-{2,}"
    r"|(?:From|Kimden):[^\n]*\n(?:Sent|Gönderilen):)", re.I)


def sender_address(item):
    try:
        if item.SenderEmailType == "EX":
            user = item.Sender.GetExchangeUser()
            if user:
                return user.PrimarySmtpAddress
    except Exception:
        pass
    return item.SenderEmailAddress or item.SenderName or ""


def iso(value):
    try:
        return value.isoformat()
    except Exception:
        return str(value)


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if OUT.exists():
        for line in OUT.read_text(encoding="utf-8").splitlines():
            if line.strip():
                seen.add(json.loads(line)["id"])

    ns = win32com.client.Dispatch("Outlook.Application").GetNamespace("MAPI")
    added = 0
    with OUT.open("a", encoding="utf-8") as f:
        for name, (folder_id, sort_field) in FOLDERS.items():
            items = ns.GetDefaultFolder(folder_id).Items
            items.Sort(sort_field, True)              # newest first
            for n, item in enumerate(items):
                if n >= LIMIT:
                    break
                try:
                    if item.Class != 43 or item.EntryID in seen:   # 43 = mail
                        continue
                    when = item.ReceivedTime if name == "Inbox" else item.SentOn
                    body = QUOTED.split("\n" + (item.Body or ""))[0].strip()[:8000]
                    rec = {
                        "id": item.EntryID,
                        "folder": name,
                        "subject": item.Subject or "(no subject)",
                        "from": sender_address(item),
                        "from_name": item.SenderName or "",
                        "to": item.To or "",
                        "date": iso(when),
                        "body": body,
                        "attachments": [a.FileName for a in item.Attachments],
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    seen.add(item.EntryID)
                    added += 1
                except Exception as e:
                    print("skip one message:", e)
    print(f"{added} new messages added -> {OUT}")


if __name__ == "__main__":
    main()