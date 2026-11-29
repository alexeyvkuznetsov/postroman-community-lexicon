"""Complete natio concordance for Bede HE and Cassiodorus Variae.
Place this file in the root of postroman-community-lexicon. No model or corpus
training required. Uses the existing verified XML reconstruction functions.
"""
from pathlib import Path
import sys
import hashlib
import json
import zipfile
from collections import defaultdict, Counter
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from common import pd, require, verify_design, source_file, sha256, save
from xml_contexts import recover, sentence_surfaces

GROUPS = {'Bede_Historia_ecclesiastica': 37, 'Cassiodorus_Variae': 16}
# Prior sample IDs and fingerprints are embedded from the original output archive.
PREVIOUS = {'146174_095_8226:1017:44': 'ef978aad07f793cc9ff52fe25680848e7a43936e5f154a46c50968b41d8f37dd',
 '146174_095_8226:1033:15': '0571c6f61193876ead1b5e36aa273e4079fa47380478f644eabc538de1881ad1',
 '146174_095_8226:1271:31': '6443e7a80adc1135dfe0adbd92d727692f0d5347a2a543a68641c7ec9b9c3a2e',
 '146174_095_8226:1331:40': '3dd9d766ecb508a2d5508b3dc63c75734f8d749298469791048e24e35bbac84d',
 '146174_095_8226:1434:6': 'ed0fd13628c4d79f40a37a87026601fba0dfdf58086a59a7b333c38b3d4f7b28',
 '146174_095_8226:18:11': '4bc5c714ad03e2f853e7b2ceb54fc98eddf37e7696cc8026c048cb3439addd5c',
 '146174_095_8226:2217:52': 'c54c922376de52d21c08a77e0034768b5bfc6d262613bc9bc86993868e4a2035',
 '146174_095_8226:2240:8': 'b9c9427264cc4cd549c94a540f44486cb329c4036ff61fdf6d2f0f5b80af40a5',
 '146174_095_8226:2602:3': 'c5989ccc348b10905ff3954fb449bf888d4218dd47f553880d7dc63083361680',
 '146174_095_8226:409:7': '69cfdcfc4479071b9863353b30394faf74160ea402199bd218d8ed2c29a4be50',
 '146174_095_8226:983:31': 'd4af27ef55080513d447df6be1fe6fc81b1a119aefeb030d09770ea37d356de7',
 '146174_095_8226:992:13': '5d2ae57de8e5f884b3b6025e966ea2e3160b66b4dbdd93ccc1637653cc4c4224',
 '23384076_bsb00000824_mgh_aa_12_063_ii_16_senatui_urbis_romae_theodericus_rex:20:12': 'f033bdb5e0ae391ca075336e1b3f40b4fcc0efdf9e3fa6d2a6d6a6bf57441ec6',
 '23384089_bsb00000824_mgh_aa_12_076_ii_29_adilae_v__s__comiti_theodericus_rex:2:34': 'ff58264b9335f1cb11e41538fd2c3140ba25845f25a43c5682b257271c11c985',
 '23384101_bsb00000824_mgh_aa_12_088_ii_41_luduin_regi_francorum_theodericus_rex:5:10': '9af2f3957e46261cbbd4a9efaa22f60ef02ceebd2ca739c5672f10e45137b223',
 '23384124_bsb00000824_mgh_aa_12_112_iii_23_colosseo_v__i__comiti_theodericus_rex:6:9': '539adba84e49edf84451f97cf76f71977498298622541b683ced03b0a4ca95e3',
 '23384202_bsb00000824_mgh_aa_12_190_iv_47_gudisal_saioni_theodericus_rex:6:22': 'b679d71c8c0037ea448e80dcc939a1a3903b8c36619a2cf6207c3d0fd3397937',
 '23384204_bsb00000824_mgh_aa_12_192_iv_49_universis_provincialibus_et_capillatis_defensoribus_et_curialibus_siscia_vel_savia_consistentibus_theodericus_rex:4:8': '99e1a5ecd98164e4dc4736fd42a8a1617652941067fcde4a3ad04c1838ca4dae',
 '23384351_bsb00000824_mgh_aa_12_269_vii_03_formula_comitivae_gothorum_per_singulas_civitates:3:5': 'e75c51f598298767193f50b322637893412ae44e37664581729f90beceb682ee',
 '23384431_bsb00000824_mgh_aa_12_374_ix_25_senatui_urbis_romae_athalaricus_rex:16:11': '4b5c8e12753259c129d6df0e1c62d8f8c39676dfdb7b4502ebdf26af42a39085',
 '23384453_bsb00000824_mgh_aa_12_325_viii_10_senatui_urbis_romae_athalaricus_rex:6:4': 'cb69b9ef51dcc0c886e2593c8b1ca0e24ce667a6b7023266d7fe0ba1ce9adfc6',
 '24338160_bsb00000824_mgh_aa_12_413_xi_01_senatui_urbis_romae_senator_ppo:41:4': '994cbbf0c2c8d854ea7efad030b6fc9e0bbe89531804728134faba7ede1478f4',
 '24338164_bsb00000824_mgh_aa_12_417_xi_05_ambrosio_v_______i_______agenti_vices_senator_ppo:18:17': '20953878cffcd8cb620c89aa0601ab7db6b5b42f783012078d2832e635d17a2d',
 '24338209_bsb00000824_mgh_aa_12_462_xii_09_paschasio_praefecto_annonae_senator_ppo:4:17': 'e0b35254401431cb21de353ef412e5e9d7602d64f4a5300cbc32f4efd184a374'}


