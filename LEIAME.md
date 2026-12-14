# 🤖 Bot do @MONprices — como ligar

Este bot posta o preço do MON no X, sozinho, de graça no GitHub.
Faça **um passo de cada vez**. Se travar, pare e peça ajuda.

**Você precisa de:**
- sua conta do GitHub (shaianeviana) ✔
- o app "monprices" no X Developer (Client ID e Client Secret)
- Python 3 instalado no computador

---

## Passo 1 — Criar o repositório
1. Entre em github.com.
2. No canto de cima, à direita, clique em **+** e depois em **New repository**.
3. Nome: `monprices-bot`
4. Escolha **Public** (público). É de graça. Privado gasta os minutos grátis rápido.
5. Clique em **Create repository**.

## Passo 2 — Subir os arquivos
1. Descompacte o arquivo `monprices-bot.zip`.
2. No repositório, clique em **Add file** e depois em **Upload files**.
3. **Arraste tudo** que está dentro da pasta para a janela do navegador.
4. Clique em **Commit changes**.
5. Confira: tem que existir o arquivo `.github/workflows/post.yml`.
   - **Não apareceu?** (a pasta `.github` fica escondida no Mac.)
   - Clique em **Add file** e depois em **Create new file**.
   - No nome, digite: `.github/workflows/post.yml`
   - Abra o arquivo `post.yml.COPIAR.txt`, copie tudo e cole.
   - Clique em **Commit changes**.

## Passo 3 — Token do GitHub (o nome dele será GH_PAT)
Ele deixa o bot guardar o login novo do X a cada renovação.
1. Clique na sua foto (canto de cima, à direita) e depois em **Settings**.
2. No menu da esquerda, clique em **Developer settings**.
3. Clique em **Personal access tokens** e depois em **Fine-grained tokens**.
4. Clique em **Generate new token**.
5. Em **Token name**, escreva `monprices-bot`.
6. Em **Expiration**, escolha uma data. **Anote a data**: nela o token para de valer e você cria outro.
7. Em **Repository access**, escolha **Only select repositories** e marque `monprices-bot`.
8. Em **Permissions**, abra **Repository permissions**, ache **Secrets** e dê permissão de **escrever** (write).
9. Clique em **Generate token**.
10. **Copie o token agora.** Ele só aparece uma vez. Cole num bloco de notas.

## Passo 4 — Login do X (só uma vez)
1. Abra o X no navegador e entre na conta **@MONprices**.
2. No app "monprices" do X Developer, confira se o endereço de volta está cadastrado: `http://127.0.0.1:8080/callback`
3. Abra um terminal **dentro da pasta** dos arquivos.
4. Rode:
   - Mac: `python3 auth_once.py`
   - Windows: `py auth_once.py`
5. Cole o **Client ID** e aperte Enter.
6. Cole o **Client Secret** e aperte Enter. (Ele não aparece na tela. É normal.)
7. O navegador abre. Confira que é a conta **@MONprices** e clique em **Authorize app**.
8. Volte ao terminal. Ele mostra o **REFRESH TOKEN**. Copie tudo.

## Passo 5 — Criar os 4 secrets
1. No repositório, clique em **Settings**.
2. No menu da esquerda, clique em **Secrets and variables** e depois em **Actions**.
3. Na aba **Secrets**, clique em **New repository secret**.
4. Crie **um por um** (nome igualzinho, em maiúsculas):

| Name | Secret (o que colar) |
|---|---|
| `X_CLIENT_ID` | o Client ID do app |
| `X_CLIENT_SECRET` | o Client Secret do app |
| `X_REFRESH_TOKEN` | o REFRESH TOKEN do Passo 4 |
| `GH_PAT` | o token do Passo 3 |

5. Em cada um, clique em **Add secret**.

## Passo 6 — Ligar o bot
1. No repositório, clique na aba **Actions**.
2. Se aparecer um botão para ativar, clique nele.
3. Na esquerda deve aparecer **Postar preço MON**.

## Passo 7 — Testar
**Teste sem postar:**
1. Em **Actions**, clique em **Postar preço MON**.
2. Clique em **Run workflow**.
3. Em **modo**, escolha `so-testar`. Clique no botão verde **Run workflow**.
4. Espere ficar verde ✅. Abra a execução. No fim da página está **imagem-de-teste**. Baixe e veja.

**Teste postando de verdade:**
1. Repita, mas em **modo** escolha `postar-agora`.
2. Espere ficar verde ✅ e olhe o perfil @MONprices no X.

Pronto! Depois disso, ele roda sozinho.

---

## Como ele decide postar
- De 5 em 5 minutos o bot olha o preço.
- Se o preço entrou num **nível novo de 0,0001** (0,0071 → 0,0072…) **e** passaram **30 minutos** do último post, ele posta.
- Todo dia ele renova o login do X sozinho.

## 💰 Quanto custa (X)
- O X cobra **por uso**. Cada post custa **US$ 0,015**.
- Post com **link** no texto custa **US$ 0,20**. O bot **nunca** põe link.
- O preço de enviar a imagem **não aparece** na tabela do X. Veja no painel do X Developer.
- Máximo do bot: 1 post a cada 30 minutos = 48 por dia ≈ US$ 0,72 por dia ≈ US$ 21,60 por mês.
- Exemplo: 10 posts por dia ≈ US$ 4,50 por mês.
- Fonte: https://docs.x.com/x-api/getting-started/pricing
- GitHub: repositório **público** = grátis. Privado = poucos minutos grátis e o bot gasta mais que isso.

## 🆘 Se der erro
- Aba **Actions** → clique na execução com ❌ → procure a linha **ERROR**.
- Erro de **token / invalid_grant**: faça o Passo 4 de novo e crie o secret `X_REFRESH_TOKEN` com o valor novo.
- Para **pausar** o bot: **Actions** → **Postar preço MON** → menu do workflow → **Disable workflow**.
- Se o repositório ficar 60 dias parado, o GitHub pode desligar o bot. Ative de novo em **Actions**.
- Nunca mostre os secrets para ninguém.
