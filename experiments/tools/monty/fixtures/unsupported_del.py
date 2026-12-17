def add(a, b):
    xs = [a, b]
    del xs[0]
    return xs[0] + b
