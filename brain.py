#!/usr/bin/env python3
"""Tiny, append-only episodic/insight graph prototype. Python standard library only."""
from __future__ import annotations
import argparse, json, sqlite3, uuid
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
 def close(self): self.db.close()

def main():
 p=argparse.ArgumentParser(description='Brain: episodic and insight graph prototype')
 p.add_argument('--db',default='./data/brain.sqlite')
 p.add_argument('command',choices=['seed','cycle','inspect','feedback'])
 p.add_argument('--node',help='insight ID för feedback')
 p.add_argument('--status',choices=['confirmed','rejected','candidate'])
 p.add_argument('--note',default='')
 a=p.parse_args(); b=Brain(a.db)
 try:
  if a.command=='feedback':
   if not a.node or not a.status: p.error('feedback kräver --node och --status')
   b.feedback(a.node,a.status,a.note)
  else: getattr(b,a.command)()
 finally: b.close()
if __name__=='__main__': main()
