"""Tkinter interview loop: TTS, manual recording, local STT, reviewed answer."""
import queue
import threading
import time
import tkinter as tk
import os
import sys
import subprocess
from tkinter import ttk, filedialog, messagebox

from .config import ROOT, settings, load_plan
from .preferences import get_api_key, save_preferences, stt_preferences
from .paths import private_sessions_dir
from .llm import Maritaca
from .tts import Speech
from .session import Session
from .interviewer import messages
from .recorder import Recorder
from .stt import AdaptiveStt

DEFAULT_STT = {
    'backend': 'auto', 'model': 'models/ggml-small-q5_1.bin',
    'vulkan_device': 'auto', 'gpu_name': '',
    'threads': 2, 'timeout': 600, 'max_record_seconds': 300,
    'device': '',
}


class App:
    def __init__(self, root):
        self.root = root
        root.title('Interview Lab')
        root.geometry('820x720')
        root.minsize(640, 580)
        self.cfg = settings()
        self.base_stt_cfg = {**DEFAULT_STT, **self.cfg.get('stt', {})}
        self.stt_cfg = stt_preferences(self.base_stt_cfg)
        self.speech = Speech(self.cfg['tts'])
        self.events = queue.Queue()
        self.session = None
        self.busy = False
        self.audio = False
        self.transcribing = False
        self.generation = 0
        self.recorder = None
        self.engine = None
        self.last_recording = None
        self.stt_error = ''
        self.path = tk.StringVar(value=str(ROOT/'interviews/example_en.json'))
        self.lang = tk.StringVar(value='en')
        self.voice = tk.StringVar()
        self.duration = tk.StringVar(value='20')
        self.status = tk.StringVar(value='Pronto')
        self.clock = tk.StringVar(value='00:00')

        frame = ttk.Frame(root, padding=16)
        frame.pack(fill='both', expand=True)
        header = ttk.Frame(frame)
        header.pack(fill='x')
        ttk.Label(header, text='Interview Lab', font=('Sans', 20)).pack(side='left')
        self.settings_button = ttk.Button(header, text='Configurações', command=self.open_settings)
        self.settings_button.pack(side='right')
        ttk.Button(header, text='Abrir sessões', command=self.open_sessions).pack(side='right', padx=8)
        self.backend_label = tk.StringVar(value=self.backend_summary())
        ttk.Label(frame, textvariable=self.backend_label).pack(anchor='w')
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=8)
        self.plan_entry = ttk.Entry(row, textvariable=self.path)
        self.plan_entry.pack(side='left', fill='x', expand=True)
        self.choose_button = ttk.Button(row, text='Importar JSON', command=self.choose)
        self.choose_button.pack(side='left')

        row = ttk.Frame(frame)
        row.pack(fill='x')
        self.language = ttk.Combobox(row, textvariable=self.lang, values=['en','pt-BR'],
                                     state='readonly', width=8)
        self.language.pack(side='left')
        self.language.bind('<<ComboboxSelected>>', self.voices)
        self.voicebox = ttk.Combobox(row, textvariable=self.voice, state='readonly', width=15)
        self.voicebox.pack(side='left', padx=8)
        self.voices()
        ttk.Label(row, text='Minutos:').pack(side='left')
        self.minutes = ttk.Entry(row, textvariable=self.duration, width=5)
        self.minutes.pack(side='left')
        ttk.Label(row, textvariable=self.clock).pack(side='right')

        row = ttk.Frame(frame)
        row.pack(fill='x', pady=8)
        self.start = ttk.Button(row, text='Iniciar entrevista', command=self.begin)
        self.start.pack(side='left')
        self.end = ttk.Button(row, text='Encerrar', command=self.finish)
        self.end.pack(side='right')
        ttk.Label(frame, text='Entrevistador').pack(anchor='w')
        self.question = tk.Text(frame, height=6, wrap='word', state='disabled')
        self.question.pack(fill='x')
        self.repeat = ttk.Button(frame, text='Repetir pergunta', command=self.replay)
        self.repeat.pack(anchor='w', pady=4)

        row = ttk.Frame(frame)
        row.pack(fill='x', pady=(6, 3))
        self.record = ttk.Button(row, text='Gravar resposta (F8)', command=self.toggle_record)
        self.record.pack(side='left')
        self.retry_stt = ttk.Button(row, text='Tentar transcrição', command=self.retry_transcription)
        self.retry_stt.pack(side='left', padx=6)
        ttk.Label(row, text='Microfone local · Whisper').pack(side='right')
        ttk.Label(frame, text='Sua resposta — revise a transcrição ou digite manualmente').pack(anchor='w')
        self.answer = tk.Text(frame, height=8, wrap='word')
        self.answer.pack(fill='both', expand=True)
        row = ttk.Frame(frame)
        row.pack(fill='x', pady=8)
        self.submit = ttk.Button(row, text='Enviar resposta', command=self.send)
        self.submit.pack(side='left')
        self.retry = ttk.Button(row, text='Tentar pergunta novamente', command=self.request)
        self.retry.pack(side='left', padx=6)
        ttk.Label(frame, textvariable=self.status, wraplength=730).pack(anchor='w')
        root.bind('<KeyRelease-F8>', self._record_shortcut)
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.refresh()
        root.after(100, self.poll)
        if not get_api_key(ROOT):
            root.after_idle(self.open_settings)

    def backend_summary(self):
        labels = {'auto': 'Automático (GPU Vulkan ou CPU)', 'vulkan': 'GPU Vulkan', 'cpu': 'CPU'}
        return 'Reconhecimento de voz: ' + labels.get(self.stt_cfg.get('backend'), 'Automático')

    def open_settings(self):
        if self.session:
            return
        dialog = tk.Toplevel(self.root)
        dialog.title('Configurações')
        dialog.transient(self.root)
        dialog.resizable(False, False)
        form = ttk.Frame(dialog, padding=18)
        form.pack(fill='both', expand=True)
        ttk.Label(form, text='Chave da API Maritaca').pack(anchor='w')
        env_override = bool(os.environ.get('MARITACA_API_KEY', '').strip())
        caption = ('Variável de ambiente ativa; ela tem prioridade.' if env_override
                   else 'Chave já configurada. Deixe vazio para manter.' if get_api_key(ROOT)
                   else 'Insira sua própria chave para começar.')
        ttk.Label(form, text=caption, wraplength=360).pack(anchor='w', pady=(2, 5))
        key = tk.StringVar()
        entry = ttk.Entry(form, textvariable=key, show='*', width=42)
        entry.pack(fill='x')
        ttk.Label(form, text='A chave é armazenada localmente, sem criptografia.').pack(anchor='w', pady=(2, 12))
        ttk.Label(form, text='Processamento de voz').pack(anchor='w')
        choices = {'Automático (preferir GPU)': 'auto', 'GPU Vulkan (sem fallback)': 'vulkan', 'CPU': 'cpu'}
        initial = next((label for label, mode in choices.items()
                        if mode == self.stt_cfg.get('backend')), next(iter(choices)))
        mode = tk.StringVar(value=initial)
        ttk.Combobox(form, textvariable=mode, values=list(choices), state='readonly', width=34).pack(fill='x', pady=(3, 6))
        ttk.Label(form, text='Automático usa CPU caso não encontre uma GPU Vulkan funcional. GPU exige o runner Vulkan instalado.',
                  wraplength=360).pack(anchor='w')
        def save():
            changes = {'backend': choices[mode.get()]}
            if key.get().strip():
                changes['api_key'] = key.get().strip()
            try:
                save_preferences(changes)
                self.stt_cfg = stt_preferences(self.base_stt_cfg)
                self.backend_label.set(self.backend_summary())
                self.status.set('Configurações salvas.')
                dialog.destroy()
            except Exception as exc:
                messagebox.showerror('Erro ao salvar', str(exc), parent=dialog)
        buttons = ttk.Frame(form)
        buttons.pack(fill='x', pady=(12, 0))
        ttk.Button(buttons, text='Cancelar', command=dialog.destroy).pack(side='right')
        ttk.Button(buttons, text='Salvar', command=save).pack(side='right', padx=6)
        dialog.grab_set()
        entry.focus_set()

    def open_sessions(self):
        path = private_sessions_dir()
        try:
            if sys.platform == 'win32':
                os.startfile(str(path))
            else:
                subprocess.Popen(['xdg-open', str(path)])
        except OSError as exc:
            messagebox.showinfo('Sessões', str(path)+'\n'+str(exc))

    @property
    def recording(self):
        return self.recorder is not None and self.recorder.active

    @property
    def pending_question(self):
        return self.session is not None and (not self.session.turns or self.session.turns[-1]['role']=='user')

    @property
    def ready(self):
        return self.session is not None and not (self.busy or self.audio or self.recording or self.transcribing)

    @property
    def stt_available(self):
        return self.engine is not None and self.recorder is not None and self.engine.available()

    def voices(self, *_):
        v = ['af_heart','am_adam','af_bella'] if self.lang.get()=='en' else ['pf_dora','pm_alex','pm_santa']
        self.voicebox.configure(values=v)
        self.voice.set(v[0])

    def choose(self):
        if self.session:
            return
        p = filedialog.askopenfilename(filetypes=[('JSON','*.json')])
        if p:
            self.path.set(p)

    def refresh(self):
        active = self.session is not None
        ready = self.ready
        can_record = ready and not self.pending_question and self.stt_available
        states = [
            (self.start, not active and not self.audio),
            (self.settings_button, not active),
            (self.submit, ready and not self.pending_question),
            (self.retry, ready and self.pending_question),
            (self.repeat, ready and not self.pending_question),
            (self.record, self.recording or can_record),
            (self.retry_stt, can_record and self.last_recording is not None),
            (self.end, active and not self.recording and not self.transcribing),
            (self.choose_button, not active),
            (self.plan_entry, not active),
        ]
        for widget, enabled in states:
            widget.configure(state='normal' if enabled else 'disabled')
        self.record.configure(text='Finalizar gravação (F8)' if self.recording else 'Gravar resposta (F8)')
        for widget in (self.language, self.voicebox):
            widget.configure(state='disabled' if active else 'readonly')
        self.minutes.configure(state='disabled' if active else 'normal')

    def begin(self):
        if self.session or self.audio:
            return
        try:
            plan = load_plan(self.path.get())
            duration = int(self.duration.get())
            if not 1 <= duration <= 180:
                raise ValueError('Duração deve ser de 1 a 180 minutos.')
            if not get_api_key(ROOT):
                self.open_settings()
                return
            self.llm = Maritaca(self.cfg['llm'])
            self.stt_error = ''
            try:
                self.recorder = Recorder(self.stt_cfg.get('device'), self.stt_cfg.get('max_record_seconds',300))
                self.engine = AdaptiveStt(self.stt_cfg)
                if not self.engine.available():
                    self.stt_error = 'STT não configurado; execute o instalador (README). Entrada manual disponível.'
            except Exception as exc:
                self.recorder = self.engine = None
                self.stt_error = f'STT indisponível: {exc}'
            self.session = Session(plan, self.lang.get(), duration)
            self.started = time.monotonic()
            self.limit = duration*60
            self.generation += 1
            self.answer.delete('1.0','end')
            self.last_recording = None
            self.show('')
            self.request()
        except Exception as exc:
            if self.engine:
                self.engine.close()
                self.engine = None
            messagebox.showerror('Erro', str(exc))

    def show(self, text):
        self.question.configure(state='normal')
        self.question.delete('1.0','end')
        self.question.insert('1.0',text)
        self.question.configure(state='disabled')

    def request(self):
        if not self.ready or not self.pending_question:
            return
        if time.monotonic()-self.started >= self.limit:
            self.finish()
            return
        payload = messages(self.session.data['plan'], self.lang.get(), list(self.session.turns),
                           max(0, (self.limit-time.monotonic()+self.started)/60))
        gen, llm = self.generation, self.llm
        self.busy = True
        self.status.set('Gerando pergunta...')
        self.refresh()

        def work():
            try:
                self.events.put(('question',gen,llm.ask(payload)))
            except Exception as exc:
                self.events.put(('error',gen,str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def send(self):
        if not self.ready or self.pending_question:
            return
        text = self.answer.get('1.0','end').strip()
        if not text:
            return
        if self.last_recording is not None and not messagebox.askyesno(
                'Áudio não transcrito', 'Enviar o texto atual e descartar a gravação não transcrita?'):
            return
        try:
            self.session.add('user',text)
        except Exception as exc:
            messagebox.showerror('Não foi possível salvar',str(exc))
            return
        self.last_recording = None
        self.answer.delete('1.0','end')
        self.request()

    def replay(self):
        if not self.ready or self.pending_question:
            return
        text = self.question.get('1.0','end').strip()
        lang,voice,gen = self.lang.get(), self.voice.get(), self.generation
        self.audio = True
        self.status.set('Reproduzindo...')
        self.refresh()

        def work():
            try:
                self.speech.speak(text,lang,voice)
                self.events.put(('audio',gen,''))
            except Exception as exc:
                self.events.put(('audio',gen,str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def _record_shortcut(self, event):
        self.toggle_record()
        return 'break'

    def toggle_record(self):
        if self.recording:
            self.stop_recording()
            return
        if not self.ready or self.pending_question or not self.stt_available:
            return
        if self.last_recording is not None and not messagebox.askyesno(
                'Áudio não transcrito', 'Descartar a gravação anterior e gravar novamente?'):
            return
        try:
            self.recorder.start()
            self.last_recording = None
            self.status.set('Gravando… pressione F8 ou Finalizar gravação quando concluir.')
        except Exception as exc:
            self.status.set(f'Erro ao abrir microfone: {exc}. Você pode digitar a resposta.')
        self.refresh()

    def stop_recording(self):
        if not self.recording:
            return
        try:
            clip = self.recorder.stop()
            if clip.seconds < 0.5:
                self.status.set('Gravação muito curta. Tente novamente.')
            else:
                self.last_recording = clip
                self.start_transcription(clip)
        except Exception as exc:
            self.status.set(f'Erro de captura: {exc}. Tente gravar novamente.')
        self.refresh()

    def retry_transcription(self):
        if self.ready and not self.pending_question and self.last_recording is not None:
            self.start_transcription(self.last_recording)

    def start_transcription(self, recording):
        if self.transcribing or not self.engine:
            return
        self.transcribing = True
        gen, engine, lang = self.generation, self.engine, self.lang.get()
        self.status.set(f'Transcrevendo {recording.seconds:.1f} s de áudio localmente…')
        self.refresh()

        def work():
            try:
                result = engine.transcribe(recording.pcm, lang)
                self.events.put(('stt',gen,(result,recording.warning)))
            except Exception as exc:
                self.events.put(('stt_error',gen,str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        while True:
            try:
                kind,gen,value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind=='audio':
                self.audio = False
            if gen!=self.generation or not self.session:
                continue
            if kind=='question':
                self.busy = False
                try:
                    self.session.add('assistant',value)
                except Exception as exc:
                    self.status.set(f'Erro ao salvar pergunta: {exc}')
                    continue
                self.show(value)
                self.replay()
            elif kind=='error':
                self.busy = False
                self.status.set('Erro API: '+value+' — tente novamente.')
            elif kind=='audio':
                status = 'Erro de áudio: '+value if value else 'Sua vez. Grave (F8) ou digite sua resposta.'
                if self.stt_error:
                    status += ' '+self.stt_error
                self.status.set(status)
                self.answer.focus_set()
            elif kind=='stt':
                self.transcribing = False
                result, warning = value
                if not result.text:
                    self.status.set('Nenhuma fala reconhecida. Tente transcrever novamente, gravar ou digitar.')
                else:
                    prior = self.answer.get('1.0','end').strip()
                    if prior:
                        self.answer.insert('end-1c',' ')
                    self.answer.insert('end-1c',result.text)
                    self.last_recording = None
                    note = f'Transcrição em {result.infer_s:.1f} s ({result.backend or "STT local"}). Revise e envie.'
                    if warning:
                        note += f' Aviso de captura: {warning}'
                    self.status.set(note)
                self.answer.focus_set()
            elif kind=='stt_error':
                self.transcribing = False
                self.status.set(f'Erro STT: {value} — áudio preservado em memória. Tente novamente ou digite.')
                self.answer.focus_set()

        if self.session:
            elapsed = int(time.monotonic()-self.started)
            self.clock.set(f'{elapsed//60:02}:{elapsed%60:02}'+
                           (' · tempo atingido' if elapsed>=self.limit else ''))
        if self.recording:
            self.status.set(f'Gravando {self.recorder.elapsed:.1f} s — pressione F8 para terminar.')
            if self.recorder.limit_reached:
                self.stop_recording()
        self.refresh()
        self.root.after(100,self.poll)

    def finish(self, force=False):
        if not self.session:
            return True
        if not force and (self.recording or self.transcribing):
            return False
        if not force and self.last_recording is not None and not messagebox.askyesno(
                'Áudio não transcrito', 'Encerrar e descartar a gravação não transcrita?'):
            return False
        draft = self.answer.get('1.0','end').strip()
        try:
            if draft and self.session.turns and self.session.turns[-1]['role']=='assistant':
                self.session.add('user',draft)
            self.session.finish()
        except Exception as exc:
            messagebox.showerror('Não foi possível salvar a sessão',str(exc))
            return False
        path = self.session.path
        self.session = None
        self.generation += 1
        self.busy = False
        self.transcribing = False
        self.last_recording = None
        if self.recorder:
            try:
                self.recorder.cancel()
            except Exception:
                pass
        if self.engine:
            self.engine.close()
        self.engine = self.recorder = None
        self.status.set('Salvo: '+str(path)+'.md / .json')
        self.answer.delete('1.0','end')
        self.refresh()
        return True

    def close(self):
        if self.session:
            if (self.recording or self.transcribing or self.last_recording is not None):
                if not messagebox.askyesno('Encerrar','A gravação em andamento ou não transcrita será descartada. Encerrar?'):
                    return
            if not self.finish(force=True):
                return
        self.root.destroy()
