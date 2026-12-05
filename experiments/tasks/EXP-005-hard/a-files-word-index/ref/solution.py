import re

with open("stop.txt") as f:
    stop = {w.strip(" \t").lower() for w in f.read().split("\n")}

with open("book.txt") as f:
    lines = f.read().split("\n")

where = {}
total = {}
for no, line in enumerate(lines, 1):
    for word in re.findall(r"[A-Za-z]+", line):
        word = word.lower()
        if len(word) < 3 or word in stop:
            continue
        total[word] = total.get(word, 0) + 1
        nums = where.setdefault(word, [])
        if not nums or nums[-1] != no:
            nums.append(no)


def ranges(nums):
    parts = []
    start = prev = nums[0]
    for x in nums[1:] + [None]:
        if x is not None and x == prev + 1:
            prev = x
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        if x is not None:
            start = prev = x
    return ", ".join(parts)


with open("index.txt", "w") as f:
    for word in sorted(where):
        f.write(f"{word}: {ranges(where[word])}\n")
print(f"distinct {len(where)}")
if total:
    word, count = min(total.items(), key=lambda kv: (-kv[1], kv[0]))
    print(f"most {word} {count}")
else:
    print("most - 0")
