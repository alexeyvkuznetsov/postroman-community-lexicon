"""Shared settings, input verification and output helpers."""
from pathlib import Path
import hashlib, json, platform, importlib.metadata
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT/'data/input_manifest.json').read_text(encoding='utf-8'))
TARGETS = pd.read_csv(ROOT/'data/target_lemmas.csv').lemma.tolist()
CORE = pd.read_csv(ROOT/'data/target_lemmas.csv').query('role == "core"').lemma.tolist()
MARKERS = pd.read_csv(ROOT/'data/diagnostic_lemmas.csv').lemma.tolist()
SOURCE = ROOT  # All inputs are local to this repository.
SEED = 42

def require(ok, message):
    if not ok: raise ValueError(message)

def sha256(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()

def checked(path, expected):
    path = Path(path)
    require(path.is_file(), f'File not found: {path}')
    require(sha256(path)==expected, f'Checksum mismatch: {path}')
    return path

def verify_design():
    for p,h in MANIFEST['design_files'].items(): checked(ROOT/p,h)

def source_file(source, relative):
    # The original training reports are provenance, not outputs of this project.
    local = Path('data/provenance') / Path(relative).name if relative in ('results/model_selection.csv', 'results/training_log.csv') else Path(relative)
    return checked(Path(source)/local,MANIFEST['source_files'][relative])

def output(stage):
    p=ROOT/'results'/stage
    require(not p.exists() or not any(p.iterdir()), f'Output directory is not empty: {p}. Archive prior results and remove this directory before restarting the stage.')
    p.mkdir(parents=True,exist_ok=True); return p

def save(rows,path,columns=None):
    pd.DataFrame(rows,columns=columns).to_csv(path,index=False,encoding='utf-8-sig')

def report(path, **kw):
    versions={}
    for n in ('numpy','pandas','networkx','igraph','leidenalg','gensim','matplotlib'):
        try: versions[n]=importlib.metadata.version(n)
        except importlib.metadata.PackageNotFoundError: versions[n]=None
    Path(path).write_text(json.dumps(dict(python=platform.python_version(),versions=versions,**kw),ensure_ascii=False,indent=2),encoding='utf-8')
