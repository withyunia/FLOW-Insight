import unittest
from providers import PROVIDERS, client_options, error_message

class ProviderTests(unittest.TestCase):
    def test_endpoints(self):
        for name, (url, model, _) in PROVIDERS.items():
            key = 'gsk_example' if name == 'Groq' else 'test_key'
            self.assertEqual(client_options(name, key, model, True)['base_url'], url)
    def test_openai_consent(self):
        with self.assertRaises(ValueError): client_options('OpenAI', 'key', 'gpt-4o-mini')
    def test_free_router(self):
        with self.assertRaises(ValueError): client_options('OpenRouter', 'key', 'paid/model')
        self.assertTrue(client_options('OpenRouter', 'key', 'openrouter/free'))
    def test_missing_key(self):
        with self.assertRaises(ValueError): client_options('Gemini', '', 'model')
    def test_wrong_groq_key(self):
        with self.assertRaises(ValueError): client_options('Groq', 'sk-example', 'model')
    def test_error_redaction(self):
        self.assertNotIn('secret_key', error_message(Exception('secret_key')))
