class Speech:
    def __init__(self, cfg):
        self.cfg=cfg; self.engine=None
    def speak(self, text, language, voice):
        import sounddevice as sd
        if self.engine is None:
            from kokoro_onnx import Kokoro
            self.engine=Kokoro(self.cfg['model'],self.cfg['voices'])
        samples, rate=self.engine.create(text,voice=voice,speed=1.0,lang='en-us' if language=='en' else 'pt-br')
        sd.play(samples,rate); sd.wait()
