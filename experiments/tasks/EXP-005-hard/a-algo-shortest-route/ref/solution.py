import heapq
import sys

source, target = sys.argv[1], sys.argv[2]
adj = {}
with open("roads.txt") as f:
    for line in f.read().split("\n"):
        parts = line.split()
        if len(parts) != 3:
            continue
        a, b, w = parts[0], parts[1], int(parts[2])
        if a == b:
            continue
        for x, y in ((a, b), (b, a)):
            nbrs = adj.setdefault(x, {})
            nbrs[y] = min(w, nbrs.get(y, w))

if source == target:
    print(0)
    print(source)
    sys.exit(0)

# distances to the target, so the path can be chosen greedily from the source
dist = {target: 0}
heap = [(0, target)]
while heap:
    d, u = heapq.heappop(heap)
    if d > dist[u]:
        continue
    for v, w in adj.get(u, {}).items():
        if d + w < dist.get(v, d + w + 1):
            dist[v] = d + w
            heapq.heappush(heap, (d + w, v))

if source not in dist:
    print("unreachable")
    sys.exit(0)
path = [source]
cur = source
while cur != target:
    cur = min(v for v, w in adj[cur].items() if v in dist and w + dist[v] == dist[cur])
    path.append(cur)
print(dist[source])
print(" -> ".join(path))
