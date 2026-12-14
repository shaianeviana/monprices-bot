#!/usr/bin/env python3
"""Post post_latest.png + post_latest.txt to X (@MONprices) with an OAuth 2.0 user token. Python stdlib only.

Flow (docs.x.com):
  1. refresh the access token   POST https://api.x.com/2/oauth2/token   (Basic auth = client id:secret, grant_type=refresh_token)
  2. SAVE the NEW refresh token to the GitHub secret X_REFRESH_TOKEN  (refresh tokens are single use!)  <- before anything else
  3. upload the image           POST https://api.x.com/2/media/upload   (JSON: base64 media + media_category=tweet_image)
  4. create the post            POST https://api.x.com/2/tweets         (JSON: text + media.media_ids)
  5. save the state             python3 make_post.py --commit-meta      (last_posted.json; the workflow then commits it)

Usage:
  python3 post_to_x.py              # post the image/caption produced by make_post.py
  python3 post_to_x.py --keepalive  # only refresh + save the new refresh token (keeps the login alive)
  python3 post_to_x.py --dry-run    # check files/caption, no network

Environment (GitHub secrets): X_CLIENT_ID, X_CLIENT_SECRET, X_REFRESH_TOKEN, GH_PAT
(GH_PAT = fine-grained token with "Secrets" read/write on this repo; GITHUB_REPOSITORY is set by Actions).

Exit codes: 0 ok | 2 bad input/env | 3 GH_PAT cannot reach the secret (nothing was refreshed) | 4 X token refresh failed
            5 NEW refresh token could NOT be saved (re-run auth_once.py) | 6 upload failed | 7 post failed | 8 state not saved
"""
import argparse, base64, hashlib, json, os, re, socket, subprocess, sys, time
import urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN_URL = "https://api.x.com/2/oauth2/token"
MEDIA_URL = "https://api.x.com/2/media/upload"
POST_URL = "https://api.x.com/2/tweets"
SECRET_NAME = "X_REFRESH_TOKEN"
IMAGE = os.path.join(HERE, "post_latest.png")
CAPTION = os.path.join(HERE, "post_latest.txt")
META = os.path.join(HERE, "post_latest.meta.json")
MAX_META_AGE = 15 * 60          # refuse to post an image older than this (seconds)
TIMEOUT = 30


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class HttpError(Exception):
    """The server answered with an HTTP error status (definitive failure)."""
    def __init__(self, status, body):
        super().__init__("HTTP %s: %s" % (status, body[:500]))
        self.status, self.body = status, body


class Ambiguous(Exception):
    """Network error after sending: we do not know if the server processed the request."""


def log(*a):
    print(*a, flush=True)


def mask(value):
    """Ask GitHub Actions to hide a value in the logs."""
    if value and os.environ.get("GITHUB_ACTIONS"):
        print("::add-mask::" + value, flush=True)


def _request(method, url, headers, body=None):
    """One HTTP call. Returns parsed JSON. HttpError on HTTP status >= 400, Ambiguous on network failure."""
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, e.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as e:
        raise Ambiguous(repr(e))
    try:
        return json.loads(raw.decode("utf-8")) if raw else {}
    except ValueError:
        return {}


def _sleep(s):
    time.sleep(s)


# ---------------------------------------------------------------- GitHub secret
def _gh(args, pat, stdin=None):
    env = dict(os.environ, GH_TOKEN=pat)
    env.pop("GITHUB_TOKEN", None)
    return subprocess.run(["gh"] + args, input=stdin, text=True, capture_output=True, env=env, timeout=60)


def gh_preflight(repo, pat):
    """Make sure GH_PAT can reach the secret BEFORE we burn the refresh token."""
    try:
        p = _gh(["api", "repos/%s/actions/secrets/%s" % (repo, SECRET_NAME)], pat)
    except Exception as e:
        raise Fail(3, "gh failed to run: %r" % (e,))
    if p.returncode != 0:
        raise Fail(3, "GH_PAT cannot read the secret %s in %s (create the secret first and check the token permission 'Secrets'): %s"
                   % (SECRET_NAME, repo, (p.stderr or p.stdout).strip()[:300]))


def save_refresh_secret(new_token, repo, pat, tries=5):
    """gh secret set X_REFRESH_TOKEN (value on stdin, never on the command line). Retries; raises Fail(5)."""
    last = ""
    for i in range(tries):
        try:
            p = _gh(["secret", "set", SECRET_NAME, "--repo", repo], pat, stdin=new_token)
            if p.returncode == 0:
                return
            last = (p.stderr or p.stdout).strip()[:300]
        except Exception as e:
            last = repr(e)
        _sleep(2 * (i + 1))
    raise Fail(5, "the NEW refresh token could not be saved to the GitHub secret (%s). The old one is already invalid: "
                  "run auth_once.py again and update the secret %s by hand." % (last, SECRET_NAME))


