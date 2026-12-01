"""A small, stdlib-only JSON Schema validator.

Supports the subset used by schema/*.json: type, enum, const, properties, required,
additionalProperties (bool or schema), patternProperties, propertyNames, items,
minItems, maxItems, uniqueItems, minLength, maxLength, pattern, minimum, maximum,
$ref to "#/$defs/<name>", anyOf, oneOf. Unknown keywords raise, so the schema can't
silently use something this validator ignores. CI cross-checks it with the pinned
check-jsonschema tool.
"""
import json
import re

KNOWN = {"$schema", "$id", "$defs", "$comment", "title", "description", "examples", "default",
         "type", "enum", "const", "properties", "required", "additionalProperties",
         "patternProperties", "propertyNames", "items", "minItems", "maxItems", "uniqueItems",
         "minLength", "maxLength", "pattern", "minimum", "maximum", "$ref", "anyOf", "oneOf"}

TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def validate(value, schema, root=None, path="$"):
    """Return a list of error strings (empty = valid)."""
    root = root if root is not None else schema
    errors = []
    if schema is True:
        return errors
    if schema is False:
        return [f"{path}: not allowed"]
    unknown = set(schema) - KNOWN
    if unknown:
        raise ValueError(f"schema at {path} uses unsupported keywords {sorted(unknown)}")

    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            raise ValueError(f"unsupported $ref {ref}")
        errors += validate(value, root["$defs"][ref.split("/")[-1]], root, path)

    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(TYPES[x](value) for x in types):
            return errors + [f"{path}: expected {'/'.join(types)}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected {schema['const']!r}")
    for key in ("anyOf", "oneOf"):
        if key in schema:
            ok = sum(1 for s in schema[key] if not validate(value, s, root, path))
            if (key == "anyOf" and ok == 0) or (key == "oneOf" and ok != 1):
                errors.append(f"{path}: matched {ok} of {key}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value[:80]!r} does not match {schema['pattern']}")
    if TYPES["number"](value):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above {schema['maximum']}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if schema.get("uniqueItems"):
            seen = [json.dumps(v, sort_keys=True) for v in value]
            if len(seen) != len(set(seen)):
                errors.append(f"{path}: items not unique")
        if "items" in schema:
            for i, v in enumerate(value):
                errors += validate(v, schema["items"], root, f"{path}[{i}]")
    if isinstance(value, dict):
        for k in schema.get("required", []):
            if k not in value:
                errors.append(f"{path}: missing {k}")
        props = schema.get("properties", {})
        pprops = schema.get("patternProperties", {})
        for k, v in value.items():
            if "propertyNames" in schema:
                errors += validate(k, schema["propertyNames"], root, f"{path}.<key {k}>")
            matched = False
            if k in props:
                matched = True
                errors += validate(v, props[k], root, f"{path}.{k}")
            for pat, sub in pprops.items():
                if re.search(pat, k):
                    matched = True
                    errors += validate(v, sub, root, f"{path}.{k}")
            if not matched and "additionalProperties" in schema:
                errors += validate(v, schema["additionalProperties"], root, f"{path}.{k}")
    return errors
