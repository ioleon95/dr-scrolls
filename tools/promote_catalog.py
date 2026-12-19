"""One-time catalog replacement from inside the managed NAS container."""
import argparse
import hashlib
from http.client import HTTPConnection
import json
import os
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def request(method, body=None, etag=None):
    token = os.environ.get("AUTH_TOKEN", "").strip()
    if not token:
        raise SystemExit("The existing service authentication setting is required.")
    headers = {"X-Auth-Token": token}
    if etag:
        headers.update({"If-Match": etag, "Content-Type": "application/json"})
    conn = HTTPConnection("127.0.0.1", int(os.environ.get("PORT", "8088")), timeout=20)
    try:
        conn.request(method, "/api/verses", body=body, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise SystemExit(f"{method} returned HTTP {response.status}. Preserve the backup and review the current revision.")
        return response.read(), response.getheader("ETag")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("review", "apply"))
    parser.add_argument("catalog", type=Path)
    parser.add_argument("review_dir", type=Path, help="New private backup directory on persistent storage")
    args = parser.parse_args()
    candidate = args.catalog.read_bytes()
    new = json.loads(candidate)
    old_raw, revision = request("GET")
    if revision != '"' + digest(old_raw) + '"':
        raise SystemExit("The server did not provide a matching strong revision.")
    old = json.loads(old_raw)
    folder = args.review_dir
    plan_file = folder / "review.json"
    if args.operation == "review":
        folder.mkdir(mode=0o700, parents=True, exist_ok=False)
        with (folder / "previous-catalog.json").open("xb") as backup:
            backup.write(old_raw)
        left = {v["id"]: v for v in old["verses"]}
        right = {v["id"]: v for v in new["verses"]}
        report = {"previous_etag": revision, "candidate_sha256": digest(candidate),
                  "shared_only_ids": sorted(left.keys() - right.keys()), "new_ids": sorted(right.keys() - left.keys()),
                  "updated_fields": {k: sorted(f for f in left[k].keys() | right[k].keys()
                                               if f not in left[k] or f not in right[k] or left[k][f] != right[k][f])
                                     for k in sorted(left.keys() & right.keys()) if left[k] != right[k]},
                  "metadata_changed": old["_meta"] != new["_meta"]}
        with plan_file.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
        print(f"Backed up {len(left)} Verses. Reviewed {len(right)} candidate Verses. No catalog write.")
        return
    report = json.loads(plan_file.read_bytes())
    backup = (folder / "previous-catalog.json").read_bytes()
    if digest(candidate) != report["candidate_sha256"] or '"' + digest(backup) + '"' != report["previous_etag"]:
        raise SystemExit("Candidate or backup differs from the reviewed files.")
    if old == new:
        print("The shared catalog already matches the candidate.")
        return
    if revision != report["previous_etag"]:
        raise SystemExit("The shared revision changed after review. Prepare a fresh review.")
    request("PUT", candidate, revision)
    result, new_etag = request("GET")
    if json.loads(result) != new or new_etag != '"' + digest(result) + '"':
        raise SystemExit("Readback differs. Retain the backup and inspect the shared catalog.")
    print(f"Verified {len(new['verses'])} shared Verses and {len(new['_meta']['gods'])} Gods.")


if __name__ == "__main__":
    main()
