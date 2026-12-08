# Instruções de desenvolvimento

## Requisitos

- Python com o ambiente virtual em `.venv/`
- Node.js e npm instalados na máquina

Na primeira configuração, instale as dependências de front-end na raiz do projeto e crie o banco SQLite local:

```powershell
npm install
.\.venv\Scripts\flask.exe --app init db upgrade
```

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
