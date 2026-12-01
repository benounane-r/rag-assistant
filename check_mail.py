from src.loaders.mail import load_mail

docs = load_mail("data/raw/mail")
print(len(docs), "emails")
for d in sorted(docs, key=lambda d: d.date or "")[-5:]:
    print(d.date, "|", (d.author or "")[:30], "|", d.title[:50])