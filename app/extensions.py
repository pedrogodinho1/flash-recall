from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

# Instâncias sem app vinculado evitam imports circulares entre fábrica, modelos e rotas.
db = SQLAlchemy()
migrate = Migrate()


# O SQLite ignora chaves estrangeiras (e ON DELETE CASCADE/SET NULL) por padrão;
# este listener ativa PRAGMA foreign_keys em toda conexão SQLite aberta pelo SQLAlchemy.
@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
