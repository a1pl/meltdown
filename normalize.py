#normalize fusion stuff
import sys
import patch


# extension names fusion messes with on save (seen: kcini turns into Ini)
EXT_CANON = {
    "kcini": "Ini", 
    # idk if theres anymore, i could prolly trim this off
}


def zero_event_idents(model):
    # force all event idents to 0 cuz thats what nebula does
    for frame in model.get("frames", []):
        for event in frame.get("events", []):
            if "identifier" in event:
                event["identifier"] = 0
    return model


def scrub_app_meta(model):
    # game identity + save-env paths are noise, blank out
    app = model.get("app", {})
    for key in ("name", "author", "copyright", "about"):
        if key in app:
            app[key] = 'meltdown'
    for key in ("editor_filename", "target_filename"):
        if key in app:
            app[key] = ""
    return model


def zero_build_meta(model):
    # build/version numbers bump on save, zero em
    for key in ("build", "product_version", "product_build"):
        if key in model:
            model[key] = 0
    return model


def canon_extensions(model):
    # normalize extension names to a canonical form
    for ext in model.get("extensions", []):
        ext["name"] = EXT_CANON.get(ext.get("name"), ext.get("name"))
    return model


FIXERS = [
    zero_event_idents,
    scrub_app_meta,
    zero_build_meta,
    canon_extensions,
]


def clean(model):
    # apply all fixers
    for fixer in FIXERS:
        model = fixer(model)
    return model


if __name__ == "__main__":
    _, in_path, out_path = sys.argv
    patch.save(clean(patch.load(in_path)), out_path)
    print(f"normalized {in_path} -> {out_path}")
