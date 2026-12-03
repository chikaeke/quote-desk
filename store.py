"""Where profiles and saved documents live. LocalStore keeps JSON files; a Supabase store can follow the same shape."""
import json
import os
import time

from .model import new_profile, profile_from_json, profile_to_json


class LocalStore:
    def __init__(self, root):
        self.root = root
        os.makedirs(os.path.join(root, "docs"), exist_ok=True)

    @property
    def _profile_path(self):
        return os.path.join(self.root, "profile.json")

    def has_profile(self):
        return os.path.exists(self._profile_path)

    def load_profile(self):
        if not self.has_profile():
            return new_profile()
        with open(self._profile_path) as f:
            return profile_from_json(json.load(f))

    def save_profile(self, p):
        with open(self._profile_path, "w") as f:
            json.dump(profile_to_json(p), f)

    def save_doc(self, doc):
        name = f"{doc['kind']}-{int(time.time())}.json"
        with open(os.path.join(self.root, "docs", name), "w") as f:
            json.dump(doc, f)
        return name

    def list_docs(self):
        folder = os.path.join(self.root, "docs")
        out = []
        for n in sorted(os.listdir(folder), reverse=True):
            with open(os.path.join(folder, n)) as f:
                d = json.load(f)
            out.append((n, d))
        return out


class MemoryStore:
    """Per-visitor store for the hosted demo: lives in the browser session, so nothing is shared between visitors."""

    def __init__(self, bag):
        self.bag = bag
        bag.setdefault("profile", None)
        bag.setdefault("docs", [])

    def has_profile(self):
        return self.bag["profile"] is not None

    def load_profile(self):
        return profile_from_json(profile_to_json(self.bag["profile"])) if self.bag["profile"] else new_profile()

    def save_profile(self, p):
        self.bag["profile"] = profile_from_json(profile_to_json(p))

    def save_doc(self, doc):
        import copy
        self.bag["docs"].insert(0, (f"{doc['kind']}-{len(self.bag['docs'])}", copy.deepcopy(doc)))

    def list_docs(self):
        return list(self.bag["docs"])
