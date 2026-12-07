"""Fortnite Auto V4: interface única para Macro e XP Counter OCR."""
import json, os, re, time, uuid, threading
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
import pyautogui, keyboard, requests, mss, pytesseract
from PIL import Image

ROOT = Path(__file__).resolve().parent
AGENT_CONFIG = ROOT / "config.json"
PREFS = ROOT / "fortnite_auto_v4_config.json"
pyautogui.FAILSAFE = True

class App:
    BG="#10141f"; PANEL="#1a2232"; ALT="#222d40"; FG="#edf2fb"; MUTED="#9eacc2"
    GREEN="#37c98a"; BLUE="#56a6ff"
    def __init__(self, root):
        self.root=root; root.title("Fortnite Auto V4 — Macro + XP Counter")
        root.geometry("820x680"); root.configure(bg=self.BG)
        self.stop_macro=threading.Event(); self.stop_ocr=threading.Event()
        self.macro_running=False; self.ocr_running=False; self.closing=False
        self.total=0; self.events=0; self.logs=[]
        try: self.cfg=json.loads(AGENT_CONFIG.read_text(encoding="utf-8"))
        except Exception: self.cfg={}
        self.actions={
          "Atirar":[tk.BooleanVar(value=True),tk.StringVar(value="left"),tk.StringVar(value="0.5")],
          "Pular":[tk.BooleanVar(value=False),tk.StringVar(value="space"),tk.StringVar(value="2")],
          "Agachar":[tk.BooleanVar(value=False),tk.StringVar(value="ctrl"),tk.StringVar(value="3")],
          "Tecla extra":[tk.BooleanVar(value=False),tk.StringVar(value="e"),tk.StringVar(value="5")]}
        self.region={k:tk.StringVar(value=str(self.cfg.get("capture",{}).get(k,v))) for k,v in
                     {"left":720,"top":300,"width":220,"height":90}.items()}
        self.cooldown=tk.StringVar(value=str(self.cfg.get("cooldown",2)))
        self.build(); self.load_prefs()
        root.protocol("WM_DELETE_WINDOW",self.close)
        try:
            keyboard.add_hotkey("F6",lambda:root.after(0,self.start_macro))
            keyboard.add_hotkey("F7",lambda:root.after(0,self.end_macro))
            keyboard.add_hotkey("F8",lambda:root.after(0,self.close))
        except Exception: pass
        self.log("V4 iniciado. F6 inicia macro, F7 para, F8 fecha.")

    def build(self):
        tk.Label(self.root,text="FORTNITE AUTO V4",bg=self.BG,fg=self.FG,font=("Segoe UI",21,"bold")).pack(anchor="w",padx=22,pady=(18,0))
        tk.Label(self.root,text="MACRO + XP COUNTER OCR",bg=self.BG,fg=self.MUTED).pack(anchor="w",padx=23,pady=(0,12))
        self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill="both",expand=True,padx=20,pady=8)
        self.home=tk.Frame(self.tabs,bg=self.BG); self.macro=tk.Frame(self.tabs,bg=self.BG)
        self.xp=tk.Frame(self.tabs,bg=self.BG); self.help=tk.Frame(self.tabs,bg=self.BG)
        for page,name in [(self.home,"Painel"),(self.macro,"Macro"),(self.xp,"XP Counter"),(self.help,"Ajuda")]:
            self.tabs.add(page,text=name)
        tk.Label(self.home,text="Visão geral",bg=self.BG,fg=self.FG,font=("Segoe UI",18,"bold")).pack(anchor="w",padx=18,pady=18)
        self.summary=tk.Label(self.home,text="Macro: parado | OCR: parado",bg=self.PANEL,fg=self.FG,padx=16,pady=16)
        self.summary.pack(fill="x",padx=18)
        self.xpsum=tk.Label(self.home,text="XP desta sessão: 0 | Eventos: 0",bg=self.PANEL,fg=self.FG,padx=16,pady=16)
        self.xpsum.pack(fill="x",padx=18,pady=8)
        bar=tk.Frame(self.home,bg=self.BG); bar.pack(fill="x",padx=18,pady=12)
        tk.Button(bar,text="INICIAR MACRO (F6)",command=self.start_macro,bg=self.GREEN,fg="#071b14",relief="flat",padx=12,pady=10).pack(side="left",expand=True,fill="x",padx=4)
        tk.Button(bar,text="PARAR MACRO (F7)",command=self.end_macro,bg="#54313e",fg="#ff9baa",relief="flat",padx=12,pady=10).pack(side="left",expand=True,fill="x",padx=4)
        self.logbox=tk.Text(self.home,bg="#111927",fg="#c6d3e6",height=14,relief="flat",state="disabled")
        self.logbox.pack(fill="both",expand=True,padx=18,pady=10)
        tk.Label(self.macro,text="Ações do macro",bg=self.BG,fg=self.FG,font=("Segoe UI",18,"bold")).pack(anchor="w",padx=18,pady=18)
        for name,(enabled,key,delay) in self.actions.items():
            row=tk.Frame(self.macro,bg=self.PANEL); row.pack(fill="x",padx=18,pady=4)
            tk.Checkbutton(row,text=name,variable=enabled,bg=self.PANEL,fg=self.FG,selectcolor=self.ALT).pack(side="left",padx=10,pady=8)
            tk.Label(row,text="Tecla/botão",bg=self.PANEL,fg=self.MUTED).pack(side="left",padx=6)
            tk.Entry(row,textvariable=key,width=12).pack(side="left",padx=6)
            tk.Label(row,text="Intervalo (s)",bg=self.PANEL,fg=self.MUTED).pack(side="left",padx=6)
            tk.Entry(row,textvariable=delay,width=8).pack(side="left",padx=6)
        tk.Button(self.macro,text="Salvar configurações",command=self.save_prefs,bg=self.BLUE,fg="#07111f",relief="flat",padx=12,pady=8).pack(anchor="e",padx=18,pady=12)
        tk.Label(self.xp,text="XP Counter OCR",bg=self.BG,fg=self.FG,font=("Segoe UI",18,"bold")).pack(anchor="w",padx=18,pady=18)
        tk.Label(self.xp,text="A conexão e a key são carregadas do config.json baixado do site.",bg=self.BG,fg=self.MUTED).pack(anchor="w",padx=18)
        self.ocr_label=tk.Label(self.xp,text="OCR parado",bg=self.PANEL,fg=self.FG,padx=12,pady=12); self.ocr_label.pack(fill="x",padx=18,pady=10)
        grid=tk.Frame(self.xp,bg=self.BG); grid.pack(fill="x",padx=15)
        for i,(k,var) in enumerate(self.region.items()):
            cell=tk.Frame(grid,bg=self.PANEL); cell.grid(row=0,column=i,padx=3,sticky="ew"); grid.columnconfigure(i,weight=1)
            tk.Label(cell,text=k,bg=self.PANEL,fg=self.MUTED).pack()
            tk.Entry(cell,textvariable=var,width=8).pack(padx=5,pady=6)
        tk.Label(self.xp,text="Cooldown entre envios (segundos)",bg=self.BG,fg=self.MUTED).pack(anchor="w",padx=18,pady=(12,2))
        tk.Entry(self.xp,textvariable=self.cooldown,width=10).pack(anchor="w",padx=18)
        buttons=tk.Frame(self.xp,bg=self.BG); buttons.pack(fill="x",padx=18,pady=16)
        tk.Button(buttons,text="INICIAR XP COUNTER",command=self.start_ocr,bg=self.GREEN,fg="#071b14",relief="flat",padx=12,pady=10).pack(side="left",expand=True,fill="x",padx=4)
        tk.Button(buttons,text="PARAR XP COUNTER",command=self.end_ocr,bg="#54313e",fg="#ff9baa",relief="flat",padx=12,pady=10).pack(side="left",expand=True,fill="x",padx=4)
        for line in ["F6 inicia o macro; F7 para o macro; F8 fecha o aplicativo.",
                     "Mantenha config.json na mesma pasta deste arquivo.",
                     "Instale o Tesseract OCR no Windows. Se necessário, configure TESSERACT_CMD.",
                     "Ajuste a região left/top/width/height para enquadrar o aviso de XP.",
                     "O OCR apenas lê a tela e envia os eventos para o painel online."]:
            tk.Label(self.help,text="• "+line,bg=self.PANEL,fg=self.FG,wraplength=700,justify="left",padx=14,pady=12).pack(fill="x",padx=18,pady=5)

    def log(self,msg):
        self.logs.append(datetime.now().strftime("[%H:%M:%S] ")+msg); self.logs=self.logs[-100:]
        if hasattr(self,"logbox"):
            self.logbox.config(state="normal"); self.logbox.delete("1.0","end")
            self.logbox.insert("end","\n".join(self.logs)); self.logbox.see("end"); self.logbox.config(state="disabled")

    def start_macro(self):
        if self.macro_running:return
        selected=[]
        try:
            for name,(enabled,key,delay) in self.actions.items():
                if enabled.get():
                    k=key.get().strip().lower(); d=float(delay.get().replace(",","."))
                    if not .1<=d<=60: raise ValueError("Intervalo deve ficar entre 0,1 e 60 segundos.")
                    if name=="Atirar" and k not in ("left","right"): raise ValueError("Atirar aceita left ou right.")
                    if name!="Atirar" and k not in pyautogui.KEYBOARD_KEYS: raise ValueError("Tecla inválida: "+k)
                    selected.append((name,k,d))
            if not selected: raise ValueError("Marque pelo menos uma ação.")
        except ValueError as e: messagebox.showerror("Macro",str(e)); return
        self.stop_macro.clear(); self.macro_running=True
        threading.Thread(target=self.macro_loop,args=(selected,),daemon=True).start()
        self.refresh(); self.log("Macro iniciado.")
    def macro_loop(self,selected):
        try:
            while not self.stop_macro.is_set():
                for name,key,delay in selected:
                    if self.stop_macro.is_set():break
                    if name=="Atirar": pyautogui.click(button=key)
                    else: pyautogui.press(key)
                    if self.stop_macro.wait(delay):break
        except Exception as e:
            self.root.after(0,lambda:messagebox.showwarning("Macro",str(e)))
            self.root.after(0,self.end_macro)
    def end_macro(self):
        self.stop_macro.set(); self.macro_running=False; self.refresh(); self.log("Macro parado.")
    def start_ocr(self):
        if self.ocr_running:return
        try:
            if not self.cfg.get("api_url") or not self.cfg.get("api_key"): raise ValueError("config.json precisa conter api_url e api_key.")
            reg={k:int(v.get()) for k,v in self.region.items()}; cool=float(self.cooldown.get().replace(",","."))
            if reg["width"]<=0 or reg["height"]<=0 or min(reg.values())<0 or not .5<=cool<=120: raise ValueError("Região ou cooldown inválido.")
        except Exception as e: messagebox.showerror("XP Counter",str(e)); return
        self.stop_ocr.clear(); self.ocr_running=True; self.ocr_label.config(text="OCR em execução"); self.refresh()
        threading.Thread(target=self.ocr_loop,args=(reg,cool),daemon=True).start(); self.log("XP Counter iniciado.")
    def ocr_loop(self,reg,cool):
        try:
            if os.environ.get("TESSERACT_CMD"): pytesseract.pytesseract.tesseract_cmd=os.environ["TESSERACT_CMD"]
            url=self.cfg["api_url"].rstrip("/")+"/api/xp"; key=self.cfg["api_key"]
            armed=True; blank=None; last=0
            with mss.MSS() as sct:
                while not self.stop_ocr.is_set():
                    shot=sct.grab(reg); img=Image.frombytes("RGB",shot.size,shot.rgb)
                    raw=pytesseract.image_to_string(img,config="--psm 6").upper()
                    match=re.search(r"\+\s*(\d{1,6})\s*(?:EXP|EX[P]?|EP)?",raw)
                    now=time.time()
                    if match:
                        xp=int(match.group(1))
                        if armed and now-last>=cool:
                            resp=requests.post(url,headers={"Authorization":"Bearer "+key},
                                json={"xp":xp,"event_id":str(uuid.uuid4())},timeout=8); resp.raise_for_status()
                            last=now; armed=False; self.root.after(0,lambda n=xp:self.add_xp(n))
                        blank=None
                    else:
                        if blank is None: blank=now
                        elif now-blank>=1: armed=True
                    self.stop_ocr.wait(.25)
        except Exception as e:
            if not self.closing:self.root.after(0,lambda m=str(e):messagebox.showerror("XP Counter",m))
        finally:
            if not self.closing:self.root.after(0,self.ocr_finished)
    def add_xp(self,n):
        self.total+=n; self.events+=1; self.xpsum.config(text=f"XP desta sessão: {self.total:,} | Eventos: {self.events}".replace(",",".")); self.log(f"+{n} EXP enviado ao painel.")
    def end_ocr(self):
        self.stop_ocr.set(); self.ocr_running=False; self.ocr_label.config(text="OCR parado"); self.refresh(); self.log("XP Counter parado.")
    def ocr_finished(self):
        if self.ocr_running and self.stop_ocr.is_set(): self.end_ocr()
    def refresh(self):
        self.summary.config(text=f"Macro: {'ativo' if self.macro_running else 'parado'} | OCR: {'ativo' if self.ocr_running else 'parado'}")
    def save_prefs(self):
        try:
            data={"actions":{n:{"enabled":e.get(),"key":k.get(),"interval":d.get()} for n,(e,k,d) in self.actions.items()},
                  "capture":{k:int(v.get()) for k,v in self.region.items()},"cooldown":float(self.cooldown.get())}
            PREFS.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf-8")
            if self.cfg:
                self.cfg["capture"]=data["capture"]; self.cfg["cooldown"]=data["cooldown"]
                AGENT_CONFIG.write_text(json.dumps(self.cfg,indent=2,ensure_ascii=False),encoding="utf-8")
            self.log("Configurações salvas."); messagebox.showinfo("V4","Configurações salvas.")
        except Exception as e: messagebox.showerror("Salvar",str(e))
    def load_prefs(self):
        if not PREFS.exists():return
        try:
            data=json.loads(PREFS.read_text(encoding="utf-8"))
            for n,(e,k,d) in self.actions.items():
                s=data.get("actions",{}).get(n,{})
                e.set(s.get("enabled",e.get())); k.set(s.get("key",k.get())); d.set(s.get("interval",d.get()))
            for k,v in data.get("capture",{}).items():
                if k in self.region:self.region[k].set(str(v))
            self.cooldown.set(str(data.get("cooldown",self.cooldown.get())))
        except Exception:self.log("Preferências anteriores não puderam ser carregadas.")
    def close(self):
        self.closing=True; self.stop_macro.set(); self.stop_ocr.set()
        try: keyboard.unhook_all_hotkeys()
        except Exception: pass
        self.root.destroy()

if __name__=="__main__":
    root=tk.Tk(); App(root); root.mainloop()
