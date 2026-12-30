# A app e tudo o que ela precisa, igual em Windows, Mac e Linux. Como se usa: README.md
FROM python:3.14-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# a app não corre como administrador; a pasta é onde o FastF1 guarda a sessão F1 TV (ver compose.yaml)
RUN useradd --create-home app && mkdir -p /home/app/.local/share/fastf1 && chown -R app:app /home/app/.local
COPY --chown=app:app . .
USER app

# dentro do contentor a app tem de aceitar ligações de fora dele; quem limita o acesso a este computador é o compose.yaml
ENV HOST=0.0.0.0 PYTHONUNBUFFERED=1
EXPOSE 8050
CMD ["python", "app.py"]
