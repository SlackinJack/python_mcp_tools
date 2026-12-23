from pathlib import Path
from ruamel.yaml import YAML
yaml = YAML()


path = Path(__file__).resolve().parent.parent / "configuration.user.yaml"


def get_config():
    with open(path) as f:
        config = yaml.load(f)
    return config


def parse_value(value):
    return yaml.load(value)


def set_config(configs):
    with open(path, "w") as f:
        yaml.dump(configs, f)
