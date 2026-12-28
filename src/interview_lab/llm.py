from .config import ROOT
from .preferences import get_api_key
class Maritaca:
    def __init__(self, cfg):
        from openai import OpenAI
        key = get_api_key(ROOT)
        if not key: raise ValueError('Informe sua chave Maritaca em Configurações.')
        self.client = OpenAI(api_key=key, base_url=cfg['base_url'], timeout=cfg['timeout'], max_retries=0)
        self.model = cfg['model']
    def ask(self, messages):
        r = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0.4, max_tokens=250)
        result = (r.choices[0].message.content or '').strip()
        if not result: raise RuntimeError('Resposta vazia da API')
        return result
