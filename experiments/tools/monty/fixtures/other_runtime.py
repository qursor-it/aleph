import re


def add(a, b):
    return int(re.sub(r"x", lambda match: "1", str(a))) + b
