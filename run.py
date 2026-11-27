import os
from dotenv import load_dotenv
load_dotenv()
from app import create_app

env = os.environ.get('FLASK_ENV', 'development')
app = create_app(env)

if __name__ == '__main__':
    app.run(debug=(env == 'development'))
