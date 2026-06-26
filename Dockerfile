FROM python:3.11-slim

WORKDIR /app

# Copiar dependências primeiro para usar o cache do Docker
COPY api/requirements.txt .

# Instalar pacotes
RUN pip install --no-cache-dir -r requirements.txt

# Copiar o restante da aplicação
COPY api/ ./api/

# Executar via módulo para utilizar o bloco __main__ que já respeita o dotenv
CMD ["python", "-m", "api.main"]
