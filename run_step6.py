from src.assistant import Assistant

bot = Assistant()
while True:
    q = input("\nYou (Enter to exit): ").strip()
    if not q:
        break
    answer, hits, standalone = bot.ask(q)
    if standalone != q:
        print(f"(searching for: {standalone})")
    print("\n" + answer)
    print("\nSources:")
    for i, (s, c) in enumerate(hits, 1):
        print(f"  [{i}] {s:.2f} {c['title']}")