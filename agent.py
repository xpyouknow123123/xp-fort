"""
Agente OCR local: lê somente uma pequena região da tela e envia XP ao site.
Não controla o jogo nem envia teclas/cliques.
"""
import os, re, time, uuid, requests, mss, pytesseract
from PIL import Image

API_URL = os.environ.get("XP_API_URL", "").rstrip("/") + "/api/xp"
API_KEY = os.environ.get("XP_API_KEY", "")
# Região inicial baseada na captura enviada (1650x900). Ajuste para sua resolução.
REGION = {
    "left": int(os.environ.get("CAPTURE_LEFT", "720")),
    "top": int(os.environ.get("CAPTURE_TOP", "300")),
    "width": int(os.environ.get("CAPTURE_WIDTH", "220")),
    "height": int(os.environ.get("CAPTURE_HEIGHT", "90")),
}
COOLDOWN = float(os.environ.get("XP_COOLDOWN", "2.0"))

def main():
    if not API_URL.startswith("http") or not API_KEY:
        raise SystemExit("Configure XP_API_URL e XP_API_KEY nas variáveis de ambiente.")
    print("XP Tracker OCR iniciado. Ctrl+C para sair.")
    last_sent_at = 0
    last_signature = None
    armed = True
    no_text_since = None
    with mss.mss() as sct:
        while True:
            shot = sct.grab(REGION)
            img = Image.frombytes("RGB", shot.size, shot.rgb)
            raw = pytesseract.image_to_string(img, config="--psm 6")
            match = re.search(r"\+\s*(\d{1,6})\s*(?:EXP|EX[P]?|EP)?", raw.upper())
            now = time.time()
            if match:
                value = int(match.group(1))
                signature = (value, raw.strip())
                if armed and now - last_sent_at >= COOLDOWN:
                    try:
                        response = requests.post(
                            API_URL,
                            headers={"Authorization": f"Bearer {API_KEY}"},
                            json={"xp": value, "event_id": str(uuid.uuid4())},
                            timeout=8,
                        )
                        response.raise_for_status()
                        print(f"+{value} EXP enviado ao painel.")
                        last_sent_at = now
                        last_signature = signature
                        armed = False
                    except requests.RequestException as exc:
                        print("Falha ao enviar:", exc)
                no_text_since = None
            else:
                if no_text_since is None:
                    no_text_since = now
                elif now - no_text_since >= 1.0:
                    armed = True
            time.sleep(0.25)

if __name__ == "__main__":
    main()
