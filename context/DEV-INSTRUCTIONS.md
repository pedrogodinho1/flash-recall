# Instruções de desenvolvimento

## Requisitos

- Python com o ambiente virtual em `.venv/`
- Node.js e npm instalados na máquina

Na primeira configuração, copie o arquivo `.env.example` para `.env`, instale as dependências de front-end na raiz do projeto e crie o banco SQLite local:

```powershell
Copy-Item .env.example .env
npm install
.\.venv\Scripts\flask.exe --app init db upgrade
```

## Variáveis de ambiente e e-mail (SMTP)

O arquivo `.env` fica na raiz do projeto (ignorado no Git) e segue o modelo documentado em `.env.example`.

- `FLASK_ENV`: define `development` ou `production`. Em produção, `SECRET_KEY` forte (mínimo 32 caracteres) é obrigatória e os cookies de sessão exigem HTTPS.
- `SECRET_KEY`: usada para assinar cookies de sessão, tokens CSRF e links temporários de redefinição de senha.
- `DATABASE_URL` (opcional): sobrescreve o caminho padrão do banco SQLite em `instance/flash_recall.db`.
- `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`, `MAIL_SMTP_USERNAME`, `MAIL_SMTP_PASSWORD`, `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_FROM_EMAIL`, `MAIL_FROM_NAME`, `MAIL_TIMEOUT`: configurações usadas pelo serviço nativo (`smtplib` + `email.message`) para enviar o link de **Esqueci minha senha**.
  - Para **Gmail**, ative a verificação em duas etapas na conta Google, gere uma **Senha de app** e use `MAIL_SMTP_HOST=smtp.gmail.com`, `MAIL_SMTP_PORT=587` e `MAIL_USE_TLS=true`.
- `PASSWORD_RESET_EXPIRATION_MINUTES`: validade do link de redefinição de senha em minutos (padrão: `30`).

Sempre que alterar o `.env`, reinicie o servidor Flask para recarregar as variáveis.

## Banco de dados (SQLite e migrações)

O banco local fica em `instance/flash_recall.db` (ignorado no Git). Sempre que alterar os modelos em `app/models.py`, gere e aplique uma nova migração:

```powershell
.\.venv\Scripts\flask.exe --app init db migrate -m "descricao da mudanca"
.\.venv\Scripts\flask.exe --app init db upgrade
```

## Rodar em desenvolvimento

Abra dois terminais na raiz do projeto.

No primeiro terminal, inicie o compilador do Tailwind em modo watch. Ele monitora `app/templates/**/*.html` e `app/static/js/**/*.js` e gera `app/static/css/output.css` a cada alteração:

```powershell
npm run watch:css
```

No segundo terminal, suba o servidor Flask:

```powershell
.\.venv\Scripts\python.exe init.py
```

## Build de produção

Antes de publicar a aplicação, gere a versão minificada do CSS:

```powershell
npm run build:css
```

O arquivo `app/static/css/output.css` está listado no `.gitignore` por ser um artefato gerado. Em ambientes de deploy sem Node.js, remova essa linha do `.gitignore` e versione o arquivo compilado após rodar `npm run build:css`.

## Testes

Para rodar a suíte de testes do backend (modelos, SQLite e autenticação):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
