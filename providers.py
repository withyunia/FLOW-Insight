"""Explicit provider routing. Never switches providers or bills automatically."""
PROVIDERS = {
    'Groq': ('https://api.groq.com/openai/v1', 'openai/gpt-oss-120b', 'https://console.groq.com/keys'),
    'Gemini': ('https://generativelanguage.googleapis.com/v1beta/openai/', 'gemini-3.5-flash-lite', 'https://aistudio.google.com/apikey'),
    'OpenRouter': ('https://openrouter.ai/api/v1', 'openrouter/free', 'https://openrouter.ai/keys'),
    'OpenAI': ('https://api.openai.com/v1', 'gpt-4o-mini', 'https://platform.openai.com/api-keys'),
}


def client_options(provider, key, model, allow_paid=False):
    url, default, _ = PROVIDERS[provider]
    if not key.strip() or not model.strip():
        raise ValueError('API 키와 모델 ID를 입력하세요.')
    if provider == 'OpenAI' and not allow_paid:
        raise ValueError('OpenAI는 유료입니다. 사용 동의가 필요합니다.')
    if provider == 'OpenRouter' and model.strip() != 'openrouter/free' and not model.strip().endswith(':free'):
        raise ValueError('OpenRouter는 무료 모델만 허용합니다.')
    if provider == 'Groq' and not key.strip().startswith('gsk_'):
        raise ValueError('Groq 키(gsk_로 시작)를 입력하세요.')
    return dict(api_key=key.strip(), base_url=url, timeout=45, max_retries=0)


def error_message(exc):
    # Never display raw provider responses or credentials.
    status = getattr(exc, 'status_code', None)
    if status == 401: return 'API 키 인증 실패. 제공처와 키를 확인하세요.'
    if status == 403: return '접근 권한 또는 무료 플랜 자격을 확인하세요.'
    if status == 429: return '요청 한도 또는 잔액 부족. 잠시 후 다시 시도하거나 다른 무료 제공처를 선택하세요.'
    if status == 402: return '결제 또는 잔액 관련 오류. 무료 계정과 모델을 확인하세요.'
    if status == 404: return '모델을 찾을 수 없습니다. 해당 제공처의 모델 ID를 확인하세요.'
    if status == 400: return '모델 또는 도구 호출 형식이 호환되지 않습니다. 다른 모델을 선택하세요.'
    return f'연결 실패 ({type(exc).__name__}). 네트워크 및 설정을 확인하세요.'
