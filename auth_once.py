#!/usr/bin/env python3
"""auth_once.py - run ONCE on your own computer to log the bot in as @MONprices (OAuth 2.0 + PKCE).
Python 3 only, nothing to install.

What it does:
  1. asks for the Client ID and Client Secret of your X app "monprices"
  2. opens your browser on X so you can click "Authorize app" (be logged in as @MONprices)
  3. catches the answer on http://127.0.0.1:8080/callback  (this address must be registered in the X app)
  4. prints the REFRESH TOKEN. Paste it into the GitHub secret X_REFRESH_TOKEN.

Nothing is sent anywhere except to x.com / api.x.com. Nothing is saved on disk.
"""
import base64, getpass, hashlib, http.server, json, os, secrets, sys, threading, urllib.error, urllib.parse, urllib.request, webbrowser

AUTH_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
HOST, PORT = "127.0.0.1", 8080
REDIRECT_URI = "http://%s:%d/callback" % (HOST, PORT)
SCOPES = "tweet.read tweet.write users.read media.write offline.access"


def make_pkce():
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def build_authorize_url(client_id, state, challenge):
    q = urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT_URI,
        "scope": SCOPES, "state": state, "code_challenge": challenge, "code_challenge_method": "S256"},
        quote_via=urllib.parse.quote)
    return AUTH_URL + "?" + q


class _Handler(http.server.BaseHTTPRequestHandler):
    result = {}

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != "/callback":
            self.send_response(404); self.end_headers(); return
        q = urllib.parse.parse_qs(u.query)
        _Handler.result = {k: v[0] for k, v in q.items()}
        ok = "code" in q
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        msg = "Pronto! Pode fechar esta janela e voltar ao terminal." if ok else "Algo deu errado. Volte ao terminal."
        self.wfile.write(("<html><body style='font-family:sans-serif;font-size:24px;padding:40px'>%s</body></html>" % msg).encode())

    def log_message(self, *a):
        pass


def wait_for_callback(expected_state, server=None, timeout=300):
    """Run the local server until /callback is hit. Returns the code."""
    _Handler.result = {}
    srv = server or http.server.HTTPServer((HOST, PORT), _Handler)
    srv.timeout = 1
    import time
    end = time.time() + timeout
    try:
        while not _Handler.result and time.time() < end:
            srv.handle_request()
    finally:
        srv.server_close()
    r = _Handler.result
    if not r:
        raise SystemExit("Tempo esgotado: ninguém autorizou em 5 minutos.")
    if r.get("state") != expected_state:
        raise SystemExit("Erro de segurança: 'state' diferente. Tente de novo.")
    if "code" not in r:
        raise SystemExit("O X não deu o código (%s). Tente de novo." % r.get("error", "sem motivo"))
    return r["code"]


def exchange_code(client_id, client_secret, code, verifier):
    basic = base64.b64encode(("%s:%s" % (client_id, client_secret)).encode()).decode()
    body = urllib.parse.urlencode({"grant_type": "authorization_code", "code": code,
                                   "redirect_uri": REDIRECT_URI, "code_verifier": verifier}).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST", headers={
        "Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit("O X recusou a troca do código (%s): %s" % (e.code, e.read().decode("utf-8", "replace")[:400]))


def main():
    print("=== Login do bot no X (@MONprices) ===\n")
    print("Antes: abra o X no navegador e entre na conta @MONprices.\n")
    client_id = input("Cole o Client ID e aperte Enter: ").strip()
    client_secret = getpass.getpass("Cole o Client Secret e aperte Enter (não aparece na tela): ").strip()
    if not client_id or not client_secret:
        raise SystemExit("Faltou o Client ID ou o Client Secret.")
    verifier, challenge = make_pkce()
    state = secrets.token_urlsafe(24)
    url = build_authorize_url(client_id, state, challenge)
    server = http.server.HTTPServer((HOST, PORT), _Handler)   # fail early if the port is busy
    print("\nAbrindo o navegador... Se não abrir, copie este link e cole no navegador:\n\n%s\n" % url)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    print("Esperando você clicar em Autorizar (até 5 minutos)...")
    code = wait_for_callback(state, server)
    tok = exchange_code(client_id, client_secret, code, verifier)
    rt = tok.get("refresh_token")
    if not rt:
        raise SystemExit("O X não mandou o refresh token. Veja se o app tem o escopo offline.access.")
    print("\n" + "=" * 60)
    print("PRONTO! Este é o REFRESH TOKEN (copie tudo, é uma linha só):\n")
    print(rt)
    print("\n" + "=" * 60)
    print("Agora crie no GitHub o secret chamado X_REFRESH_TOKEN e cole este valor.")
    print("Escopos liberados: %s" % tok.get("scope", "?"))
    print("Não mostre este texto para ninguém.")


if __name__ == "__main__":
    main()
