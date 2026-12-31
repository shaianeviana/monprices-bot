#!/usr/bin/env python3
"""Post especial avulso de Ano Novo. Usa o mesmo login do X; nao altera last_posted.json."""
import argparse, json, os, subprocess, sys
from PIL import Image
import post_to_x as px

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGE = os.path.join(HERE, "especial", "anonovo.png")
CAPTION = os.path.join(HERE, "especial", "anonovo.txt")
SENT = os.path.join(HERE, "especial", "anonovo_posted.json")


def load_special():
    if os.path.exists(SENT):
        with open(SENT, encoding="utf-8") as f:
            sent = json.load(f)
        if sent.get("caption") == read_caption():
            raise px.Fail(2, "this special post was already sent or attempted; refusing to post twice: %s" % json.dumps(sent))
    caption = read_caption()
    if not caption or len(caption) > 280:
        raise px.Fail(2, "caption empty or longer than 280 characters")
    if px.re.search(r"https?://|www\.|\.(com|net|org|io|xyz|app)\b", caption, px.re.I):
        raise px.Fail(2, "caption contains a link; refusing")
    try:
        with Image.open(IMAGE) as im:
            im.verify()
    except Exception as e:
        raise px.Fail(2, "special image is missing or invalid: %r" % e)
    if os.path.getsize(IMAGE) > 5 * 1024 * 1024:
        raise px.Fail(2, "special image is larger than 5 MB")
    return caption


def read_caption():
    try:
        with open(CAPTION, encoding="utf-8") as f:
            return f.read().strip()
    except OSError as e:
        raise px.Fail(2, "cannot read special caption: %r" % e)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    try:
        caption = load_special()
        if a.dry_run:
            px.log("dry run ok. caption:\n%s" % caption)
            return 0
        env = px.need_env("X_CLIENT_ID", "X_CLIENT_SECRET", "X_REFRESH_TOKEN", "GH_PAT")
        repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
        if repo != "shaianeviana/monprices-bot":
            raise px.Fail(2, "special post must run in shaianeviana/monprices-bot")
        access = px.refresh_and_save(env, repo)
        media_id = px.upload_image(access, IMAGE)
        px.log("image uploaded")

        pid = px.create_post(access, caption, media_id)
        if pid:
            px.log("posted: https://x.com/MONprices/status/%s" % pid)
            mark(caption, "posted", pid)
        else:
            mark(caption, "unknown", None)
        if os.environ.get("GITHUB_ACTIONS"):
            save_marker()
        if not pid:
            raise px.Fail(7, "unknown whether the post was created; check X before any retry")
        return 0
    except px.Fail as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return e.code


def mark(caption, status, pid):
    with open(SENT, "w", encoding="utf-8") as f:
        json.dump({"status": status, "id": pid, "caption": caption}, f, ensure_ascii=False, indent=2)
        f.write("\n")


def save_marker():
    # Use the workflow's own GitHub token for repository contents.
    env = dict(os.environ)
    env.pop("GH_TOKEN", None)
    def run(*args):
        return subprocess.run(list(args), cwd=HERE, env=env, capture_output=True, text=True)

    def must(*args):
        p = run(*args)
        if p.returncode:
            raise px.Fail(8, "could not save special-post marker: %s" % (p.stderr or p.stdout).strip()[:400])
        return p

    must("git", "config", "user.name", "monprices-bot")
    must("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    must("git", "add", "especial/anonovo_posted.json")
    must("git", "commit", "-m", "registro: post especial de Ano Novo", "--", "especial/anonovo_posted.json")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    for i in range(5):
        if run("git", "pull", "--rebase", "origin", branch).returncode == 0:
            if run("git", "push", "origin", "HEAD:" + branch).returncode == 0:
                return
        px._sleep((i + 1) * 3)
    raise px.Fail(8, "could not push special-post marker; check previous log lines for the post result")


if __name__ == "__main__":
    sys.exit(main())
