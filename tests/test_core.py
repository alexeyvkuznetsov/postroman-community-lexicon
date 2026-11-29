"""Small independent fixtures; no model downloads or training. Run python -m unittest discover -s tests."""
import unittest, tempfile, sys, hashlib
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch
import pandas as pd
import numpy as np
import networkx as nx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import historical as h
import semantic as s
from xml_contexts import recover, sentence_surfaces

class Tests(unittest.TestCase):
    def test_native_model_loading(self):
        from gensim.models import FastText
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); models=root/'models'; runs=models/'runs'; runs.mkdir(parents=True)
            m=FastText(sentences=[['a','b','c'],['a','c','b']]*4,vector_size=100,min_count=1,min_n=0,max_n=0,bucket=0,workers=1,epochs=1)
            main=models/'postroman_plain_mc5.model';m.save(str(main))
            run=runs/'postroman_plain_mc5_seed1.model';run.write_bytes(main.read_bytes())
            digest=hashlib.sha256(main.read_bytes()).hexdigest()
            manifest={'models':[dict(format='plain',min_count='5',model=main.name,model_sha256=digest,vocabulary='3')], 'runs':[dict(format='plain',min_count='5',seed='1',sha256=digest,vocabulary='3')]}
            with patch.object(s,'MANIFEST',manifest):
                a=s.load(root);b=s.load(root,5,1)
                self.assertEqual(a.words,m.wv.index_to_key)
                np.testing.assert_array_equal(a.v,b.v)
                expected=s.Vectors(m.wv.index_to_key,m.wv.vectors)
                np.testing.assert_array_equal(a.v,expected.v)
                self.assertNotIn('unknown',a.index)
                run.write_bytes(b'wrong file')
                with self.assertRaisesRegex(ValueError,'Checksum mismatch'): s.load(root,5,1)
    def test_graph(self):
        x=np.zeros((4,100));x[:,:2]=[[1,0],[1,.2],[1,1],[.2,1]];v=s.Vectors(list('abcd'),x)
        self.assertEqual(v.neighbors('a',1)[0][0],'b');g,t=s.graph(v,['a','d'],2);self.assertTrue(nx.is_connected(g));self.assertTrue(all(d['weight']>=t for _,_,d in g.edges(data=True)));g.remove_edges_from([(a,b) for a,b,d in g.edges(data=True) if d['weight']<=t]);self.assertFalse(nx.is_connected(g))
    def test_sample(self):
        items={('g','w'):[dict(id='doc',document_line=i,token_position=1) for i in range(1,21)]};a=h.sample_contexts(items,['g'],['w']);b=h.sample_contexts(items,['g'],['w']);self.assertEqual(a,b);self.assertEqual(len({r['sample_id'] for r in a}),12)
    def test_xml(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.xml';p.write_text('''<TEI><text><body><div><s><w lemma="[{'name':'populus@NN'}]">Populus</w><w>ille</w><note><w lemma="[{'name':'bad@NN'}]">bad</w></note><w lemma="[{'name':'uruo@V'}]">urbem</w><pc>.</pc></s><div><s><w lemma="[{'name':'bad@NN'}]">bad</w></s></div><w lemma="[{'name':'gens@NN'}]">gentes</w></div></body></text></TEI>''',encoding='utf-8');base='TEI[1]/text[1]/body[1]/div[1]';rule={base+'/div[1]'};cp=base+'/s[1]/w[3]';c={cp:dict(old_token='uruo@V',new_token='urbs@NN',surface_form='urbem',document_line=1,token_position=2)};f,digest,n=recover(p,rule,{1,2},c);self.assertEqual(n,2);self.assertEqual(digest,hashlib.sha256(b'populus@NN urbs@NN\ngens@NN\n').hexdigest());self.assertEqual(f[1]['forms'],['Populus','urbem']);self.assertEqual(f[1]['paths'][1],cp);self.assertEqual(sentence_surfaces(p,{x['sentence_path'] for x in f.values()},rule)[base+'/s[1]'],'Populus ille urbem .')
    def test_corpus(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'data').mkdir();out=root/'out';out.mkdir();group=h.READING_GROUPS[0];seqs=['populus rex rex gens','gens plebs','natio populus']
            b=('\n'.join(seqs)+'\n').encode();(root/'data/corpus_plain.txt').write_bytes(b);freq={w:sum(x.split().count(w) for x in seqs) for w in h.TARGETS};m=dict(id='d',author='A',title='T',date='500',edition='E',tokens=8,sequences=3,first_line=1,last_line=3);pd.DataFrame([m]).to_csv(root/'data/metadata.csv',index=False);pd.DataFrame([dict(**m,source_group=group,**freq)]).to_csv(root/'data/community_source_coverage.csv',index=False);manifest={'corpus':{'corpus_plain_sha256':hashlib.sha256(b).hexdigest(),'formats':{'plain':{'tokens':8,'sequences':3}}}}
            with patch.object(h,'ROOT',root),patch.object(h,'MANIFEST',manifest),patch.object(h,'verify_design',lambda:None),patch.object(h,'source_file',lambda source,relative:root/relative),patch.object(h,'output',lambda stage:out): h.analyze(root)
            rows=pd.read_csv(out/'collocations_by_group.csv');r=rows.query('source_group == "ALL" and lemma == "populus" and marker == "rex"').iloc[0];self.assertEqual(r.window_hits,1);self.assertEqual(r.target_count,2);self.assertEqual(r.marker_count,2);self.assertEqual(r.window_fraction,.5);self.assertEqual(len(pd.read_csv(out/'contexts/sample_lemmas.csv')),6)
if __name__=='__main__':unittest.main()
