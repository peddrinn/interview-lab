import os
class Maritaca:
    def __init__(self, cfg):
        from openai import OpenAI
        key = os.getenv('MARITACA_API_KEY')
        if not key: raise ValueError('Preencha MARITACA_API_KEY no .env')
        self.client = OpenAI(api_key=key, base_url=cfg['base_url'], timeout=cfg['timeout'], max_retries=0)
        self.model = cfg['model']
    def ask(self, messages):
        r = self.client.chat.completions.create(model=self.model, messages=messages, temperature=0.4, max_tokens=250)
        result = (r.choices[0].message.content or '').strip()
        if not result: raise RuntimeError('Resposta vazia da API')
        return result
