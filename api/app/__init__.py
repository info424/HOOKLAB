from .config import load_env

load_env()  # api/.env -> os.environ before any module reads its settings
