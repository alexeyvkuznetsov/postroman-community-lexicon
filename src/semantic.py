"""Vector and network analyses. No semantic labels are assigned to communities."""
from itertools import combinations
import numpy as np
import networkx as nx
import pandas as pd
import matplotlib.pyplot as plt
from common import *

class Vectors:
    def __init__(self, words, values):
        self.words=list(words); self.index={w:i for i,w in enumerate(self.words)}
        v=np.asarray(values,dtype=np.float64)
        norms=np.linalg.norm(v,axis=1)
        require(len(self.index)==len(self.words) and v.shape==(len(self.words),100) and np.isfinite(v).all() and (norms>0).all(),'Invalid vectors')
        self.v=v/norms[:,None]
    def scores(self,w): return self.v @ self.v[self.index[w]]
    def neighbors(self,w,n=None,vocab=None):
        scores=self.scores(w)
        idx=np.array([i for i,t in enumerate(self.words) if t!=w and (vocab is None or t in vocab)],dtype=int)
        # lexicographic tie-break, identical ordering for equal scores
        order=idx[np.lexsort((np.array(self.words)[idx],-scores[idx]))]
        if n is not None: order=order[:n]
        return [(self.words[i],float(scores[i])) for i in order]
    def matrix(self,words):
        x=self.v[[self.index[w] for w in words]]; return np.clip(x@x.T,-1,1)

def model_file(source, mc=5, seed=None):
    """Resolve and verify the original Gensim file before deserialization."""
    if seed is None:
        r=next(r for r in MANIFEST['models'] if r['format']=='plain' and int(r['min_count'])==mc)
        path=Path(source)/'models'/r['model']
        expected=r['model_sha256']
    else:
        r=next(r for r in MANIFEST['runs'] if r['format']=='plain' and int(r['min_count'])==mc and int(r['seed'])==seed)
        path=Path(source)/'models'/'runs'/f'postroman_plain_mc{mc}_seed{seed}.model'
        expected=r['sha256']
    return checked(path,expected), int(r['vocabulary'])

def load(source, mc=5, seed=None):
    p, count=model_file(source,mc,seed)
    from gensim.models import FastText  # only trusted, verified native files
    m=FastText.load(str(p))
    wv=m.wv
    require(len(wv.index_to_key)==len(wv.key_to_index)==count,'Unexpected model vocabulary')
    # Use only the trained vocabulary, not inferred FastText OOV vectors.
    return Vectors(wv.index_to_key,wv.vectors)

def relations(v,targets,out):
    full={w:v.neighbors(w) for w in targets}; ranks={w:{t:i for i,(t,s) in enumerate(li,1)} for w,li in full.items()}
    save([dict(lemma=w,rank=i,neighbor=t,cosine=s) for w,li in full.items() for i,(t,s) in enumerate(li[:30],1)],out/'neighbors.csv')
    pd.DataFrame(v.matrix(targets),index=targets,columns=targets).to_csv(out/'cosine_matrix.csv',encoding='utf-8-sig')
    mat=v.matrix(targets);fig,ax=plt.subplots(figsize=(9,8));im=ax.imshow(mat,vmin=-1,vmax=1,cmap='coolwarm');ax.set_xticks(range(len(targets)),targets,rotation=45,ha='right');ax.set_yticks(range(len(targets)),targets)
    for i in range(len(targets)):
        for j in range(len(targets)):ax.text(j,i,f'{mat[i,j]:.2f}',ha='center',va='center',fontsize=8)
    fig.colorbar(im,ax=ax,label='Cosine similarity');fig.tight_layout();fig.savefig(out/'cosine_matrix.png',dpi=220);plt.close(fig)
    rows=[]
    for a,b in combinations(targets,2):
        x={w for w,s in full[a][:15]};y={w for w,s in full[b][:15]}
        rows.append(dict(a=a,b=b,cosine=float(v.v[v.index[a]]@v.v[v.index[b]]),rank_b_for_a=ranks[a][b],rank_a_for_b=ranks[b][a],top15_intersection=len(x&y),jaccard=len(x&y)/len(x|y)))
    save(rows,out/'target_pairs.csv')
    save([dict(lemma=w,marker=t,rank=ranks[w][t],cosine=float(v.v[v.index[w]]@v.v[v.index[t]])) for w in targets for t in MARKERS if t in v.index and t!=w],out/'diagnostic_relations.csv')

