"""Two-hop nearest-neighbour graphs, independent of the global partition.
Only neighbour-selection edges are retained; no semantic labels or clustering.
"""
from common import ROOT, SOURCE, TARGETS, SEED, output, save, report, verify_design, require
from semantic import load, model_file
import numpy as np
import networkx as nx
import matplotlib.pyplot as plt


def local_graph(v, target, n_first=6, n_second=4):
    require(target in v.index, f'Missing target: {target}')
    require(1 <= n_first < len(v.words) and 1 <= n_second < len(v.words), 'Invalid neighbour counts')
    first = v.neighbors(target, n_first)
    first_words = {w for w, _ in first}
    selections = []
    for rank, (w, c) in enumerate(first, 1):
        selections.append(dict(source=target, neighbor=w, rank=rank, level=1, cosine=c))
    for w, _ in first:
        for rank, (t, c) in enumerate(v.neighbors(w, n_second), 1):
            selections.append(dict(source=w, neighbor=t, rank=rank, level=2, cosine=c))
    g = nx.Graph()
    g.add_node(target, level=0)
    for w, _ in first:
        g.add_node(w, level=1)
    for r in selections:
        a, b = r['source'], r['neighbor']
        if b not in g:
            g.add_node(b, level=2)
        if g.has_edge(a, b):
            g[a][b]['selections'] += 1
            g[a][b]['levels'].add(r['level'])
        else:
            g.add_edge(a, b, weight=r['cosine'], selections=1, levels={r['level']})
    require(nx.is_connected(g), 'Local graph disconnected')
    return g, selections


def draw(g, target, path):
    first = [w for w in g if g.nodes[w]['level'] == 1]
    fixed = [target] + first
    pos = {target: np.zeros(2)}
    for i, w in enumerate(first):
        angle = 2*np.pi*i/len(first) + np.pi/2
        pos[w] = np.array([np.cos(angle), np.sin(angle)])
    # First-order neighbours have fixed positions; other nodes use a force layout.
    # Locations are for legibility, not a projection of the vector space.
    pos = nx.spring_layout(g, pos=pos, fixed=fixed, seed=SEED, weight=None, k=.8, iterations=400)
    # Keep second-order labels on a separate ring, preserving the angular
    # order of the force layout but preventing overlap in the inner ring.
    outer = [w for w in g if g.nodes[w]['level'] == 2]
    angles = sorted((float(np.arctan2(pos[w][1], pos[w][0])) % (2*np.pi), w) for w in outer)
    if angles:
        step = 2*np.pi/len(angles)
        offset = np.angle(np.mean([np.exp(1j*(a-i*step)) for i,(a,w) in enumerate(angles)]))
        for i,(_,w) in enumerate(angles):
            a = offset+i*step
            pos[w] = 2.45*np.array([np.cos(a),np.sin(a)])
    fig, ax = plt.subplots(figsize=(12, 10))
    edges = list(g.edges(data=True))
    for level in (1, 2):
        subset = [(a, b) for a,b,d in edges if (1 in d['levels']) == (level == 1)]
        nx.draw_networkx_edges(g,pos,edgelist=subset,ax=ax,edge_color='#526b80' if level==1 else '#a1a8ac',width=2.2 if level==1 else 1.0,alpha=.85)
    colors = {0:'#b46a38',1:'#477c96',2:'#b9c9cd'}
    for level in (2,1,0):
        nodes = [w for w in g if g.nodes[w]['level']==level]
        nx.draw_networkx_nodes(g,pos,nodelist=nodes,node_color=colors[level],node_size={0:420,1:250,2:100}[level],edgecolors='white',linewidths=.8,ax=ax)
        nx.draw_networkx_labels(g,pos,labels={w:w for w in nodes},font_size=12 if level<2 else 10,font_weight='bold' if level<2 else 'normal',ax=ax,bbox=dict(facecolor='white',edgecolor='none',alpha=.83,pad=.2))
    ax.set_title(f'{target} · Local nearest-neighbour network (6–4)', fontsize=16, pad=15)
    ax.text(.5,-.025,'Target (orange) · first-order neighbours (blue) · second-order neighbours (grey)\nEdges represent nearest-neighbour selections; spatial distances are not cosine distances.',transform=ax.transAxes,ha='center',va='top',fontsize=10)
    ax.set_aspect('equal');ax.margins(.16);ax.axis('off');fig.savefig(path,dpi=240,bbox_inches='tight');plt.close(fig)


def write_local(v, targets, out, plot=True):
    summary=[]
    for target in targets:
        g, selections=local_graph(v,target)
        folder=out/target;folder.mkdir(parents=True,exist_ok=True)
        save(selections,folder/'selections.csv')
        save([dict(lemma=w,level=d['level']) for w,d in g.nodes(data=True)],folder/'nodes.csv')
        save([dict(a=a,b=b,cosine=d['weight'],selections=d['selections'],levels=','.join(map(str,sorted(d['levels'])))) for a,b,d in g.edges(data=True)],folder/'edges.csv')
        summary.append(dict(lemma=target,nodes=len(g),edges=g.number_of_edges(),first_order=sum(d['level']==1 for _,d in g.nodes(data=True)),second_order=sum(d['level']==2 for _,d in g.nodes(data=True))))
        if plot: draw(g,target,folder/'network.png')
    save(summary,out/'summary.csv')


def main_local(source=SOURCE):
    verify_design()
    path,_=model_file(source,5)
    v=load(source,5)
    out=output('01b_local_networks')
    write_local(v,TARGETS,out)
    from common import sha256
    report(out/'manifest.json',model=path.name,model_sha256=sha256(path),targets=TARGETS,first_order=6,second_order=4,edge_rule='union of directed neighbour selections; undirected display; no additional similarity edges',layout_seed=SEED)
    return out
