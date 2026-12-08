import tempfile
import unittest
import io
import re
import urllib.error
from unittest.mock import patch
from pathlib import Path

from brain import Brain
from memory_ablation import build_tasks, run_ablation
from memory_transfer import build_tasks as build_transfer_tasks, run_transfer
from harness import Cockpit, Generation, LanguageNode, OllamaAdapter
from model_pilot import (
 ask_candidates,
 builtin_sum,
 lambda_sum,
 evaluate_candidate,
 validate_candidate_code,
 extract_candidate_code,
)
from retrieval_eval import QueryCase, calculate_metrics, run_evaluation


class BrainTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.db=Brain(str(Path(self.tmp.name)/'brain.sqlite'))
 def tearDown(self):
  self.db.close()
  self.tmp.cleanup()

 def test_episode_and_recall_preserve_source(self):
  eid=self.db.episode('Projektminne','Projektet använder SQLite som lokalt eventledgerminne.','memory','test')
  before=self.db.db.execute('SELECT body FROM nodes WHERE id=?',(eid,)).fetchone()[0]
  hits=self.db.recall('SQLite lokalt minne',10)
  self.assertIn(eid,hits)
  after=self.db.db.execute('SELECT body FROM nodes WHERE id=?',(eid,)).fetchone()[0]
  self.assertEqual(before,after)

 def test_retrieval_metrics_count_relevance_and_negative_queries(self):
  queries=(
   QueryCase('positive_hit','development','',frozenset({'a'})),
   QueryCase(
    'hard_negative','development','',frozenset(),hard_negative=True,
   ),
   QueryCase('positive_miss','development','',frozenset({'d'})),
  )
  metrics=calculate_metrics(
   queries,
   {'positive_hit':['a','b'],'hard_negative':['c'],'positive_miss':[]},
   top_k=3,
  )
  self.assertEqual(metrics['true_positives'],1)
  self.assertEqual(metrics['false_positives'],2)
  self.assertEqual(metrics['false_negatives'],1)
  self.assertEqual(metrics['precision'],0.3333)
  self.assertEqual(metrics['recall'],0.5)
  self.assertEqual(metrics['f1'],0.4)
  self.assertEqual(metrics['precision_at_k'],0.1111)
  self.assertEqual(metrics['negative_query_false_positive_rate'],1.0)
  self.assertEqual(metrics['hard_negative_false_positive_rate'],1.0)

 def test_retrieval_threshold_uses_development_split_only(self):
  summary=run_evaluation()
  sweep=summary['threshold_selection']['threshold_sweep']
  best=max(
   sweep,
   key=lambda result: (
    result['f1'],
    result['recall'],
    result['precision'],
    -result['threshold'],
   ),
  )
  selected=summary['threshold_selection']['selected_threshold']
  self.assertEqual(selected,best['threshold'])
  self.assertEqual(summary['held_out_current_cockpit']['threshold'],0.3)
  self.assertEqual(summary['held_out_selected']['threshold'],selected)
  self.assertEqual(summary['development_query_count'],12)
  self.assertEqual(summary['held_out_query_count'],6)

 def test_feedback_preserves_episode_and_records_history(self):
  iid=self.db.insight('Minnesregel','Feedback får ändra aktuell status.','plasticity','test')
  self.db.feedback(iid,'confirmed','Bekräftad i test')
  node=self.db.db.execute('SELECT status FROM nodes WHERE id=?',(iid,)).fetchone()
  event=self.db.db.execute(
   "SELECT payload_json FROM events WHERE event_type='human_feedback' AND object_id=?",(iid,)
  ).fetchone()
  self.assertEqual(node['status'],'confirmed')
  self.assertIn('"from": "candidate"',event['payload_json'])

 def test_consolidation_creates_hypothesis_from_two_episodes(self):
  a=self.db.episode('Första observationen','Projektet använder SQLite och återhämtning.','memory','test')
  b=self.db.episode('Andra observationen','Projektet använder SQLite och konsolidering.','memory','test')
  self.db.consolidate()
  rows=self.db.db.execute(
   "SELECT id FROM nodes WHERE kind='insight' AND status='candidate' AND domain='memory'"
  ).fetchall()
  self.assertTrue(rows)
  for r in rows:
   source_links=self.db.db.execute(
    "SELECT COUNT(*) FROM edges WHERE dst=? AND src IN (?,?) AND relation='derived_from'",
    (r['id'],a,b),
   ).fetchone()[0]
   self.assertGreaterEqual(source_links,2)

 def test_rejected_insights_are_not_recalled(self):
  iid=self.db.insight('Unik källa','Sällsyntpåstående123 ska inte återhämtas efter avslag.','test','test')
  self.db.feedback(iid,'rejected','Avvisad i test')
  hits=self.db.recall('Sällsyntpåstående123',10)
  self.assertNotIn(iid,hits)

 def test_episode_updates_bounded_working_and_procedural_memory(self):
  for i in range(12):
   self.db.episode(
    f'Minnesepisod {i}',
    f'Observation nummer {i} om konsolidering.',
    'memory',
    'test',
   )
  b=Brain(str(Path(self.tmp.name)/'second.sqlite'),working_capacity=10)
  for i in range(12):
   b.episode(f'Episod {i}',f'Samma observation {i}.','memory','test')
  self.assertEqual(b.db.execute('SELECT COUNT(*) FROM working_memory').fetchone()[0],10)
  source_counts=b.db.execute(
   "SELECT stat_value FROM procedural_stats WHERE stat_key='source_counts'"
  ).fetchone()
  self.assertIsNotNone(source_counts)
  b.close()

 def test_consolidation_writes_support_weighted_semantic_fact(self):
  ep=self.db.episode('Första källan','Projektet använder arbetsminne.','memory','test')
  src=self.db.insight('Arbetsminne','Arbetsminne håller aktuell episod aktiv.','memory','test')
  tgt=self.db.insight('Aktiv episod','Aktuella episoder kommer från arbetsminnet.','memory','test')
  self.db.edge(src,tgt,'reinforces','candidate',ep,'Återkommande relation i test.')
  self.db.edge(src,tgt,'reinforces','candidate',ep,'Ny erfarenhet av samma relation.')
  self.db.consolidate()
  fact=self.db.db.execute(
   "SELECT support_count,avg_evidence FROM semantic_facts "
   "WHERE src=? AND relation='reinforces' AND tgt=?",
   ('Arbetsminne','Aktiv episod'),
  ).fetchone()
  self.assertIsNotNone(fact)
  self.assertGreaterEqual(fact['support_count'],2)

 def test_verified_experiment_promotes_reusable_procedure(self):
  ep=self.db.episode('Rust benchmark','CPU-bundet Python-hotspot jämförs med Rust.','engineering','test')
  candidate=self.db.insight('Rust för hotspots','Använd Rust bara när profilerad kod är ren CPU-arbetssök.','engineering','test')
  eid=self.db.experiment(
   ep,candidate,True,
   tests=['unit behavior','benchmark'],
   metrics={'speedup':2.4,'baseline_ms':100,'candidate_ms':42},
   rationale='Både beteende och hastighet förbättrades.',
  )
  node=self.db.db.execute('SELECT status FROM nodes WHERE id=?',(candidate,)).fetchone()
  procedure=self.db.db.execute('SELECT status,success_count,evidence_refs_json FROM procedures WHERE insight_id=?',(candidate,)).fetchone()
  experiment=self.db.db.execute('SELECT verdict,passed FROM experiments WHERE id=?',(eid,)).fetchone()
  self.assertEqual(node['status'],'verified')
  self.assertEqual(procedure['status'],'verified')
  self.assertEqual(procedure['success_count'],1)
  self.assertIn(eid,procedure['evidence_refs_json'])
  self.assertEqual(experiment['verdict'],'verified')
  self.assertEqual(experiment['passed'],1)

 def test_failed_experiment_discards_candidate_and_records_failure(self):
  ep=self.db.episode('I/O benchmark','I/O-bundet Python-hotspot jämförs med kandidat.','engineering','test')
  candidate=self.db.insight('Rust för I/O','Rust bör förbättra en I/O-flaskhals.','engineering','test')
  eid=self.db.experiment(
   ep,candidate,False,
   tests=['unit behavior','benchmark'],
   metrics={'speedup':1.02},
   rationale='Ingen relevant förbättring.',
  )
  node=self.db.db.execute('SELECT status FROM nodes WHERE id=?',(candidate,)).fetchone()
  event=self.db.db.execute(
   "SELECT payload_json FROM events WHERE event_type='experiment_completed' AND object_id=?",(eid,)
  ).fetchone()
  self.assertEqual(node['status'],'discarded')
  self.assertIn('"passed": false',event['payload_json'])

 def test_local_model_pilot_candidate_preserves_behavior(self):
  values=list(range(1000))
  self.assertEqual(lambda_sum(values),builtin_sum(values))

 def test_generated_candidate_validator_accepts_bounded_sum(self):
  validate_candidate_code("def candidate(values):\n    return sum(values)\n")

 def test_generated_candidate_validator_rejects_process_or_import_access(self):
  with self.assertRaises(ValueError):
   validate_candidate_code("import subprocess\ndef candidate(values):\n    return subprocess.run(['true'])\n")

 def test_generated_candidate_extracts_first_procedure_function(self):
  candidate=extract_candidate_code({
   "name":"loop",
   "procedure":"def loop_sum(values):\n    total = 0\n    for value in values:\n        total += value\n    return total\n",
  })
  validate_candidate_code(candidate)
  self.assertIn("def candidate(values):",candidate)

 def test_generated_candidate_runs_in_isolated_subprocess(self):
  measured=evaluate_candidate(
   "def candidate(values):\n    return sum(values)\n",
   list(range(100)),
   list(range(100,200)),
   repeats=3,
  )
  self.assertTrue(measured["training_correct"])
  self.assertTrue(measured["held_out_correct"])

 def test_local_model_pilot_reports_http_500(self):
  error=urllib.error.HTTPError(
   'http://127.0.0.1:11434/api/generate',500,'Internal Server Error',
   {},io.BytesIO(b'runner failed'),
  )
  with patch('model_pilot.urllib.request.urlopen',side_effect=error), patch('model_pilot.time.sleep'):
   with self.assertRaisesRegex(RuntimeError,'Ollama HTTP 500'):
    ask_candidates()

 def test_memory_ablation_task_set_is_reproducible(self):
  self.assertEqual(build_tasks(1234),build_tasks(1234))
  self.assertNotEqual(build_tasks(1234),build_tasks(5678))

 def test_memory_ablation_records_paired_trials_and_retrieval_effect(self):
  def answer_from_memory(model,question,memory_context,generation_seed):
   match=re.search(r'=(CODE-\d+)\.',memory_context)
   return (match.group(1) if match else 'UNKNOWN',1.0)

  path=Path(self.tmp.name)/'ablation-ledger.sqlite'
  with patch('memory_ablation.ask_memory_question',side_effect=answer_from_memory):
   summary=run_ablation(str(path),repetitions=1,seed=1234)
  ledger=Brain(str(path))
  try:
   rows=ledger.db.execute(
    'SELECT arm,correct,memory_context FROM memory_trials WHERE run_id=?',
    (summary['run_id'],),
   ).fetchall()
   self.assertEqual(len(rows),12)
   self.assertEqual(summary['memory_accuracy'],1.0)
   self.assertEqual(summary['no_memory_accuracy'],0.0)
   self.assertEqual(summary['paired_accuracy_delta'],1.0)
   self.assertTrue(all(row['correct'] for row in rows if row['arm']=='with_memory'))
   self.assertTrue(all(not row['memory_context'] for row in rows if row['arm']=='without_memory'))
   event=ledger.db.execute(
    "SELECT COUNT(*) FROM events WHERE event_type='memory_evaluation_completed' "
    "AND object_id=?",
    (summary['run_id'],),
   ).fetchone()[0]
   self.assertEqual(event,1)
  finally:
   ledger.close()

 def test_memory_transfer_compares_lexical_and_keyed_procedures(self):
  seed=12345
  expected_by_question={
   task['question']:task['expected'] for task in build_transfer_tasks(seed)
  }

  def apply_if_rule_retrieved(
   model,question,memory_context,generation_seed,direct_instruction=False
  ):
   base_question=question.split('\nExplicit procedure: ',1)[0]
   if direct_instruction:
    self.assertFalse(memory_context)
    return expected_by_question[base_question],1.0
   if memory_context:
    return expected_by_question[base_question],1.0
   return 'UNKNOWN',1.0

  path=Path(self.tmp.name)/'transfer-ledger.sqlite'
  with patch('memory_transfer.ask_memory_question',side_effect=apply_if_rule_retrieved):
   summary=run_transfer(str(path),repetitions=1,seed=seed)
  ledger=Brain(str(path))
  try:
   rows=ledger.db.execute(
    'SELECT arm,correct,memory_context,question FROM memory_trials WHERE run_id=?',
    (summary['run_id'],),
   ).fetchall()
   self.assertEqual(len(rows),36)
   self.assertEqual(summary['accuracy']['without_memory'],0.0)
   self.assertEqual(summary['accuracy']['lexical_recall'],1.0)
   self.assertEqual(summary['accuracy']['keyed_procedure'],1.0)
   self.assertEqual(summary['accuracy']['direct_instruction'],1.0)
   self.assertEqual(summary['retrieval_hit_rate']['lexical_recall'],1.0)
   self.assertEqual(summary['retrieval_hit_rate']['keyed_procedure'],1.0)
   self.assertEqual(summary['retrieval_hit_rate']['direct_instruction'],0.0)
   self.assertTrue(all(not row['memory_context'] for row in rows if row['arm']=='without_memory'))
   self.assertTrue(all(
    not row['memory_context'] and '\nExplicit procedure: ' in row['question']
    for row in rows if row['arm']=='direct_instruction'
   ))
   event=ledger.db.execute(
    "SELECT COUNT(*) FROM events WHERE event_type='memory_evaluation_completed' "
    "AND object_id=?",
    (summary['run_id'],),
   ).fetchone()[0]
   self.assertEqual(event,1)
  finally:
   ledger.close()

 def test_cockpit_persists_one_model_turn_with_provenance(self):
  self.db.episode(
   'SQLite memory source',
   'The project stores local memory in SQLite.',
   'project',
   'human_source',
  )

  class FakeAdapter:
   def __init__(self):
    self.prompts=[]

   def generate(self,_prompt):
    self.prompts.append(_prompt)
    return Generation('fake-model','A sourced answer.',2.5)

  adapter=FakeAdapter()
  node=LanguageNode('general','Answer one bounded question.',adapter)
  cockpit=Cockpit(self.db,node)
  with patch('builtins.print'):
   result=cockpit.turn('Where does the project store local memory?')
  episode=self.db.db.execute(
   'SELECT body,domain,status,provenance FROM nodes WHERE id=?',
   (result.episode_id,),
  ).fetchone()
  events=self.db.db.execute(
   'SELECT event_type FROM events WHERE object_id=? ORDER BY seq',
   (result.turn_id,),
  ).fetchall()
  self.assertEqual(result.response,'A sourced answer.')
  self.assertEqual(result.memory_ids,tuple(
   row['id'] for row in self.db.db.execute(
    'SELECT id FROM nodes WHERE kind="episode" AND label="SQLite memory source"'
   ).fetchall()
  ))
  self.assertEqual(episode['domain'],'harness_turn')
  self.assertEqual(episode['status'],'source')
  self.assertEqual(episode['provenance'],'model_generated:fake-model;node=general')
  self.assertIn('A sourced answer.',episode['body'])
  self.assertIn('human_source',adapter.prompts[0])
  self.assertEqual(
   [row['event_type'] for row in events],
   ['harness_turn_started','harness_turn_completed'],
  )
  self.assertEqual(
   self.db.db.execute(
    "SELECT COUNT(*) FROM nodes WHERE kind='insight'"
   ).fetchone()[0],
   0,
  )

 def test_cockpit_records_model_failure_without_claiming_success(self):
  class FailingAdapter:
   def generate(self,_prompt):
    raise RuntimeError('local model unavailable')

  node=LanguageNode('general','Answer one bounded question.',FailingAdapter())
  cockpit=Cockpit(self.db,node)
  with patch('builtins.print'):
   with self.assertRaisesRegex(RuntimeError,'local model unavailable'):
    cockpit.turn('A bounded question')
  events=self.db.db.execute(
   'SELECT event_type,payload_json FROM events '
   "WHERE event_type LIKE 'harness_turn_%' ORDER BY seq"
  ).fetchall()
  self.assertEqual(
   [row['event_type'] for row in events],
   ['harness_turn_started','harness_turn_failed'],
  )
  self.assertIn('A bounded question',events[0]['payload_json'])
  self.assertIn('local model unavailable',events[1]['payload_json'])

 def test_cockpit_filters_weak_memory_matches(self):
  source_id=self.db.episode(
   'Instruction boilerplate',
   'Return only the requested answer.',
   'project',
   'human_source',
  )

  class FakeAdapter:
   def generate(self,_prompt):
    return Generation('fake-model','No weak evidence used.',1.0)

  node=LanguageNode('general','Answer one bounded question.',FakeAdapter())
  question='Zorvex blintara wuglet. Return only ORBITAL_GOAT.'
  with patch('builtins.print'):
   self.assertIn(
    source_id,
    self.db.recall(question),
   )
   result=Cockpit(self.db,node).turn(question)
  self.assertEqual(result.memory_ids,())

 def test_harness_enforces_local_and_input_bounds(self):
  with self.assertRaisesRegex(ValueError,'loopback'):
   OllamaAdapter(base_url='http://example.com:11434')

  class FakeAdapter:
   def generate(self,_prompt):
    return Generation('fake-model','Unused.',1.0)

  node=LanguageNode('general','Answer one bounded question.',FakeAdapter())
  with self.assertRaisesRegex(ValueError,'12000'):
   Cockpit(self.db,node).turn('x'*12001)
  self.assertEqual(
   self.db.db.execute(
    "SELECT COUNT(*) FROM events WHERE event_type='harness_turn_started'"
   ).fetchone()[0],
   0,
  )

 def test_cockpit_caps_context_excerpt_without_changing_source(self):
  source_body='cobalt '+'x'*2400
  source_id=self.db.episode(
   'Cobalt source',
   source_body,
   'project',
   'human_source',
  )

  class FakeAdapter:
   def __init__(self):
    self.prompt=''

   def generate(self,prompt):
    self.prompt=prompt
    return Generation('fake-model','Context bounded.',1.0)

  adapter=FakeAdapter()
  node=LanguageNode('general','Answer one bounded question.',adapter)
  with patch('builtins.print'):
   result=Cockpit(self.db,node).turn('cobalt')
  source=self.db.db.execute(
   'SELECT body FROM nodes WHERE id=?',(source_id,)
  ).fetchone()
  transcript=self.db.db.execute(
   'SELECT body FROM nodes WHERE id=?',(result.episode_id,)
  ).fetchone()['body']
  self.assertIn('[truncated for model context]',adapter.prompt)
  self.assertEqual(source['body'],source_body)
  self.assertIn('[truncated for model context]',transcript)


if __name__=='__main__':
 unittest.main()
