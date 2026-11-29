"""Corpus frequencies, context associations and reproducible reading sample."""
from collections import Counter, defaultdict
import random, csv, zipfile
from common import *

READING_GROUPS=['Cassiodorus_Psalterium','Cassiodorus_Variae','Bede_selected_exegesis','Bede_Historia_ecclesiastica','Gregory_Tours_Historiae','Fredegar_Chronicon_with_continuations','Liber_historiae_Francorum']

def sample_contexts(candidates,groups=READING_GROUPS,lemmas=CORE,limit=12,seed=SEED):
    rng=random.Random(seed); out=[]
    for group in groups:
        for lemma in lemmas:
            items=sorted(candidates.get((group,lemma),[]),key=lambda r:(r['id'],r['document_line'],r['token_position']))
            for r in sorted(rng.sample(items,min(limit,len(items))),key=lambda r:(r['id'],r['document_line'],r['token_position'])):
                out.append(dict(sample_id=f"{r['id']}:{r['document_line']}:{r['token_position']}",**r))
    return out

def analyze(source):
    verify_design();source=Path(source)
    meta=pd.read_csv(source_file(source,'data/metadata.csv'),encoding='utf-8-sig',keep_default_na=False)
    coverage=pd.read_csv(ROOT/'data/community_source_coverage.csv',keep_default_na=False)
    require(meta.id.is_unique and coverage.id.is_unique and set(meta.id)==set(coverage.id),'Coverage IDs differ')
    group=coverage.set_index('id').source_group.to_dict(); ref=coverage.set_index('id')
    for r in meta.itertuples():require(int(r.tokens)==int(ref.loc[r.id,'tokens']),f'Coverage size mismatch: {r.id}')
    corpus=checked(source/'data/corpus_plain.txt',MANIFEST['corpus']['corpus_plain_sha256'])
    out=output('03_corpus');private=out/'contexts';private.mkdir(exist_ok=True)
    freq=defaultdict(Counter); volume=Counter(); docs=[]; candidates=defaultdict(list); nearby=Counter(); sentence=Counter(); dispersion=Counter(); per_doc=[]; n=0
    target_set=set(TARGETS); markers=set(MARKERS)|target_set
    with corpus.open(encoding='utf-8') as f:
        for r in meta.itertuples():
            g=group[r.id]; counts=Counter(); hits=Counter(); doc_near=Counter(); doc_sentence=Counter(); doc_seen=set(); local_n=0
            require(int(r.first_line)==n+1,'Noncontiguous line ranges')
            for dl in range(1,int(r.sequences)+1):
                text=f.readline();require(bool(text),'Unexpected end of corpus');seq=text.split();require(bool(seq),'Empty sequence');n+=1;local_n+=len(seq);counts.update(seq); full=set(seq)
                for i,w in enumerate(seq):
                    if w not in target_set:continue
                    hits[w]+=1; window=set(seq[max(0,i-5):i]+seq[i+1:i+6]); whole=set(seq[:i]+seq[i+1:]);
                    for t in window:
                        doc_near[w,t]+=1; doc_seen.add((w,t))
                    for t in whole & markers:doc_sentence[w,t]+=1
                    if g in READING_GROUPS and w in CORE:
                        candidates[g,w].append(dict(source_group=g,lemma=w,id=r.id,author=r.author,title=r.title,date=r.date,edition=r.edition,document_line=dl,global_line=n,token_position=i+1,sequence=' '.join(seq)))
            require(n==int(r.last_line) and local_n==int(r.tokens),f'Document counts differ: {r.id}')
            for w in TARGETS:require(hits[w]==int(ref.loc[r.id,w]),f'Frequency differs: {r.id} {w}')
            docs.extend(dict(id=r.id,author=r.author,title=r.title,source_group=g,lemma=w,count=hits[w],tokens=local_n,per_10000=hits[w]/local_n*10000) for w in TARGETS)
            for scope in (g,'ALL'):
                freq[scope].update(counts);volume[scope]+=local_n
                for (w,t),c in doc_near.items():nearby[scope,w,t]+=c
                for (w,t),c in doc_sentence.items():sentence[scope,w,t]+=c
                for w,t in doc_seen:dispersion[scope,w,t]+=1
            per_doc.extend(dict(id=r.id,source_group=g,lemma=w,marker=t,window_hits=doc_near[w,t],sentence_hits=doc_sentence[w,t],target_count=hits[w],marker_count=counts[t],tokens=local_n) for w in TARGETS if hits[w] for t in sorted(markers) if doc_near[w,t] or doc_sentence[w,t])
        require(f.readline()=='','Extra lines in corpus')
    require(n==MANIFEST['corpus']['formats']['plain']['sequences'] and volume['ALL']==MANIFEST['corpus']['formats']['plain']['tokens'],'Corpus totals differ')
    df=pd.DataFrame(docs);df.to_csv(out/'frequencies_by_text.csv',index=False,encoding='utf-8-sig')
    for col,name in [('author','author'),('source_group','group')]:
        a=df.groupby([col,'lemma'],as_index=False)[['count','tokens']].sum();a['per_10000']=10000*a['count']/a.tokens;a.to_csv(out/f'frequencies_by_{name}.csv',index=False,encoding='utf-8-sig')
    rows=[]
    for g in sorted(volume):
        for w in TARGETS:
            for t in sorted(markers):
                den=freq[g][w]; c=nearby[g,w,t];s=sentence[g,w,t];bg=freq[g][t]
                rows.append(dict(source_group=g,lemma=w,marker=t,target_count=den,window_hits=c,sentence_hits=s,window_fraction=c/den if den else None,sentence_fraction=s/den if den else None,marker_count=bg,tokens=volume[g],marker_per_10000=10000*bg/volume[g],documents_with_window_hit=dispersion[g,w,t]))
    save(rows,out/'collocations_by_group.csv');save(per_doc,out/'marker_dispersion_by_document.csv')
    # Full observed window-neighbor lists, without thematic filtering or stopword exclusion.
    save([dict(source_group=g,lemma=w,neighbor=t,window_hits=c,target_count=freq[g][w],neighbor_count=freq[g][t],tokens=volume[g],documents=dispersion[g,w,t],fraction=c/freq[g][w]) for (g,w,t),c in sorted(nearby.items(),key=lambda x:(x[0][0],x[0][1],-x[1],x[0][2]))],out/'all_window_neighbors.csv')
    samples=sample_contexts(candidates);save(samples,private/'sample_lemmas.csv')
    save([dict(source_group=g,lemma=w,eligible=len(candidates[g,w]),sampled=min(12,len(candidates[g,w]))) for g in READING_GROUPS for w in CORE],out/'sample_counts.csv')
    report(out/'manifest.json',corpus_sha256=MANIFEST['corpus']['corpus_plain_sha256'],tokens=volume['ALL'],sequences=n,documents=len(meta),targets=TARGETS,groups=sorted(set(group.values())),sample_seed=SEED,samples=len(samples),window=5,note='Occurrences with >=1 marker; full sequence marker counts; no sense coding. Private contexts are not publication data.')
    return out