def extract_document(path, m, rules, corrections, group, expected):
    n = int(m.sequences)
    lines, digest, actual_n = recover(path, rules, set(range(1, n+1)), corrections)
    require(actual_n == n and digest == m.pos_sha256,
            f'POS reconstruction differs: {m.id}')
    plain = {i: ' '.join(t.rsplit('@',1)[0] for t in lines[i]['tokens'])
             for i in range(1,n+1)}
    plain_hash = hashlib.sha256(''.join(plain[i]+'\n' for i in range(1,n+1)).encode()).hexdigest()
    require(plain_hash == m.plain_sha256, f'Plain reconstruction differs: {m.id}')
    require(sum(len(x['tokens']) for x in lines.values()) == int(m.tokens), f'Token count differs: {m.id}')
    hits = [(i,j) for i in range(1,n+1) for j,t in enumerate(lines[i]['tokens'])
            if t.rsplit('@',1)[0] == 'natio']
    require(len(hits)==expected, f'Natio frequency differs: {m.id}')
    # Adjacent retained corpus sequences; same XML document only.
    wanted = {lines[k]['sentence_path'] for i,_ in hits
              for k in range(max(1,i-2),min(n,i+2)+1)}
    surfaces = sentence_surfaces(path,wanted,rules)
    rows = []
    for i,j in hits:
        x=lines[i]; s=x['sentence_path']; sid=f'{m.id}:{i}:{j+1}'
        surface=surfaces[s]; prior = sid in PREVIOUS
        if prior:
            require(hashlib.sha256(surface.encode()).hexdigest()==PREVIOUS[sid],f'Original sample text differs: {sid}')
        row=dict(sample_id=sid,source_group=group,lemma='natio',id=m.id,
                 author=m.author,title=m.title,date=m.date,edition=m.edition,
                 document_line=i,global_line=int(m.first_line)+i-1,token_position=j+1,
                 sequence=plain[i],word_form=x['forms'][j],superlemma=x['tokens'][j],
                 xml_word_path=x['paths'][j],xml_sentence_path=s,surface_sentence=surface,
                 lta_url=m.lta_url,xml_sha256=m.xml_sha256,previously_read=prior)
        for side,indices in [('before',range(max(1,i-2),i)),('after',range(i+1,min(n,i+2)+1))]:
            paths=list(dict.fromkeys(lines[k]['sentence_path'] for k in indices if lines[k]['sentence_path']!=s))
            row[side+'_surface']=' | '.join(surfaces[p] for p in paths)
        for col in ['grammatical_number_case','referent','explicit_characteristics','relations','text_type','printed_locator','interpretation','uncertainty']:
            row[col]=''
        rows.append(row)
    return rows


