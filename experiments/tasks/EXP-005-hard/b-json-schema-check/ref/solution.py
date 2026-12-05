import json
import pathlib

def type_of(v):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"

errors = []

def check(schema, value, path):
    if type_of(value) != schema["type"]:
        errors.append(f"{path}: expected {schema['type']}")
        return
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                errors.append(f"{path}: missing {name}")
        if schema.get("closed") is True:
            for key in sorted(value):
                if key not in props:
                    errors.append(f"{path}: unexpected {key}")
        for key in sorted(value):
            if key in props:
                check(props[key], value[key], f"{path}.{key}")
        return
    if isinstance(value, (int, str, list)) and not isinstance(value, bool):
        size = value if isinstance(value, int) else len(value)
        if "min" in schema and size < schema["min"]:
            errors.append(f"{path}: below min {schema['min']}")
        if "max" in schema and size > schema["max"]:
            errors.append(f"{path}: above max {schema['max']}")
    if isinstance(value, str) and "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: not in enum")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            check(schema["items"], item, f"{path}[{i}]")

schema = json.loads(pathlib.Path("schema.json").read_text())
data = json.loads(pathlib.Path("data.json").read_text())
check(schema, data, "$")
for e in errors:
    print(e)
print(f"errors={len(errors)}")
