# XP Tracker Online

Projeto inicial com site, API, keys e agente OCR local.

## O que faz
- O site mostra XP acumulado e os últimos 30 eventos.
- O administrador cria keys e pode desativá-las.
- O agente `agent.py` lê uma região fixa da tela e envia o número reconhecido.
- O agente não controla o jogo, não envia cliques e não envia teclas.

## Rodar o site no computador
1. Instale Python 3.10 ou superior.
2. Abra um terminal nesta pasta.
3. Instale dependências: `pip install -r requirements.txt`
4. Defina `ADMIN_PASSWORD` e `FLASK_SECRET` como variáveis de ambiente.
5. Rode: `python app.py`
6. Acesse `http://127.0.0.1:5000/admin/login`.

No Windows PowerShell, antes de rodar:
```powershell
$env:ADMIN_PASSWORD="uma-senha-forte"
$env:FLASK_SECRET="uma-chave-secreta-longa"
python app.py
```

## Publicar online
O projeto inclui `render.yaml` para facilitar a publicação no Render.
- Crie um serviço web usando este repositório/projeto.
- Configure `ADMIN_PASSWORD` como variável secreta.
- O `render.yaml` configura um disco persistente para o banco SQLite.
- Para uso maior ou vários usuários, migre o SQLite para PostgreSQL.

A publicação exige uma conta no serviço de hospedagem. Não coloque senhas ou keys em repositórios públicos.

## Criar uma key
Entre em `/admin/login`, usando `ADMIN_PASSWORD`. Gere uma key com um nome. A key aparece uma única vez; copie e entregue ao usuário.

## Agente OCR no Windows
O OCR precisa do Tesseract instalado no Windows. Depois de instalar, se o executável não estiver no PATH, adicione:
```python
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```
Instale as dependências locais:
```powershell
pip install requests mss pytesseract Pillow
```
Configure a URL e a key:
```powershell
$env:XP_API_URL="https://SEU-SITE.onrender.com"
$env:XP_API_KEY="SUA-KEY"
python agent.py
```

A região padrão foi estimada pela imagem enviada em uma captura de 1650x900. Se sua resolução ou escala for diferente, ajuste `CAPTURE_LEFT`, `CAPTURE_TOP`, `CAPTURE_WIDTH` e `CAPTURE_HEIGHT`. Faça um teste visual e confirme que a região contém apenas o aviso de XP.

## Segurança / limitações
- Use HTTPS na hospedagem.
- Troque os segredos padrão antes de publicar.
- Não compartilhe sua senha administrativa.
- O OCR pode errar leituras; confira o histórico antes de confiar nos totais.
- A detecção depende do aviso aparecer na região configurada e ficar visível por tempo suficiente.