def main():
    verify_design()
    meta=pd.read_csv(source_file(ROOT,'data/metadata.csv'),keep_default_na=False)
    coverage=pd.read_csv(ROOT/'data/community_source_coverage.csv',keep_default_na=False)
    require(meta.id.is_unique and coverage.id.is_unique and set(meta.id)==set(coverage.id),'Coverage IDs differ')
    selected=coverage[coverage.source_group.isin(GROUPS)]
    totals=selected.groupby('source_group').natio.sum().astype(int).to_dict()
    require(totals==GROUPS, f'Unexpected reference totals: {totals}')
    selected=selected[selected.natio>0].set_index('id')
    require(len(selected)==15,'Unexpected number of documents containing natio')
    meta=meta[meta.id.isin(selected.index)]
    rules=defaultdict(set); corrections=defaultdict(dict)
    for r in pd.read_csv(source_file(ROOT,'docs/section_rules.csv'),keep_default_na=False).to_dict('records'):
        if r['id'] in selected.index and r['decision']=='exclude': rules[r['id']].add(r['section'])
    meta_index=meta.set_index('id')
    for r in pd.read_csv(source_file(ROOT,'docs/lemma_corrections.csv'),keep_default_na=False).to_dict('records'):
        if r['id'] in selected.index:
            require(r['xml_sha256']==meta_index.loc[r['id'],'xml_sha256'],'Correction provenance mismatch')
            require(r['xml_path'] not in corrections[r['id']],'Duplicate correction path')
            corrections[r['id']][r['xml_path']]=r
    xml_root=ROOT/'raw_xml'; require(xml_root.is_dir(),'Missing raw_xml')
    paths=defaultdict(list)
    for p in xml_root.rglob('*.xml'):
        if p.stem in selected.index: paths[p.stem].append(p)
    rows=[]; status=[]
    for m in meta.itertuples(index=False):
        matches=[p for p in sorted(paths[m.id]) if sha256(p)==m.xml_sha256]
        require(bool(matches),f'Matching XML missing: {m.id}')
        group=selected.loc[m.id,'source_group']; expected=int(selected.loc[m.id,'natio'])
        batch=extract_document(matches[0],m,rules[m.id],corrections[m.id],group,expected)
        rows.extend(batch);status.append(dict(id=m.id,title=m.title,source_group=group,expected=expected,recovered=len(batch),xml_sha256=m.xml_sha256,status='verified'))
        print(f'{len(status)}/15: {m.title}: {len(batch)}',flush=True)
    require(len(rows)==53 and len({r['sample_id'] for r in rows})==53,'Invalid full concordance')
    require(Counter(r['source_group'] for r in rows)==Counter(GROUPS),'Group counts differ')
    require({r['sample_id'] for r in rows if r['previously_read']}==set(PREVIOUS),'Prior sample IDs differ')
    require(sum(not r['previously_read'] for r in rows)==29,'New sample size differs')
    rows.sort(key=lambda r:(r['source_group'],r['title'],r['document_line'],r['token_position']))
    out=ROOT/'natio_complete_results.zip'; require(not out.exists(),f'Archive already exists: {out}')
    with TemporaryDirectory() as td:
        t=Path(td)
        save(rows,t/'natio_all.csv');save([r for r in rows if not r['previously_read']],t/'natio_additional.csv');save(status,t/'xml_status.csv')
        (t/'manifest.json').write_text(json.dumps(dict(total=53,previous=24,additional=29,groups=GROUPS,documents=15,context='Two preceding and two following retained corpus sequences in the same XML document, not a diplomatic transcription. Prior surface sentences verified by SHA-256.'),ensure_ascii=False,indent=2),encoding='utf-8')
        with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for f in sorted(t.iterdir()):z.write(f,f.name)
    print(f'Complete: {out}',flush=True)

if __name__=='__main__':main()
