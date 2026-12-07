"""Agente OCR: lê uma região fixa da tela e informa XP; não controla o jogo."""
import json, os, re, time, uuid
from pathlib import Path
import requests, mss, pytesseract
from PIL import Image
ROOT=Path(__file__).resolve().parent
with (ROOT/"config.json").open(encoding="utf-8") as cfg: CONFIG=json.load(cfg)
API_URL=CONFIG["api_url"].rstrip("/")+"/api/xp"
API_KEY=CONFIG["api_key"]
CAP=CONFIG.get("capture",{})
REGION={k:int(CAP.get(k,v)) for k,v in {"left":720,"top":300,"width":220,"height":90}.items()}
COOLDOWN=float(CONFIG.get("cooldown",2.0))
if os.environ.get("TESSERACT_CMD"): pytesseract.pytesseract.tesseract_cmd=os.environ["TESSERACT_CMD"]
def main():
    print("XP Tracker OCR iniciado. Ctrl+C para sair.")
    armed=True; blank_since=None; last_sent=0
    with mss.mss() as sct:
        while True:
            shot=sct.grab(REGION); img=Image.frombytes("RGB",shot.size,shot.rgb)
            raw=pytesseract.image_to_string(img,config="--psm 6").upper()
            match=re.search(r"\\+\\s*(\\d{1,6})\\s*(?:EXP|EX[P]?|EP)?",raw)
            now=time.time()
            if match:
                xp=int(match.group(1))
                if armed and now-last_sent>=COOLDOWN:
                    try:
                        response=requests.post(API_URL,headers={"Authorization":f"Bearer {API_KEY}"},json={"xp":xp,"event_id":str(uuid.uuid4())},timeout=8)
                        response.raise_for_status(); print(f"+{xp} EXP enviado ao painel."); last_sent=now; armed=False
                    except requests.RequestException as exc: print("Erro ao enviar:",exc)
                blank_since=None
            else:
                if blank_since is None: blank_since=now
                elif now-blank_since>=1.0: armed=True
            time.sleep(.25)
if __name__=="__main__": main()
