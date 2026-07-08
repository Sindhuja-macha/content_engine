import requests, os
from dotenv import load_dotenv
load_dotenv()
key = os.getenv('OPENROUTER_API_KEY')
models = [
    'google/gemma-4-26b-a4b-it:free',
    'google/gemma-4-31b-it:free',
    'openai/gpt-oss-20b:free',
    'nousresearch/hermes-3-llama-3.1-405b:free',
    'meta-llama/llama-3.2-3b-instruct:free',
]
for model in models:
    resp = requests.post(
        'https://openrouter.ai/api/v1/chat/completions',
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
        json={'model': model, 'messages': [{'role': 'user', 'content': 'Say: OK'}], 'max_tokens': 5},
        timeout=20
    )
    data = resp.json()
    choices = data.get('choices', [])
    if choices:
        content = choices[0]['message']['content']
        print('PASS:', model, '->', content[:50])
        break
    else:
        print('FAIL:', model, '->', str(data)[:120])
