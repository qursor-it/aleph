import pathlib
import sys

def parse(text):
    records, record, field = [], [], []
    i, n = 0, len(text)
    if n == 0:
        return records
    while True:
        if i < n and text[i] == '"':
            i += 1
            while True:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        field.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                field.append(text[i])
                i += 1
        else:
            while i < n and text[i] not in ",\n":
                field.append(text[i])
                i += 1
        record.append("".join(field))
        field = []
        if i < n and text[i] == ",":
            i += 1
            continue
        records.append(record)
        record = []
        if i < n:
            i += 1  # the LF
        if i >= n:
            return records

def escape(v):
    return v.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")

wanted = sys.argv[1].split(",")
records = parse(pathlib.Path("input.csv").read_text())
if not records or any(w not in records[0] for w in wanted):
    sys.exit(1)
header = records[0]
idx = [header.index(w) for w in wanted]
out, skipped = [], 0
for rec in records[1:]:
    if len(rec) != len(header):
        skipped += 1
        continue
    out.append("\t".join(escape(rec[i]) for i in idx) + "\n")
pathlib.Path("out.tsv").write_text("".join(out))
print(f"kept={len(out)} skipped={skipped}")
