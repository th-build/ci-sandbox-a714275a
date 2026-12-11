import base64, hashlib, json, os, sys, urllib.request, urllib.error, urllib.parse
def scp(t):
    p = t.split(".")[1]; return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))["scp"]
def ids(t):
    for s in scp(t).split(" "):
        q = s.split(":")
        if q[0] == "Actions.Results": return q[1], q[2]
    raise SystemExit("no Actions.Results scope")
def twirp(base, tok, method, body):
    req = urllib.request.Request(base.rstrip("/") + "/twirp/github.actions.results.api.v1.ArtifactService/" + method,
        data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r: return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.stderr.write("%s HTTP %s: %s\n" % (method, e.code, e.read().decode("utf-8", "replace")[:300])); raise
def main():
    name, zpath = sys.argv[1], sys.argv[2]
    tok = os.environ["ACTIONS_RUNTIME_TOKEN"]; base = os.environ["ACTIONS_RESULTS_URL"]
    wr, wj = ids(tok); data = open(zpath, "rb").read()
    cr = twirp(base, tok, "CreateArtifact", {"workflowRunBackendId": wr, "workflowJobRunBackendId": wj, "name": name, "version": 4})
    up = cr.get("signedUploadUrl") or cr.get("signed_upload_url")
    if not up: raise SystemExit("no upload url: %r" % cr)
    bid = base64.b64encode(b"block0000").decode()
    urllib.request.urlopen(urllib.request.Request(up + "&comp=block&blockid=" + urllib.parse.quote(bid),
        data=data, method="PUT", headers={"x-ms-blob-type": "BlockBlob", "Content-Length": str(len(data))})).read()
    commit = '<?xml version="1.0" encoding="utf-8"?><BlockList><Latest>%s</Latest></BlockList>' % bid
    urllib.request.urlopen(urllib.request.Request(up + "&comp=blocklist", data=commit.encode(), method="PUT",
        headers={"Content-Type": "application/xml"})).read()
    h = hashlib.sha256(data).hexdigest()
    fr = twirp(base, tok, "FinalizeArtifact", {"workflowRunBackendId": wr, "workflowJobRunBackendId": wj,
        "name": name, "size": str(len(data)), "hash": "sha256:" + h})
    if not fr.get("ok"): raise SystemExit("FinalizeArtifact not ok: %r" % fr)
    print("uploaded %s (%d bytes) through the results API" % (name, len(data)))
if __name__ == "__main__": main()
