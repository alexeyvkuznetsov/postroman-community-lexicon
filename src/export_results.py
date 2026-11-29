"""Private export of one complete stage; do not publish context archives."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from common import ROOT,require
import pandas as pd

def export(stage):
    p=ROOT/'results'/stage;require((p/'manifest.json').is_file(),f'No completed stage manifest: {stage}')
    if stage=='03_corpus':
        ctx=p/'contexts'; require((ctx/'sample_original.csv').is_file() and (ctx/'xml_status.csv').is_file(),'Complete XML recovery before exporting')
        a=pd.read_csv(ctx/'sample_lemmas.csv');b=pd.read_csv(ctx/'sample_original.csv');status=pd.read_csv(ctx/'xml_status.csv')
        require(a.sample_id.is_unique and b.sample_id.is_unique and set(a.sample_id)==set(b.sample_id) and (status.status=='verified').all(),'Incomplete XML recovery')
    out=ROOT/f'{stage}_results.zip'
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for f in sorted(p.rglob('*')):
            if f.is_file():z.write(f,f.relative_to(ROOT).as_posix())
    print('Private results archive:',out);return out
