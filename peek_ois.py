"""Show how the grade table looks in the captured OIS pages."""
import sys, glob, re
sys.stdout.reconfigure(encoding="utf-8")
for f in sorted(glob.glob("data/raw/ois/*.txt")):
    lines = open(f, encoding="utf-8").read().splitlines()
    hits = [i for i, l in enumerate(lines) if re.search(r"1400002063|Occupational Safety|Ara S", l)]
    if not hits: continue
    print("=" * 70, "\n", f, f"({len(lines)} lines)")
    shown = set()
    for i in hits[:6]:
        for j in range(max(0, i - 3), min(len(lines), i + 8)):
            if j not in shown:
                shown.add(j); print(f"{j+1:4}| {lines[j][:140]}")
        print("  ...")