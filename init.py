import os

from app import create_app

# Instância exposta no nível do módulo para uso por servidores WSGI e testes.
app = create_app()

# Só sobe o servidor de desenvolvimento quando o arquivo é executado diretamente.
if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_ENV") != "production")
