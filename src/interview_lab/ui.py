import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import time, threading, queue
from .config import settings, load_plan
from .llm import Maritaca
from .tts import Speech
from .session import Session
from .interviewer import messages

class App:
    def __init__(self, root):
        self.root=root; root.title('Interview Lab'); root.geometry('780x650')
        self.cfg=settings(); self.speech=Speech(self.cfg['tts']); self.events=queue.Queue(); self.session=None; self.busy=False; self.audio=False; self.generation=0
        self.path=tk.StringVar(value='interviews/example_en.json'); self.lang=tk.StringVar(value='en'); self.voice=tk.StringVar(); self.duration=tk.StringVar(value='20'); self.status=tk.StringVar(value='Pronto'); self.clock=tk.StringVar(value='00:00')
        frame=ttk.Frame(root,padding=16); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Interview Lab',font=('Sans',20)).pack(anchor='w')
        row=ttk.Frame(frame); row.pack(fill='x',pady=8); ttk.Entry(row,textvariable=self.path).pack(side='left',fill='x',expand=True); ttk.Button(row,text='Importar JSON',command=self.choose).pack(side='left')
        row=ttk.Frame(frame); row.pack(fill='x'); self.language=ttk.Combobox(row,textvariable=self.lang,values=['en','pt-BR'],state='readonly',width=8); self.language.pack(side='left'); self.language.bind('<<ComboboxSelected>>',self.voices)
        self.voicebox=ttk.Combobox(row,textvariable=self.voice,state='readonly',width=15); self.voicebox.pack(side='left',padx=8); self.voices(); ttk.Label(row,text='Minutos:').pack(side='left'); self.minutes=ttk.Entry(row,textvariable=self.duration,width=5); self.minutes.pack(side='left'); ttk.Label(row,textvariable=self.clock).pack(side='right')
        self.start=ttk.Button(frame,text='Iniciar entrevista',command=self.begin); self.start.pack(anchor='w',pady=8)
        ttk.Label(frame,text='Entrevistador').pack(anchor='w'); self.question=tk.Text(frame,height=6,wrap='word',state='disabled'); self.question.pack(fill='x')
        self.repeat=ttk.Button(frame,text='Repetir pergunta',command=self.replay); self.repeat.pack(anchor='w',pady=4)
        ttk.Label(frame,text='Sua resposta — use o atalho do Arara neste campo').pack(anchor='w'); self.answer=tk.Text(frame,height=8,wrap='word'); self.answer.pack(fill='both',expand=True)
        row=ttk.Frame(frame); row.pack(fill='x',pady=8); self.submit=ttk.Button(row,text='Enviar resposta',command=self.send); self.submit.pack(side='left'); self.retry=ttk.Button(row,text='Tentar pergunta novamente',command=self.request); self.retry.pack(side='left'); self.end=ttk.Button(row,text='Encerrar',command=self.finish); self.end.pack(side='right'); ttk.Label(frame,textvariable=self.status,wraplength=720).pack(anchor='w'); self.refresh(); root.after(100,self.poll); root.protocol('WM_DELETE_WINDOW',self.close)
    def voices(self,*_):
        v=['af_heart','am_adam','af_bella'] if self.lang.get()=='en' else ['pf_dora','pm_alex','pm_santa']; self.voicebox.configure(values=v); self.voice.set(v[0])
    def choose(self):
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')]);
        if p: self.path.set(p)
    def refresh(self):
        active=self.session is not None; ready=active and not self.busy and not self.audio; pending=active and (not self.session.turns or self.session.turns[-1]['role']=='user')
        for w,on in [(self.start,not active and not self.audio),(self.submit,ready and not pending),(self.retry,ready and pending),(self.repeat,ready and not pending),(self.end,active)]: w.configure(state='normal' if on else 'disabled')
        for w in [self.language,self.voicebox]: w.configure(state='disabled' if active else 'readonly')
        self.minutes.configure(state='disabled' if active else 'normal')
    def begin(self):
        try:
            plan=load_plan(self.path.get()); duration=int(self.duration.get()); assert 1<=duration<=180,'Duração deve ser de 1 a 180 minutos'; self.llm=Maritaca(self.cfg['llm']); self.session=Session(plan,self.lang.get(),duration); self.started=time.monotonic(); self.limit=duration*60; self.generation+=1; self.answer.delete('1.0','end'); self.show(''); self.request()
        except Exception as e: messagebox.showerror('Erro',str(e))
    def show(self,text):
        self.question.configure(state='normal'); self.question.delete('1.0','end'); self.question.insert('1.0',text); self.question.configure(state='disabled')
    def request(self):
        if not self.session or self.busy: return
        if time.monotonic()-self.started>=self.limit: self.finish(); return
        payload=messages(self.session.data['plan'],self.lang.get(),list(self.session.turns),max(0,(self.limit-time.monotonic()+self.started)/60)); gen=self.generation; llm=self.llm; self.busy=True; self.status.set('Gerando pergunta...'); self.refresh()
        def work():
            try: self.events.put(('question',gen,llm.ask(payload)))
            except Exception as e: self.events.put(('error',gen,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def send(self):
        text=self.answer.get('1.0','end').strip()
        if not text: return
        self.session.add('user',text); self.answer.delete('1.0','end'); self.request()
    def replay(self):
        if self.audio or not self.session: return
        text=self.question.get('1.0','end').strip(); lang=self.lang.get(); voice=self.voice.get(); gen=self.generation; self.audio=True; self.refresh(); self.status.set('Reproduzindo...')
        def work():
            try: self.speech.speak(text,lang,voice); self.events.put(('audio',gen,''))
            except Exception as e: self.events.put(('audio',gen,str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        while not self.events.empty():
            kind,gen,value=self.events.get()
            if kind=='audio': self.audio=False
            if gen!=self.generation or not self.session: continue
            if kind=='question':
                self.busy=False; self.session.add('assistant',value); self.show(value); self.replay()
            elif kind=='error': self.busy=False; self.status.set('Erro API: '+value+' — tente novamente.')
            else: self.status.set('Erro de áudio: '+value if value else 'Sua vez.'); self.answer.focus_set()
        if self.session:
            elapsed=int(time.monotonic()-self.started); self.clock.set(f'{elapsed//60:02}:{elapsed%60:02}')
            if elapsed>=self.limit and not self.busy and not self.audio: self.status.set('Tempo atingido. Envie a última resposta ou encerre.')
        self.refresh(); self.root.after(100,self.poll)
    def finish(self):
        if not self.session: return
        draft=self.answer.get('1.0','end').strip()
        if draft and self.session.turns and self.session.turns[-1]['role']=='assistant': self.session.add('user',draft)
        self.session.finish(); path=self.session.path; self.session=None; self.generation+=1; self.busy=False; self.status.set('Salvo: '+str(path)+'.md / .json'); self.answer.delete('1.0','end'); self.refresh()
    def close(self):
        if self.session: self.finish()
        self.root.destroy()