def graph(v,targets,n=15,kind='threshold',k=8):
    words=sorted(set(targets)|{w for t in targets for w,s in v.neighbors(t,n)})
    mat=v.matrix(words); allg=nx.Graph();allg.add_nodes_from(words)
    allg.add_weighted_edges_from((a,b,float(mat[i,j])) for i,a in enumerate(words) for j,b in enumerate(words) if j>i and mat[i,j]>0)
    require(nx.is_connected(allg),'Positive similarity graph disconnected; no positive connectivity threshold')
    g=nx.Graph();g.add_nodes_from(words); threshold=None
    if kind=='threshold':
        tree=nx.maximum_spanning_tree(allg,weight='weight');threshold=min(d['weight'] for _,_,d in tree.edges(data=True))
        g.add_edges_from((a,b,d) for a,b,d in allg.edges(data=True) if d['weight']>=threshold)
        require(nx.is_connected(g),'Threshold graph disconnected')
    elif kind=='knn':
        for i,a in enumerate(words):
            candidates=sorted(((-float(mat[i,j]),b) for j,b in enumerate(words) if i!=j and mat[i,j]>0))[:k]
            g.add_weighted_edges_from((a,b,-s) for s,b in candidates)
    else: raise ValueError(kind)
    return g,threshold

def partition(g,targets,seeds=range(1,51)):
    import igraph as ig, leidenalg as la
    words=list(g);ix={w:i for i,w in enumerate(words)}; edges=list(g.edges(data=True))
    igg=ig.Graph(n=len(words),edges=[(ix[a],ix[b]) for a,b,d in edges],directed=False)
    weights=[d['weight'] for a,b,d in edges]; best=None; co={p:0 for p in combinations(targets,2)}; runs=[]
    for seed in seeds:
        p=la.find_partition(igg,la.ModularityVertexPartition,weights=weights,seed=int(seed),n_iterations=-1)
        q=float(p.quality());membership=dict(zip(words,p.membership));runs.append(dict(seed=seed,modularity=q,communities=len(p)))
        for a,b in co:co[a,b]+=int(membership[a]==membership[b])
        if best is None or q>best[0]+1e-12:best=(q,seed,membership)
    return best,[dict(a=a,b=b,together=c,runs=len(runs),fraction=c/len(runs)) for (a,b),c in co.items()],runs

def network(v,targets,n,kind,out=None,plot=False,seeds=range(1,51)):
    g,t=graph(v,targets,n,kind);best,co,runs=partition(g,targets,seeds)
    q,seed,m=best
    stats=dict(neighbors=n,kind=kind,nodes=len(g),edges=g.number_of_edges(),density=nx.density(g),components=nx.number_connected_components(g),threshold=t,modularity=q,selected_seed=seed,communities=len(set(m.values())))
    if out is not None:
        out.mkdir(parents=True,exist_ok=True)
        save([dict(lemma=w,community=m[w],target=w in targets) for w in g],out/'communities.csv');save([dict(a=a,b=b,cosine=d['weight']) for a,b,d in g.edges(data=True)],out/'edges.csv');save(co,out/'co_membership.csv');save(runs,out/'partitions.csv');report(out/'network.json',**stats)
        if plot:
            pos=nx.spring_layout(g,seed=SEED,weight='weight',iterations=150)
            fig,ax=plt.subplots(figsize=(13,11)); nx.draw_networkx_edges(g,pos,ax=ax,alpha=.09,width=.7); nx.draw_networkx_nodes(g,pos,ax=ax,node_color=[m[w] for w in g],cmap=plt.cm.tab20,node_size=[220 if w in targets else 33 for w in g]);nx.draw_networkx_labels(g,pos,labels={w:w for w in targets},font_size=11,font_weight='bold',ax=ax,bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=.3));ax.set_title(f'Postroman Latin · {kind}, Top-{n} · {len(g)} nodes');ax.axis('off');fig.savefig(out/'network.png',dpi=220,bbox_inches='tight');plt.close(fig)
    return stats,co