# ---------------------------------------------------------------- X API
def refresh_access_token(client_id, client_secret, refresh_token, tries=3):
    basic = base64.b64encode(("%s:%s" % (client_id, client_secret)).encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": refresh_token})
    headers = {"Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"}
    last = None
    for i in range(tries):
        try:
            d = _request("POST", TOKEN_URL, headers, body.encode())
            if not d.get("access_token") or not d.get("refresh_token"):
                raise Fail(4, "X answered without access_token/refresh_token")
            return d
        except HttpError as e:
            last = e
            if e.status in (429, 500, 502, 503, 504) and i < tries - 1:
                _sleep(3 * (i + 1))
                continue
            raise Fail(4, "token refresh refused by X (%s). If it says invalid_grant, run auth_once.py again." % e)
        except Ambiguous as e:
            last = e
            if i < tries - 1:
                _sleep(3 * (i + 1))
                continue
    raise Fail(4, "token refresh failed: %s" % (last,))


def upload_image(access, path, tries=2):
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    body = json.dumps({"media": b64, "media_category": "tweet_image"}).encode()
    headers = {"Authorization": "Bearer " + access, "Content-Type": "application/json"}
    last = None
    for i in range(tries):
        try:
            d = _request("POST", MEDIA_URL, headers, body)
            mid = (d.get("data") or {}).get("id")
            if not mid:
                raise Fail(6, "media upload answered without data.id: %s" % json.dumps(d)[:300])
            return str(mid)
        except HttpError as e:
            last = e
            if e.status in (429, 500, 502, 503, 504) and i < tries - 1:
                _sleep(3)
                continue
            raise Fail(6, "media upload failed: %s" % e)
        except Ambiguous as e:       # no post exists yet, safe to retry
            last = e
            if i < tries - 1:
                _sleep(3)
                continue
    raise Fail(6, "media upload failed: %s" % (last,))


def create_post(access, text, media_id):
    """Returns (post_id or None). None = network failure after sending (unknown if it was created)."""
    body = json.dumps({"text": text, "media": {"media_ids": [media_id]}}).encode()
    headers = {"Authorization": "Bearer " + access, "Content-Type": "application/json"}
    try:
        d = _request("POST", POST_URL, headers, body)
    except HttpError as e:
        raise Fail(7, "post refused by X: %s" % e)
    except Ambiguous as e:
        log("WARNING: network error after sending the post (%s); assuming it may have been created." % e)
        return None
    pid = (d.get("data") or {}).get("id")
    if not pid:
        raise Fail(7, "post answered without data.id: %s" % json.dumps(d)[:300])
    return str(pid)


# ---------------------------------------------------------------- local checks
def load_post():
    """Read caption + image + meta and make sure they belong together and are fresh."""
    for p in (IMAGE, CAPTION, META):
        if not os.path.isfile(p):
            raise Fail(2, "missing %s (run make_post.py --auto first)" % os.path.basename(p))
    with open(CAPTION, encoding="utf-8") as f:
        caption = f.read().strip()
    with open(META, encoding="utf-8") as f:
        meta = json.load(f)
    with open(IMAGE, "rb") as f:
        img_bytes = f.read()
    sha = hashlib.sha256(img_bytes).hexdigest()
    if meta.get("image_sha256") != sha:
        raise Fail(2, "post_latest.png does not match post_latest.meta.json (stale image)")
    if meta.get("caption") != caption:
        raise Fail(2, "post_latest.txt does not match post_latest.meta.json (stale caption)")
    age = time.time() - meta.get("created_at", 0)
    if age > MAX_META_AGE:
        raise Fail(2, "image is %d s old; refusing to post stale data" % age)
    if not caption or len(caption) > 280:
        raise Fail(2, "caption empty or longer than 280 characters")
    if re.search(r"https?://|www\.|\.(com|net|org|io|xyz|app)\b", caption, re.I):
        raise Fail(2, "caption contains a link; X charges much more for posts with URLs - refusing")
    return caption


def need_env(*names):
    vals = {n: os.environ.get(n, "").strip() for n in names}
    missing = [n for n, v in vals.items() if not v]
    if missing:
        raise Fail(2, "missing environment values: " + ", ".join(missing))
    return vals


def refresh_and_save(env, repo):
    """Steps 1+2 shared by post and keepalive. Returns the access token."""
    gh_preflight(repo, env["GH_PAT"])
    log("refreshing X token ...")
    t = refresh_access_token(env["X_CLIENT_ID"], env["X_CLIENT_SECRET"], env["X_REFRESH_TOKEN"])
    mask(t["access_token"]); mask(t["refresh_token"])
    save_refresh_secret(t["refresh_token"], repo, env["GH_PAT"])
    log("new refresh token saved to the GitHub secret %s" % SECRET_NAME)
    return t["access_token"]


def commit_state():
    p = subprocess.run([sys.executable, os.path.join(HERE, "make_post.py"), "--commit-meta"], capture_output=True, text=True, cwd=HERE)
    if p.returncode != 0:
        raise Fail(8, "post is live but the state was NOT saved: " + (p.stderr or p.stdout).strip()[:300])
    log(p.stdout.strip())


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--keepalive", action="store_true", help="only refresh and save the new refresh token")
    ap.add_argument("--dry-run", action="store_true", help="check files and caption, no network")
    a = ap.parse_args(argv)
    try:
        if a.dry_run and not a.keepalive:
            caption = load_post()
            log("dry run ok. caption: %s" % caption)
            return 0
        env = need_env("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN", "GH_PAT")
        repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        if not repo:
            raise Fail(2, "GITHUB_REPOSITORY is not set (owner/repo)")
        if a.keepalive:
            refresh_and_save(env, repo)
            log("keepalive done")
            return 0
        caption = load_post()
        access = refresh_and_save(env, repo)          # new refresh token is stored BEFORE we post
        media_id = upload_image(access, IMAGE)
        log("image uploaded")
        pid = create_post(access, caption, media_id)
        if pid:
            log("posted: https://x.com/i/status/%s" % pid)
        commit_state()
        return 0
    except Fail as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return e.code


if __name__ == "__main__":
    sys.exit(main())
