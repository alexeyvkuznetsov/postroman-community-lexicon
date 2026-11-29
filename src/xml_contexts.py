"""Recover sampled word forms from exact LTA XML snapshots, never from inferred Latin."""
from collections import Counter, defaultdict
import ast, xml.etree.ElementTree as ET
from common import *

EXCLUDED={'note','head','foreign','app','rdg','figure','titlePage'}
WORDS={'w','word','token','tok'}

def local(s):return s.rsplit('}',1)[-1]
def xml_token(value):
    if not value:return None
    try:a=ast.literal_eval(value)
    except (ValueError,SyntaxError,TypeError,RecursionError):return None
    if not isinstance(a,list) or any(not isinstance(x,dict) or not isinstance(x.get('name'),str) or not x['name'] for x in a):return None
    names={x['name'] for x in a}
    if len(names)!=1:return None
    w,sep,pos=next(iter(names)).rpartition('@')
    if not sep or not w.isalpha() or not pos.isalpha():return None
    token=w.casefold().replace('v','u').replace('j','i')+'@'+pos.upper()
    if token in {'numeral@NUM','propername@NE'} or token.rsplit('@',1)[0]=='personalname':return None
    return token

def recover(path,rules,requested,corrections):
    stack=[];sent=[];forms=[];paths=[];found={};seen=set();matches=set();digest=hashlib.sha256();line=0;loc_sentence=''
    def flush():
        nonlocal line,loc_sentence
        if sent:
            line+=1;digest.update((' '.join(sent)+'\n').encode())
            if line in requested:found[line]=dict(tokens=sent.copy(),forms=forms.copy(),paths=paths.copy(),sentence_path=loc_sentence)
        sent.clear();forms.clear();paths.clear();loc_sentence=''
    for ev,e in ET.iterparse(path,events=('start','end')):
        t=local(e.tag)
        if ev=='start':
            par=stack[-1] if stack else None
            if par:par['children'][t]+=1;ix=par['children'][t]
            else:ix=1
            loc=(par['loc']+'/' if par else '')+f'{t}[{ix}]'; flags=(par['flags'] if par else frozenset())|({t} if t in EXCLUDED|{'teiHeader','body','s'} else set())
            if loc in rules:matches.add(loc)
            rule=par['rule'] if par and par['rule'] else loc if loc in rules else ''
            stack.append(dict(e=e,t=t,children=Counter(),loc=loc,flags=flags,rule=rule))
            if t=='s' and 'body' in flags and not rule and not flags.intersection(EXCLUDED|{'teiHeader'}):flush();loc_sentence=loc
            if loc in rules:flush()
            continue
        frame=stack[-1];flags=frame['flags'];loc=frame['loc'];rule=frame['rule']
        if t in WORDS and 'body' in flags and not rule and not flags.intersection(EXCLUDED|{'teiHeader'}):
            tok=xml_token(e.get('lemma',''));form=' '.join(''.join(e.itertext()).split())
            if tok:
                if 's' not in flags:flush();loc_sentence=loc
                elif not loc_sentence:loc_sentence=next(x['loc'] for x in reversed(stack) if x['t']=='s')
                if loc in corrections:
                    r=corrections[loc];require(tok==r['old_token'] and form==r['surface_form'] and int(r['document_line'])==line+1 and int(r['token_position'])==len(sent)+1,'Correction mismatch: '+loc);tok=r['new_token'];seen.add(loc)
                sent.append(tok);forms.append(form);paths.append(loc)
                if 's' not in flags:flush()
        if t=='s' and 'body' in flags and not rule and not flags.intersection(EXCLUDED|{'teiHeader'}):flush()
        stack.pop()
        if stack:
            if not any(x['t'] in WORDS for x in stack):stack[-1]['e'].remove(e);e.clear()
        else:e.clear()
    flush();require(matches==set(rules) and seen==set(corrections),'Unmatched section rules or corrections');require(set(found)==set(requested),'Unmatched sampled lines')
    return found,digest.hexdigest(),line

