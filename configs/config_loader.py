import yaml
import os


class ConfigLoader:
    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def load(self, path="configs/config.yaml"):
        if self._config is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            full_path = os.path.join(base_dir, path)
            with open(full_path, 'r') as f:
                self._config = yaml.safe_load(f)
        return self._config

    @property
    def config(self):
        if self._config is None:
            self.load()
        return self._config

    def get(self, *keys, default=None):
        val = self._config
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k, default)
            else:
                return default
        return val


def get_config():
    loader = ConfigLoader()
    return loader.load()
