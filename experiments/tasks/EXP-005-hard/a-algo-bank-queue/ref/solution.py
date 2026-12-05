import sys

k = int(sys.argv[1])
customers = []
with open("customers.txt") as f:
    for line in f.read().split("\n"):
        if line.strip():
            name, arrival, service, patience = line.split()
            customers.append((name, int(arrival), int(service), int(patience)))
customers.sort(key=lambda c: c[1])  # stable: equal arrivals keep file order

free_at = [0] * k
waits = []
left = 0
for name, arrival, service, patience in customers:
    start = max(arrival, min(free_at))
    if start - arrival > patience:
        left += 1
        print(f"{name} left at {arrival + patience}")
        continue
    teller = next(t for t in range(k) if free_at[t] <= start)
    free_at[teller] = start + service
    waits.append(start - arrival)
    print(f"{name} teller {teller + 1} start {start} end {start + service} wait {start - arrival}")

served = len(waits)
avg = sum(waits) // served if served else 0
print(f"served {served} left {left} maxwait {max(waits, default=0)} avgwait {avg}")
