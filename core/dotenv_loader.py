from dotenv import load_dotenv
import os

# بارگذاری .env
load_dotenv()

# Export متغیرها (اختیاری)
API_KEY = os.getenv('TOOBIT_API_KEY')
SECRET_KEY = os.getenv('TOOBIT_SECRET_KEY')
