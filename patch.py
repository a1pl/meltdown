import json, sys

def render(event, first_only: bool = False) -> str:
    # render conditions/actions as readable string
    lines = [
        ("NOT " if condition.get("negated") else "") + condition.get("text", "")
        for condition in event.get("conditions", [])
    ]
    lines = [f"IF {line}" for line in lines]
    lines += ["THEN " + action.get("text", "") for action in event.get("actions", [])]

    if first_only:
        return lines[0] if lines else ""
    return "\n".join(lines)


def flatten(model):
    # convert model into a flat dict of items keyed by ident
    items = {}

    for collection in ("objects", "global_values", "global_strings"):
        for item in model.get(collection, []):
            key = f"{collection}/{item['name']}"
            items[key] = {"_key": key, "_collection": collection, **item}

    for frame in model.get("frames", []):
        key = f"frame/{frame['name']}"
        items[key] = {
            "_key": key,
            "_collection": "frame",
            **{name: value for name, value in frame.items() if name != "events"},
        }

        for event in frame.get("events", []):
            key = f"event/{frame['name']}/{render(event, first_only=True)}"
            items[key] = {
                "_key": key,
                "_collection": "event",
                "_frame": frame["name"],
                "event": event,
            }

    return items


def without_internal(item):
    # return item's public fields
    # _ as prefix is an internal field
    return {name: value for name, value in item.items() if not name.startswith("_")}


def unflatten(items):
    model = {"objects": [], "global_values": [], "global_strings": [], "frames": []}

    # a frame can be introduced by its own item/ one of its events, so we accumulate frames by names and merge as we go
    frames_by_name = {}

    for item in items.values():
        collection = item["_collection"]

        if collection == "event":
            frame = frames_by_name.setdefault(item["_frame"], {"name": item["_frame"]})
            frame.setdefault("events", []).append(item["event"])

        elif collection == "frame":
            body = without_internal(item)
            frames_by_name.setdefault(body["name"], {}).update(body)

        else:
            model[collection].append(without_internal(item))

    for frame in frames_by_name.values():
        frame.setdefault("events", [])

    model["frames"] = list(frames_by_name.values())
    return model


def diff(original, modified):
    # computes patch that turn original into modified
    # returns patch
    original_items = flatten(original)
    modified_items = flatten(modified)

    return {
        "up": [
            item
            for key, item in modified_items.items()
            if original_items.get(key) != item
        ],
        "rem": [key for key in original_items if key not in modified_items],
    }


class Conflict(Exception):
    # exception when patch conflict
    pass


def apply(base_model, patches, prefer=None):
    # applies patches to base model
    items = flatten(base_model)
    origin_patch_index = {}

    for patch_index, patch in enumerate(patches):
        for key in patch.get("rem", []):
            items.pop(key, None)

        for incoming in patch.get("up", []):
            key = incoming["_key"]

            conflict = key in origin_patch_index and items.get(key) != incoming
            if conflict:
                if prefer == "first":
                    incoming = items[key]
                elif prefer != "last":
                    raise Conflict(key)

            items[key] = incoming
            origin_patch_index[key] = patch_index

    return unflatten(items)


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def save(obj: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        json.dump(obj, file, indent=2, ensure_ascii=False)
        file.write("\n")


if __name__ == "__main__":
    print("meltdown v0.0.1\n\n")
    command, *args = sys.argv[1:]

    if command == "diff":
        original, modified, out = args
        result = diff(load(original), load(modified))
        print(f"{len(result['up'])} up(s), {len(result['rem'])} rem(s)")

    elif command == "apply":
        base, *rest = args
        # optional trailing first/last selects conflict superiority
        prefer = rest.pop() if rest and rest[-1] in ("first", "last") else None
        *patch_paths, out = rest
        result = apply(load(base), [load(p) for p in patch_paths], prefer=prefer)

    else:
        sys.exit(f"unknown command: {command!r}, expected 'diff' or 'apply'")

    save(result, out)
    print(f"wrote {out}")