def main_network(source):
    verify_design();v=load(source);out=output('01_network');relations(v,TARGETS,out)
    for kind in ('threshold','knn'):network(v,TARGETS,15,kind,out/kind,plot=True)
    report(out/'manifest.json',model='postroman_plain_mc5.model',model_sha256=next(r['model_sha256'] for r in MANIFEST['models'] if r['format']=='plain' and int(r['min_count'])==5),targets=TARGETS,partition_seeds=list(range(1,51)),neighbor_count=15,knn=8)
    return out

def robustness(source,include_runs=True):
    verify_design();vs={mc:load(source,mc) for mc in (5,50)}
    if include_runs:
        for r in MANIFEST['runs']:
            if r['format']=='plain' and int(r['min_count'])==5:
                model_file(source,5,int(r['seed']))
    out=output('02_robustness');summary=[];cos=[];parts=[];overlap=[];run_neighbors=[];run_ranks=[]
    common=set(vs[5].words)&set(vs[50].words)
    for w in TARGETS:
        for vocab,name in [(None,'full'),(common,'common')]:
            a={t for t,s in vs[5].neighbors(w,15,vocab)};b={t for t,s in vs[50].neighbors(w,15,vocab)}
            overlap.append(dict(lemma=w,scope=name,intersection=len(a&b),jaccard=len(a&b)/len(a|b)))
    for mc,v in vs.items():
        for targets,label in [(TARGETS,'all'),(CORE,'core')]:
            for n in (10,15,20):
                for kind in ('threshold','knn'):
                    tag=f'mc{mc}_{label}_n{n}_{kind}';s,c=network(v,targets,n,kind,out/tag);summary.append(dict(config=tag,**s));parts.extend(dict(config=tag,**r) for r in c)
    if include_runs:
        for seed in range(1,11):
            v=load(source,5,seed);tag=f'mc5_seed{seed}';print(tag,flush=True)
            for w in TARGETS:
                li=v.neighbors(w); ranks={t:i for i,(t,c) in enumerate(li,1)}
                run_neighbors.extend(dict(seed=seed,lemma=w,rank=i,neighbor=t,cosine=c) for i,(t,c) in enumerate(li[:30],1))
                run_ranks.extend(dict(seed=seed,lemma=w,other=t,rank=ranks[t]) for t in TARGETS+MARKERS if t!=w and t in ranks)
            for a,b in combinations(TARGETS,2):cos.append(dict(seed=seed,a=a,b=b,cosine=float(v.v[v.index[a]]@v.v[v.index[b]])))
            for kind in ('threshold','knn'):
                name=tag+'_'+kind;s,c=network(v,TARGETS,15,kind,out/name);summary.append(dict(config=name,**s));parts.extend(dict(config=name,**r) for r in c)
        save(cos,out/'training_run_cosines.csv');save(run_neighbors,out/'training_run_neighbors.csv');save(run_ranks,out/'training_run_ranks.csv')
        pd.DataFrame(cos).groupby(['a','b']).cosine.agg(['count','mean','std','min','max']).to_csv(out/'training_run_cosine_summary.csv')
    save(summary,out/'networks.csv');save(parts,out/'co_membership.csv');save(overlap,out/'mc5_mc50_overlap.csv');report(out/'manifest.json',runs_included=include_runs,common_vocabulary=len(common),seeds=list(range(1,51)),training_seeds=list(range(1,11)) if include_runs else [],note='Training seed and partition seed are distinct; corpus fixed.')
    return out