def sentence_surfaces(path,wanted,rules):
    """Second pass retrieves all original word forms (including dropped lemmas) and pc/punct tokens in the selected sentence, excluding apparatus. Not a diplomatic transcription."""
    stack=[];active={};result={}
    for ev,e in ET.iterparse(path,events=('start','end')):
        t=local(e.tag)
        if ev=='start':
            p=stack[-1] if stack else None
            if p:p['children'][t]+=1;ix=p['children'][t]
            else:ix=1
            loc=(p['loc']+'/' if p else '')+f'{t}[{ix}]';blocked=(p['blocked'] if p else False) or t in EXCLUDED or loc in rules
            stack.append(dict(t=t,loc=loc,e=e,children=Counter(),blocked=blocked))
            if loc in wanted:active[loc]=[]
        else:
            frame=stack[-1];loc=frame['loc']
            if active and t in WORDS|{'pc','punct','punctuation'} and not frame['blocked']:
                form=' '.join(''.join(e.itertext()).split())
                for a in active.values():a.append(form)
            if loc in active:result[loc]=' '.join(active.pop(loc))
            stack.pop()
            if stack:
                if not any(x['t'] in WORDS|{'pc','punct','punctuation'} for x in stack):stack[-1]['e'].remove(e);e.clear()
            else:e.clear()
    require(set(result)==set(wanted),'Missing original sentences');return result

def restore(source,xml_roots,out):
    source=Path(source);out=Path(out);p=out/'contexts';samples=pd.read_csv(p/'sample_lemmas.csv',keep_default_na=False)
    meta=pd.read_csv(source_file(source,'data/metadata.csv'),keep_default_na=False).set_index('id');rules=defaultdict(set);corrections=defaultdict(dict)
    for r in pd.read_csv(source_file(source,'docs/section_rules.csv'),keep_default_na=False).to_dict('records'):
        if r['decision']=='exclude':rules[r['id']].add(r['section'])
    for r in pd.read_csv(source_file(source,'docs/lemma_corrections.csv'),keep_default_na=False).to_dict('records'):
        require(r['xml_sha256']==meta.loc[r['id'],'xml_sha256'],'Correction XML provenance mismatch');require(r['xml_path'] not in corrections[r['id']],'Duplicate correction path');corrections[r['id']][r['xml_path']]=r
    paths=defaultdict(list);wanted=set(samples.id)
    for root in xml_roots:
        require(Path(root).is_dir(),f'Missing XML directory: {root}')
        for f in Path(root).rglob('*.xml'):
            if f.stem in wanted:paths[f.stem].append(f)
    recovered=[];status=[]
    for ident,rs in samples.groupby('id',sort=False):
        try:
            m=meta.loc[ident];matches=[f for f in sorted(set(paths[ident])) if sha256(f)==m.xml_sha256];require(bool(matches),'Matching source XML not found')
            lines=set(rs.document_line.astype(int));found,h,n=recover(matches[0],rules[ident],lines,corrections[ident]);require(h==m.pos_sha256 and n==int(m.sequences),'Reconstructed POS checksum differs')
            surfaces=sentence_surfaces(matches[0],{x['sentence_path'] for x in found.values()},rules[ident]);batch=[]
            for r in rs.to_dict('records'):
                x=found[int(r['document_line'])];i=int(r['token_position'])-1;plain=[t.rsplit('@',1)[0] for t in x['tokens']];require(' '.join(plain)==r['sequence'] and plain[i]==r['lemma'],'Sample position mismatch')
                batch.append(dict(**r,word_form=x['forms'][i],superlemma=x['tokens'][i],xml_word_path=x['paths'][i],xml_sentence_path=x['sentence_path'],surface_sentence=surfaces[x['sentence_path']],lta_url=m.lta_url,xml_sha256=m.xml_sha256))
            recovered.extend(batch);status.append(dict(id=ident,status='verified',samples=len(rs),detail=''))
        except Exception as e:status.append(dict(id=ident,status='failed',samples=len(rs),detail=str(e)))
        print(ident,status[-1]['status'],flush=True)
    save(status,p/'xml_status.csv');save(recovered,p/'sample_original.csv',columns=list(samples.columns)+['word_form','superlemma','xml_word_path','xml_sentence_path','surface_sentence','lta_url','xml_sha256'])
    # Never overwrite manually edited reading notes.
    reading=p/'reading_protocol.csv'
    if not reading.exists() and len(recovered)==len(samples):
        df=pd.DataFrame(recovered,columns=list(samples.columns)+['word_form','superlemma','xml_word_path','xml_sentence_path','surface_sentence','lta_url','xml_sha256'])
        for col in ['grammatical_number_case','referent','time_and_narrative_plane','explicit_characteristics','relations','collective_action','perspective','text_type','printed_locator','interpretation','uncertainty']:df[col]=''
        df.to_csv(reading,index=False,encoding='utf-8-sig')
    require(len(recovered)==len(samples),'Some original contexts were not recovered; see xml_status.csv. Do not treat partial sample as complete.')
    require(set(pd.read_csv(reading).sample_id)==set(samples.sample_id),'Existing reading_protocol.csv does not match the complete sample; archive it and rerun recovery to create a fresh protocol.')
    return p
