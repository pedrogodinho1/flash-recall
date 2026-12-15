# Instruções de desenvolvimento

## Requisitos

- Python 3.12+ (ambiente virtual em `.venv/`)
- Node.js e npm instalados na máquina

Na primeira configuração, crie o ambiente virtual, instale as dependências de back-end e front-end, copie `.env.example` para `.env` e aplique as migrações do banco SQLite local:

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install flask flask-login flask-migrate flask-sqlalchemy flask-wtf python-dotenv
npm install
Copy-Item .env.example .env
.\.venv\Scripts\flask.exe --app init db upgrade
```

Se a `.venv/` já estiver criada e com os pacotes instalados, basta rodar `npm install`, configurar o `.env` e aplicar `db upgrade`.

## Variáveis de ambiente e e-mail (SMTP)

O arquivo `.env` fica na raiz do projeto (ignorado no Git) e segue o modelo documentado em `.env.example`.

- `FLASK_ENV`: define `development` ou `production`. Em produção, `SECRET_KEY` forte (mínimo 32 caracteres, diferente da chave padrão) é obrigatória e os cookies de sessão exigem HTTPS (`Secure`).
- `SECRET_KEY`: usada para assinar cookies de sessão, tokens CSRF e links temporários de redefinição de senha.
- `DATABASE_URL` (opcional): sobrescreve o caminho padrão do banco SQLite em `instance/flash_recall.db` (também aceita URLs de PostgreSQL).
- `MAIL_SMTP_HOST`, `MAIL_SMTP_PORT`, `MAIL_SMTP_USERNAME`, `MAIL_SMTP_PASSWORD`, `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_FROM_EMAIL`, `MAIL_FROM_NAME`, `MAIL_TIMEOUT`: configurações usadas pelo serviço nativo (`smtplib` + `email.message`) para enviar o link de **Esqueci minha senha**.
  - Para **Gmail**, ative a verificação em duas etapas na conta Google, gere uma **Senha de app** e use `MAIL_SMTP_HOST=smtp.gmail.com`, `MAIL_SMTP_PORT=587` e `MAIL_USE_TLS=true`.
- `PASSWORD_RESET_EXPIRATION_MINUTES`: validade do link de redefinição de senha em minutos (padrão: `30`).

A duração máxima das sessões autenticadas é fixa em 7 dias (`SESSION_LIFETIME_DAYS = 7` em `app/config.py`, sem renovação deslizante). Sempre que alterar o `.env`, reinicie o servidor Flask para recarregar as variáveis.

## Banco de dados (SQLite e migrações)

O banco local fica em `instance/flash_recall.db` (ignorado no Git). Em `app/extensions.py`, toda conexão SQLite ativa `PRAGMA foreign_keys=ON`, `busy_timeout=5000` e `journal_mode=WAL`, e o Flask-Migrate usa `render_as_batch=True` para suportar alterações de colunas e constraints no SQLite.

Índices únicos baseados em expressão (`lower(...)` em `users`, `folders`, `flashcards` e `exercises`) são criados via migrações explícitas (`CREATE UNIQUE INDEX IF NOT EXISTS ...`), pois o autogenerate do Alembic no SQLite não reflete índices por expressão.

Sempre que alterar os modelos em `app/models.py`, gere e aplique uma nova migração:

```powershell
.\.venv\Scripts\flask.exe --app init db migrate -m "descricao da mudanca"
.\.venv\Scripts\flask.exe --app init db upgrade
```

Para conferir a revisão aplicada no banco local:

```powershell
.\.venv\Scripts\flask.exe --app init db current
```

## Rodar em desenvolvimento

Abra dois terminais na raiz do projeto.

No primeiro terminal, inicie o compilador do Tailwind em modo watch. Ele monitora `app/templates/**/*.html` e `app/static/js/**/*.js` e gera `app/static/css/output.css` a cada alteração:

```powershell
npm run watch:css
```

No segundo terminal, suba o servidor Flask (disponível em `http://127.0.0.1:5000`, com health check em `/health`):

```powershell
.\.venv\Scripts\python.exe init.py
```

## Build de produção

Antes de publicar a aplicação, gere a versão minificada do CSS:

```powershell
npm run build:css
```

O arquivo `app/static/css/output.css` está listado no `.gitignore` por ser um artefato gerado. Em ambientes de deploy sem Node.js, remova essa linha do `.gitignore` e versione o arquivo compilado após rodar `npm run build:css`.

Em produção, configure `FLASK_ENV=production` e `SECRET_KEY` forte no ambiente e sirva o objeto WSGI `init:app` por meio de um servidor WSGI (como Gunicorn ou Waitress) atrás de HTTPS, em vez de executar `python init.py`.

## Verificações locais

O repositório não mantém uma pasta `tests/` versionada no momento. Para validar rapidamente back-end, front-end e migrações após alterações:

```powershell
.\.venv\Scripts\python.exe -m compileall -q app init.py
.\.venv\Scripts\flask.exe --app init db current
Get-ChildItem app\static\js\*.js | ForEach-Object { node --check $_.FullName }
npm run build:css
```
