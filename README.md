# Flash Recall

Aplicação web de flashcards para estudo por recordação ativa, com interface inspirada em fichas de papel, suporte a modo claro e escuro e layout responsivo.

## Funcionalidades

### Flashcards e revisão
- Criação e edição de flashcards com título único por usuário, frente e verso.
- Personalização visual de cada cartão com cores da paleta ou código hexadecimal, ajuste automático de contraste do texto, controle de borda e raio de arredondamento (`0` a `16px`).
- Pré-visualização em modal com animação de giro vertical em 3D.

### Organização e biblioteca
- Pastas e subpastas por usuário, com pasta padrão `Principal` criada automaticamente.
- Ações para criar, renomear, mover e excluir pastas (com escolha entre mover os cartões para outra pasta ou excluí-los junto).
- Busca por nome, ordenação persistida na sessão (mais recentes, A-Z e Z-A), paginação e alternância entre grade e tabela.

### Exercício de memorização
- Acesso direto pela navegação lateral (`Criar exercício` quando ainda não há exercícios criados, ou `Memorização` após o primeiro).
- Criação, edição e exclusão de exercícios (preservando os flashcards da biblioteca), com nome obrigatório único por usuário (case-insensitive com suporte a acentos) e seleção entre 5 e 200 cards únicos com filtro por nome e pasta.
- Rodada focada com embaralhamento, visualização do cartão sem botão `×` e sem fechamento clicando fora, caixa de resposta livre com limite de 200 caracteres, liberação do botão "Verificar resposta" após digitar, giro vertical 3D para conferência e tela final com opções de jogar novamente ou voltar ao início.

### Conta e autenticação
- Página de apresentação para visitantes (`/`) e rota direta `/sobre`.
- Cadastro, login com opção "Manter conectado" e sessão com validade máxima de 7 dias.
- Página unificada de conta (`/account`) com alteração de nome de usuário e e-mail com checagem de disponibilidade, troca de senha em duas etapas, troca de conta e exclusão permanente.
- Recuperação de senha ("Esqueci minha senha") com envio de link temporário por e-mail usando `smtplib` e `email.message` nativos do Python.

### Interface
- Tema claro e escuro e estado do menu lateral recolhível salvos sem flash visual ao recarregar.
- Indicador de carregamento em navegações e ações assíncronas, alertas contextuais e página de erro padronizada exibindo o código HTTP.

## Tecnologias utilizadas

- **Back-end:** Python 3, Flask 3 (Application Factory, Blueprints e camada de serviços), Flask-SQLAlchemy, SQLAlchemy 2, Flask-Migrate (Alembic), Flask-Login, Flask-WTF, `itsdangerous`, `python-dotenv`, `smtplib` e `email.message`.
- **Banco de dados:** SQLite por padrão (`instance/flash_recall.db`), compatível com PostgreSQL via `DATABASE_URL`.
- **Front-end:** Jinja2, Tailwind CSS v4 (`@tailwindcss/cli`) e JavaScript puro modular.

## Segurança implementada

- Senhas armazenadas com hash e salt (Werkzeug) e revogação automática de sessões em outros dispositivos após troca ou redefinição de senha.
- Proteção CSRF global em formulários HTML e endpoints JSON (`/auth/csrf-token`).
- Cookies de sessão com `HttpOnly` e `SameSite=Lax` (`Secure` ativado em `FLASK_ENV=production`) e expiração absoluta de 7 dias.
- Rate limiting em memória para login, cadastro, recuperação de senha, verificação de senha atual, exclusão de conta e checagem de disponibilidade.
- Isolamento de dados por `user_id` em pastas, flashcards e exercícios (anti-IDOR), validação contra Open Redirect no parâmetro `next`, limite de payload de 1 MB e cabeçalhos de segurança (`Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy` e `Permissions-Policy`).

## Estrutura do projeto

```text
Flash Recall/
├── init.py                     # Ponto de entrada (expõe `app` para WSGI e servidor local)
├── package.json                # Scripts do Tailwind CSS v4 (watch e build minificado)
├── .env.example                # Modelo de variáveis de ambiente
├── context/
│   └── DEV-INSTRUCTIONS.md     # Guia detalhado de desenvolvimento e manutenção
├── migrations/                 # Migrações Alembic (Flask-Migrate)
└── app/
    ├── __init__.py             # Application Factory, cabeçalhos, sessão e handlers de erro
    ├── config.py               # Configurações via variáveis de ambiente
    ├── extensions.py           # Instâncias de SQLAlchemy, Migrate, LoginManager e CSRF
    ├── models.py               # Modelos User, Folder, Flashcard, Exercise e ExerciseCard
    ├── http_utils.py           # Helpers de payload, JSON e IP do cliente
    ├── routes.py               # Biblioteca (/), página sobre (/sobre) e /health
    ├── auth.py                 # Cadastro, login, logout e recuperação de senha
    ├── account.py              # Perfil, e-mail, senha, troca e exclusão de conta
    ├── cards.py                # Criação, edição e exclusão de flashcards
    ├── exercises.py            # Criação, edição, exclusão e execução dos exercícios de memorização
    ├── folders.py              # Gestão hierárquica de pastas
    ├── services/               # Regras de negócio (auth, cards, folders, exercises, email, rate limit)
    ├── templates/              # Templates Jinja2 (base, home, about, auth, account, cards, exercises, error)
    └── static/
        ├── css/                # input.css (fonte) e output.css (gerado pelo Tailwind)
        ├── img/                # Logos, favicon e arte da tela de erro
        └── js/                 # Scripts modulares da interface
```

