rm -r .venv
cp -n configuration.yaml configuration.user.yaml
python3 -m venv .venv
./install_requirements.sh
deactivate
