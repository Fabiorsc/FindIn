import json
import sys
from pathlib import Path

# Determina o diretório base dinamicamente (Funciona em Debug, Run e .exe compilado)
if getattr(sys, 'frozen', False):
    # Diretório onde o executável .exe está localizado
    BASE_DIR = Path(sys.executable).parent
else:
    # Diretório raiz do projeto em ambiente de desenvolvimento (.py)
    BASE_DIR = Path(__file__).resolve().parents[0]

CONFIG_FILE = BASE_DIR / "config.json"
MAX_HISTORICO = 10

def carregar_historico():
    """Carrega o histórico de buscas a partir do config.json."""
    if not CONFIG_FILE.exists():
        return {"pastas": [], "termos": []}
    
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return {
                "pastas": dados.get("pastas", []),
                "termos": dados.get("termos", [])
            }
    except Exception:
        return {"pastas": [], "termos": []}

def salvar_busca(pasta, termo):
    """Salva a pasta e o termo pesquisados mantendo o limite de MAX_HISTORICO."""
    historico = carregar_historico()

    pastas = historico.get("pastas", [])
    termos = historico.get("termos", [])

    # Remove duplicadas e insere no topo
    if pasta in pastas:
        pastas.remove(pasta)
    pastas.insert(0, pasta)

    if termo in termos:
        termos.remove(termo)
    termos.insert(0, termo)

    dados = {
        "pastas": pastas[:MAX_HISTORICO],
        "termos": termos[:MAX_HISTORICO]
    }

    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=4)
    except Exception as e:
        print(f"Erro ao salvar histórico em {CONFIG_FILE}: {e}")

