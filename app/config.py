import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-in-prod')

    # MongoDB Atlas
    MONGODB_SETTINGS = {
        'host': os.environ.get('MONGO_URI', 'mongodb://localhost:27017/launchpad_db'),
    }

    # Auth0
    AUTH0_DOMAIN = os.environ.get('AUTH0_DOMAIN', '')
    AUTH0_CLIENT_ID = os.environ.get('AUTH0_CLIENT_ID', '')
    AUTH0_CLIENT_SECRET = os.environ.get('AUTH0_CLIENT_SECRET', '')

    # AI
    ANTHROPIC_ENABLED = os.environ.get('ANTHROPIC_ENABLED', 'true').lower() in ('1', 'true', 'yes', 'on')
    ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY')
    ANTHROPIC_MODEL = 'claude-sonnet-4-6'
    AI_FALLBACK_ENABLED = os.environ.get('AI_FALLBACK_ENABLED', 'true').lower() in ('1', 'true', 'yes', 'on')
    BACKUP_AI_PROVIDER = os.environ.get('BACKUP_AI_PROVIDER', 'openrouter').lower()
    BACKUP_AI_API_KEY = os.environ.get('BACKUP_AI_API_KEY') or os.environ.get('HUGGINGFACE_API_KEY')
    BACKUP_AI_MODEL = os.environ.get('BACKUP_AI_MODEL', 'openai/gpt-4o-mini')
    BACKUP_AI_BASE_URL = os.environ.get('BACKUP_AI_BASE_URL', 'https://openrouter.ai/api/v1')
    BACKUP_AI_TIMEOUT_SECONDS = int(os.environ.get('BACKUP_AI_TIMEOUT_SECONDS', '60'))
    BACKUP_AI_HTTP_REFERER = os.environ.get('BACKUP_AI_HTTP_REFERER')
    BACKUP_AI_APP_NAME = os.environ.get('BACKUP_AI_APP_NAME', 'LaunchPad')
    LOCAL_AI_MODEL_ID = os.environ.get('LOCAL_AI_MODEL_ID', 'TinyLlama/TinyLlama-1.1B-Chat-v1.0')
    CHATBOT_HISTORY_LIMIT = int(os.environ.get('CHATBOT_HISTORY_LIMIT', '6'))
    CHATBOT_MAX_TOKENS_COLLECTION = int(os.environ.get('CHATBOT_MAX_TOKENS_COLLECTION', '160'))
    CHATBOT_MAX_TOKENS_EXTRACT = int(os.environ.get('CHATBOT_MAX_TOKENS_EXTRACT', '256'))
    CHATBOT_MAX_TOKENS_SUGGESTION = int(os.environ.get('CHATBOT_MAX_TOKENS_SUGGESTION', '220'))
    CHATBOT_MAX_TOKENS_DOC_EXTRACT = int(os.environ.get('CHATBOT_MAX_TOKENS_DOC_EXTRACT', '420'))

    # Gemini (primary AI provider)
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-2.0-flash')

    # ElevenLabs TTS
    ELEVENLABS_API_KEY = os.environ.get('ELEVENLABS_API_KEY')
    ELEVENLABS_VOICE_ID = os.environ.get('ELEVENLABS_VOICE_ID')
    CHATBOT_ADVISOR_MAX_WORDS = int(os.environ.get('CHATBOT_ADVISOR_MAX_WORDS', '20'))

    # Stripe
    STRIPE_PUBLISHABLE_KEY = os.environ.get('STRIPE_PUBLISHABLE_KEY')
    STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY')
    STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET')

    # Solana
    SOLANA_RPC_URL = os.environ.get('SOLANA_RPC_URL', 'https://api.mainnet-beta.solana.com')
    SOLANA_WALLET_ADDRESS = os.environ.get('SOLANA_WALLET_ADDRESS')

    # External APIs
    UNSPLASH_ACCESS_KEY = os.environ.get('UNSPLASH_ACCESS_KEY')
    NEWS_API_KEY = os.environ.get('NEWS_API_KEY')
    GOOGLE_PLACES_API_KEY = os.environ.get('GOOGLE_PLACES_API_KEY')

    # S3-compatible storage
    S3_BUCKET_NAME = os.environ.get('S3_BUCKET_NAME', 'launchpad-media')
    S3_REGION = os.environ.get('S3_REGION', 'us-east-1')
    S3_ACCESS_KEY = os.environ.get('S3_ACCESS_KEY')
    S3_SECRET_KEY = os.environ.get('S3_SECRET_KEY')
    S3_ENDPOINT_URL = os.environ.get('S3_ENDPOINT_URL') or None  # None = use AWS default

    # Scheduler
    SCHEDULER_ENABLED = os.environ.get('SCHEDULER_ENABLED', 'true').lower() in ('1', 'true', 'yes', 'on')

    # File upload limits
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    ALLOWED_DOCUMENT_EXTENSIONS = {'pdf', 'docx'}
    ALLOWED_IMAGE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig,
}