## Como executar localmente

### Requisitos
- Python 3.12+
- Node.js e npm

### 1. Configurar ambiente e dependências

No PowerShell, na raiz do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install flask flask-login flask-migrate flask-sqlalchemy flask-wtf python-dotenv
npm install
Copy-Item .env.example .env
.\.venv\Scripts\flask.exe --app init db upgrade
```

### 2. Compilar o CSS e iniciar o servidor

Para desenvolvimento contínuo, abra dois terminais na raiz do projeto:

```powershell
# Terminal 1: observa alterações nos templates/JS e atualiza o CSS
npm run watch:css
```

```powershell
# Terminal 2: sobe o servidor Flask
.\.venv\Scripts\python.exe init.py
```

Se quiser apenas testar sem watch, gere o CSS minificado uma vez com `npm run build:css` antes de iniciar `.\.venv\Scripts\python.exe init.py`.

A aplicação ficará disponível em `http://127.0.0.1:5000` (e o status do servidor pode ser conferido em `http://127.0.0.1:5000/health`).

## Variáveis de ambiente

Copie `.env.example` para `.env` e ajuste os valores conforme o ambiente:

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `FLASK_ENV` | Não | `development` (padrão) ou `production`. Em produção exige `SECRET_KEY` forte e cookies via HTTPS. |
| `SECRET_KEY` | Produção | Assina sessões, CSRF e tokens de redefinição de senha (mínimo 32 caracteres em produção). |
| `DATABASE_URL` | Não | URL do banco de dados. Se omitida, usa `instance/flash_recall.db` (SQLite). |
| `MAIL_SMTP_HOST` | Para e-mail | Servidor SMTP (ex.: `smtp.gmail.com`). |
| `MAIL_SMTP_PORT` | Para e-mail | Porta SMTP (padrão: `587`). |
| `MAIL_SMTP_USERNAME` | Para e-mail | Usuário de autenticação SMTP. |
| `MAIL_SMTP_PASSWORD` | Para e-mail | Senha SMTP (no Gmail, use uma Senha de app de 16 caracteres). |
| `MAIL_USE_TLS` | Não | Ativa STARTTLS (padrão: `true`). |
| `MAIL_USE_SSL` | Não | Ativa conexão SSL direta (padrão: `false`). |
| `MAIL_FROM_EMAIL` | Não | Remetente exibido nos e-mails (usa `MAIL_SMTP_USERNAME` como fallback). |
| `MAIL_FROM_NAME` | Não | Nome do remetente (padrão: `Flash Recall`). |
| `MAIL_TIMEOUT` | Não | Timeout de conexão SMTP em segundos (padrão: `10`). |
| `PASSWORD_RESET_EXPIRATION_MINUTES` | Não | Validade do link de redefinição de senha em minutos (padrão: `30`). |

## Rotas principais

| Grupo | Rotas | Descrição |
| --- | --- | --- |
| Geral | `GET /`, `GET /sobre`, `GET /health` | Biblioteca (logado), apresentação (visitante ou `/sobre`) e health check |
| Autenticação | `/auth/register`, `/auth/login`, `POST /auth/logout`, `/auth/forgot-password`, `/auth/reset-password/<token>`, `GET /auth/me`, `GET /auth/csrf-token` | Fluxos de autenticação e recuperação de senha |
| Conta | `GET /account/`, `POST /account/username`, `GET /account/username/availability`, `POST /account/email`, `GET /account/email/availability`, `POST /account/password/verify`, `POST /account/password`, `POST /account/switch`, `POST /account/delete` | Gestão de perfil, credenciais e encerramento de conta |
| Flashcards | `/cards/new`, `/cards/<id>/edit`, `POST /cards/<id>/delete` | CRUD de flashcards do usuário autenticado |
| Exercícios | `GET /exercises/`, `/exercises/new`, `/exercises/<id>/edit`, `POST /exercises/<id>/delete`, `GET /exercises/<id>/play` | Criação (mínimo 5 cards), edição, exclusão e execução dos exercícios de memorização |
| Pastas | `POST /folders/new`, `POST /folders/<id>/rename`, `POST /folders/<id>/move`, `POST /folders/<id>/delete` | Gestão de pastas e subpastas |

## Documentação adicional

Consulte [context/DEV-INSTRUCTIONS.md](context/DEV-INSTRUCTIONS.md) para detalhes sobre migrações de banco, build de produção, variáveis SMTP e verificações locais.

## Licença

Este projeto está licenciado sob a [Licença MIT](LICENSE).
