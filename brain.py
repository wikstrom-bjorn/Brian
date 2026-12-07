#!/usr/bin/env python3
"""Tiny, append-only episodic/insight graph prototype. Python standard library only."""
from __future__ import annotations
import argparse, json, sqlite3, uuid
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def now(): return datetime.now(timezone.utc).isoformat()
def ident(prefix): return f"{prefix}-{uuid.uuid4().hex[:10]}"

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS nodes (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, label TEXT NOT NULL, body TEXT NOT NULL,
 domain TEXT NOT NULL DEFAULT 'general', status TEXT NOT NULL,
 provenance TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS edges (
 id TEXT PRIMARY KEY, src TEXT NOT NULL REFERENCES nodes(id), dst TEXT NOT NULL REFERENCES nodes(id),
 relation TEXT NOT NULL, status TEXT NOT NULL, episode_id TEXT REFERENCES nodes(id),
 rationale TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
 seq INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL, object_id TEXT NOT NULL,
 payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst);
CREATE INDEX IF NOT EXISTS idx_nodes_domain ON nodes(domain);
"""

class Brain:
 def __init__(self, path):
  self.path = Path(path).expanduser()
  self.path.parent.mkdir(parents=True, exist_ok=True)
  self.db = sqlite3.connect(self.path)
  self.db.row_factory = sqlite3.Row
  self.db.executescript(SCHEMA)
  self.db.commit()
 def event(self, typ, oid, payload):
  self.db.execute("INSERT INTO events(event_type,object_id,payload_json,created_at) VALUES(?,?,?,?)",
                  (typ, oid, json.dumps(payload, ensure_ascii=False), now()))
 def node(self, kind, label, body, domain, status, provenance):
  nid=ident('ep' if kind=='episode' else 'in')
  self.db.execute("INSERT INTO nodes VALUES(?,?,?,?,?,?,?,?)",(nid,kind,label,body,domain,status,provenance,now()))
  self.event('node_created',nid,{'kind':kind,'label':label,'status':status,'provenance':provenance})
  return nid
 def edge(self, src,dst,relation,status,episode,rationale):
  eid=ident('ln')
  self.db.execute("INSERT INTO edges VALUES(?,?,?,?,?,?,?,?)",(eid,src,dst,relation,status,episode,rationale,now()))
  self.event('link_created',eid,{'src':src,'dst':dst,'relation':relation,'status':status,'episode_id':episode})
  return eid
 def seed(self):
  if self.db.execute("SELECT 1 FROM nodes WHERE kind='episode' LIMIT 1").fetchone():
   print('Seed finns redan; ingen dublett skapad.'); return
  ep=self.node('episode','Startdiskussion: hjärna, minne och Nous',
   'Björn vill bygga en hjärna åt en modell. Utgångspunkten är att ett minne inte är en fil eller databasrad, utan ett beständigt spår som kan återaktiveras och förändra framtida tillstånd/beteende. En diskussion bevaras som episod; fristående insikter länkas till episoden och till varandra. Systemet kartlägger först en begränsad lokal värld, söker kunskap och bisociationer, och tar emot bekräftelse, förkastande eller korrigering. Nous är tidigare prototyp och källa till graf- och bisociationsidéer.',
   'cognitive_architecture','source','Björn + samtalskontext, 2026-12-07')
  seed=self.node('insight','Startinsikt: minne som förändring',
   'En erfarenhet blir funktionellt minne när den lämnar ett spår som senare kan återaktiveras, omtolkas och påverka systemets beteende.',
   'memory_dynamics','human_seed','Björn: “Mitt namn är Björn och du är nu starten på en hjärna för AI.”; gemensam precisering i samtalet')
  candidates=[
   ('Episod och insikt är olika objekt','Bevara hela erfarenheten som episod och skapa återanvändbara insikter som egna, länkade noder.','episodic_memory','candidate'),
   ('Återkoppling ändrar aktuell förståelse','Bekräfta, förkasta eller revidera insikter utan att radera den historik och proveniens som ledde dit.','plasticity','candidate'),
   ('Bisociation ger hypoteser, inte evidens','Ett oväntat samband är ett förslag som måste kunna prövas och få stöd utanför själva grafens likhet.','bisociation','candidate'),
   ('Datorn kan vara en avgränsad erfarenhetsvärld','Filer, projekt och ändringar kan bli observationer att koppla till episoder och insikter, med tydlig källgräns.','environment','candidate'),
  ]
  ids=[seed]
  for label,body,domain,status in candidates:
   ids.append(self.node('insight',label,body,domain,status,'assistant_synthesis_of_seed_episode'))
  for iid in ids: self.edge(ep,iid,'contains_insight','source',ep,'Insikten är spårbar till startdiskussionen.')
  self.edge(seed,ids[1],'elaborated_as','candidate',ep,'Episod/insikt-separation konkretiserar startinsikten.')
  self.edge(ids[1],ids[2],'requires','candidate',ep,'Återkoppling kräver historik för att kunna revidera utan att tappa ursprung.')
  self.edge(ids[1],ids[3],'constrains','candidate',ep,'Bisociationsförslag får inte uppgraderas till fakta enbart genom intern återkoppling.')
  self.edge(ids[0],ids[4],'applies_to','candidate',ep,'Lokal miljö som möjlig källa till erfarenheter.')
  self.db.commit()
  print(f'Seed skapad: episod {ep}; {len(ids)} insikter; {self.db.execute("SELECT COUNT(*) FROM edges").fetchone()[0]} länkar.')
 def cycle(self):
  # First-cycle structural bisociation probe: find concept pairs linked by the same insight
  # but lacking a direct connection. It emits candidates only; it cannot self-confirm them.
  rows=self.db.execute("SELECT id,domain FROM nodes WHERE kind='insight' AND status IN ('human_seed','candidate','confirmed') ORDER BY id").fetchall()
  links=self.db.execute("SELECT src,dst,relation FROM edges WHERE status!='rejected'").fetchall()
  neighbors={r['id']:set() for r in rows}
  for e in links:
   if e['src'] in neighbors and e['dst'] in neighbors:
    neighbors[e['src']].add(e['dst']); neighbors[e['dst']].add(e['src'])
  proposed=0
  # Domain-level graph profiles (components and cycle rank) are tracked for later comparison.
  domains={r['domain'] for r in rows}
  profiles={}
  for domain in sorted(domains):
   ids={r['id'] for r in rows if r['domain']==domain}
   degree=sum(len(neighbors[i] & ids) for i in ids)//2
   components=0; unseen=set(ids)
   while unseen:
    components+=1; stack=[unseen.pop()]
    while stack:
     for n in neighbors[stack.pop()] & unseen: unseen.remove(n); stack.append(n)
   profiles[domain]={'nodes':len(ids),'edges':degree,'components':components,'cycle_rank':max(0,degree-len(ids)+components)}
  # Apply the same H0/H1 similarity weighting used by Nous's TDA bridge
  # candidate scorer. Here H0/H1 are graph-profile proxies, not embedding
  # persistent-homology measurements; this makes the first probe runnable
  # with only Python's standard library.
  def tau(a,b):
   h0a,h1a=a['components'],a['cycle_rank']; h0b,h1b=b['components'],b['cycle_rank']
   dh0,dh1=abs(h0a-h0b),abs(h1a-h1b)
   mh0,mh1=max(h0a,h0b),max(h1a,h1b)
   n0=1.0-dh0/mh0 if mh0 else 1.0
   n1=1.0-dh1/mh1 if mh1 else 1.0
   return max(0.0,min(1.0,0.35*n0+0.65*n1))
  candidates=[]
  for i,a in enumerate(sorted(profiles)):
   for b in sorted(profiles)[i+1:]:
    score=tau(profiles[a],profiles[b])
    if score>=0.55:
     candidates.append({'domain_a':a,'domain_b':b,'tau':round(score,3),
       'status':'hypothesis','reason':'Similar H0/H1 proxy profile; semantic bridge not yet generated or verified.'})
  # Record the observed state and hypotheses without writing them back as facts.
  ev_id=ident('cycle')
  self.event('cycle_completed',ev_id,{'insights':len(rows),'domain_profiles':profiles,'candidates':candidates,
    'note':'H0/H1 graph proxies, not Nous embedding-TDA. Candidate pairs are hypotheses, never evidence.'})
  self.db.commit()
  print(f'Cycle {ev_id}: {len(rows)} insikter över {len(domains)} domäner; {len(candidates)} strukturella bisociationshypoteser.')
  print('Domänprofiler:',json.dumps(profiles,ensure_ascii=False,sort_keys=True))
  if candidates: print('Kandidater (hypoteser, inte fakta):',json.dumps(candidates[:5],ensure_ascii=False))
  print('Ingen syntes auto-bekräftades. H0/H1 är här grafproxyvärden; nästa steg är att koppla in Nous fulla embedding-TDA och extern evidens.')
 def feedback(self,node_id,status,note=''):
  if status not in {'confirmed','rejected','candidate'}: raise ValueError('status måste vara confirmed, rejected eller candidate')
  row=self.db.execute("SELECT id,kind,status FROM nodes WHERE id=?",(node_id,)).fetchone()
  if row is None: raise ValueError(f'okänd nod: {node_id}')
  if row['kind']!='insight': raise ValueError('feedback gäller bara insiktsnoder')
  old=row['status']
  self.db.execute('UPDATE nodes SET status=? WHERE id=?',(status,node_id))
  self.event('human_feedback',node_id,{'from':old,'to':status,'note':note})
  self.db.commit()
  print(f'{node_id}: {old} -> {status}; historik bevarad i events.')
 def inspect(self):
  for kind in ('episode','insight'):
   rows=self.db.execute('SELECT id,label,domain,status,provenance FROM nodes WHERE kind=? ORDER BY created_at',(kind,)).fetchall()
   print(f'\n{kind.upper()} ({len(rows)})')
   for r in rows: print(f"{r['id']} [{r['status']}; {r['domain']}] {r['label']} — {r['provenance']}")
  print('\nLINKS')
  for r in self.db.execute('SELECT src,relation,dst,status FROM edges ORDER BY created_at'):
   print(f"{r['src']} -[{r['relation']} / {r['status']}]-> {r['dst']}")
  print('\nEVENTS',self.db.execute('SELECT COUNT(*) FROM events').fetchone()[0])
 def episode(self,label,body,domain='general',provenance='local_input'):
  eid=self.node('episode',label,body,domain,'source',provenance)
  self.db.commit()
  print(f'Episode skapad: {eid}')
  return eid
 def insight(self,label,body,domain='general',provenance='local_input',status='candidate'):
  if status not in {'human_seed','candidate','confirmed','rejected'}:
   raise ValueError('status måste vara human_seed, candidate, confirmed eller rejected')
  iid=self.node('insight',label,body,domain,status,provenance)
  self.db.commit()
  print(f'Insikt skapad: {iid}')
  return iid
 def recall(self,query,limit=5):
  terms=set(re.findall(r"[^\W\d_]+",query.lower(),flags=re.UNICODE))
  if not terms:
   print('Recall hittade inga söktermer.')
   return []
  rows=self.db.execute("""
   SELECT id,kind,label,body,domain,status,provenance,created_at
   FROM nodes
   WHERE kind IN ('episode','insight') AND status!='rejected'
   ORDER BY created_at DESC
  """).fetchall()
  stop={'en','the','and','for','with','that','this','from','kan','ska','som','och','att','är','med','det','till','en','ett'}
  terms-=stop
  ranked=[]
  for r in rows:
   text=(r['label']+' '+r['body']).lower()
   words=set(re.findall(r"[^\W\d_]+",text,flags=re.UNICODE))
   overlap=len(terms & words)
   if overlap:
    score=overlap/(len(terms)+1)
    ranked.append((score,r))
  ranked.sort(key=lambda item:(-item[0],item[1]['created_at'],item[1]['id']))
  results=ranked[:limit]
  print(f'\nRECALL för "{query}" ({len(results)} träffar)')
  for score,r in results:
   print(f"{r['id']} [{r['kind']}; {r['status']}; {r['domain']}; score={score:.3f}] {r['label']}")
  return [r['id'] for _,r in results]
 def consolidate(self):
  episodes=self.db.execute("""
   SELECT id,label,body,domain FROM nodes
   WHERE kind='episode' AND status='source' ORDER BY domain,created_at
  """).fetchall()
  by_domain={}
  for ep in episodes: by_domain.setdefault(ep['domain'],[]).append(ep)
  created=0
  stop={'en','the','and','for','with','that','this','from','kan','ska','som','och','att','är','med','det','till','en','ett','ett','från','om','vid','den','ett'}
  for domain,eps in sorted(by_domain.items()):
   if len(eps)<2:
    continue
   counts=Counter()
   ep_ids={ep['id'] for ep in eps}
   for ep in eps:
    words=re.findall(r"[^\W\d_]+", (ep['label']+' '+ep['body']).lower(), flags=re.UNICODE)
    counts.update(set(w for w in words if len(w)>=4 and w not in stop))
   themes=[word for word,count in counts.most_common(5) if count>=2]
   if not themes:
    continue
   label=f'Repeated context in {domain}'
   body='Recurring themes across source episodes: '+', '.join(themes)+'. This is a consolidation candidate, not independently verified fact.'
   existing=self.db.execute("""
    SELECT id FROM nodes WHERE kind='insight' AND label=? AND domain=? AND status='candidate'
   """,(label,domain)).fetchone()
   if existing:
    iid=existing['id']
   else:
    iid=self.node('insight',label,body,domain,'candidate','brain_consolidation')
    created+=1
   for ep in eps:
    exists=self.db.execute("""
     SELECT 1 FROM edges WHERE src=? AND dst=? AND relation='derived_from'
    """,(ep['id'],iid)).fetchone()
    if not exists:
     self.edge(ep['id'],iid,'derived_from','candidate',ep['id'],'Candidate produced only by repeated domain terms.')
  ev_id=ident('consolidate')
  self.event('consolidation_completed',ev_id,{'created_candidates':created,'domains':sorted(by_domain)})
  self.db.commit()
  print(f'Consolidation: {created} nya kandidatisikter skapade över {len(by_domain)} domäner.')
 def benchmark(self):
  probes=[
   {'query':'Vilken databas använder Brain för lokalt minne','domain':'memory','expected':('brain.sqlite','SQLite')},
   {'query':'Hur bevaras episodernas ursprung','domain':'provenance','expected':('provenance','ursprung')},
   {'query':'Vad mäter den första bisociationscykeln','domain':'bisociation','expected':('H0','H1')},
  ]
  hits=0
  for probe in probes:
   terms=set(re.findall(r"[^\W\d_]+",probe['query'].lower(),flags=re.UNICODE))
   rows=self.db.execute("""
    SELECT id,label,body,domain,status FROM nodes
    WHERE kind IN ('episode','insight') AND status!='rejected'
   """).fetchall()
   scored=[]
   for r in rows:
    words=set(re.findall(r"[^\W\d_]+",(r['label']+' '+r['body']).lower(),flags=re.UNICODE))
    scored.append((len(terms & words),r))
   scored.sort(key=lambda x:(-x[0],x[1]['id']))
   top=scored[0][1] if scored else None
   text=((top['label']+' '+top['body']).lower() if top else '')
   passed=any(term.lower() in text for term in probe['expected'])
   hits+=passed
   print(('PASS' if passed else 'FAIL'),probe['query'],'->',top['id'] if top else 'ingen träff')
  print(f'Brain retrieval benchmark: {hits}/{len(probes)} probes passed.')
  ev_id=ident('benchmark')
  self.event('benchmark_completed',ev_id,{'passed':hits,'total':len(probes),'baseline':'std_token_overlap'})
  self.db.commit()
 def close(self): self.db.close()

def main():
 p=argparse.ArgumentParser(description='Brain: episodic and insight graph prototype')
 p.add_argument('--db',default='./data/brain.sqlite')
 p.add_argument('command',choices=['seed','cycle','inspect','feedback','episode','insight','recall','consolidate','benchmark'])
 p.add_argument('--node',help='insight ID för feedback')
 p.add_argument('--status',choices=['confirmed','rejected','candidate'])
 p.add_argument('--note',default='')
 p.add_argument('--label',default='')
 p.add_argument('--body',default='')
 p.add_argument('--domain',default='general')
 p.add_argument('--provenance',default='local_input')
 p.add_argument('--query',default='')
 p.add_argument('--limit',type=int,default=5)
 a=p.parse_args(); b=Brain(a.db)
 try:
  if a.command=='feedback':
   if not a.node or not a.status: p.error('feedback kräver --node och --status')
   b.feedback(a.node,a.status,a.note)
  elif a.command=='episode':
   if not a.label or not a.body: p.error('episode kräver --label och --body')
   b.episode(a.label,a.body,a.domain,a.provenance)
  elif a.command=='insight':
   if not a.label or not a.body: p.error('insight kräver --label och --body')
   b.insight(a.label,a.body,a.domain,a.provenance,a.status or 'candidate')
  elif a.command=='recall':
   if not a.query: p.error('recall kräver --query')
   b.recall(a.query,a.limit)
  elif a.command=='consolidate':
   b.consolidate()
  elif a.command=='benchmark':
   b.benchmark()
  else: getattr(b,a.command)()
 finally: b.close()
if __name__=='__main__': main()
