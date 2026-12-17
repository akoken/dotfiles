"""Exercise externally observable review-record safety decisions and CLI behavior."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'config/skills/code-review-expert2/scripts/review_record.py'
SPEC = importlib.util.spec_from_file_location('review_record', SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
BASE, HEAD, PRIOR = 'a' * 40, 'b' * 40, 'c' * 40
EXPECTED_REQUIREMENTS = {'R1': 'First page starts at offset zero'}


def inventory_args(folder):
    path = folder / 'expected-requirements.json'
    path.write_text(json.dumps(EXPECTED_REQUIREMENTS))
    return ['--expected-requirements', str(path)]


def record():
    return {
        'schema_version': 1, 'profile': 'general',
        'subject': {'base': BASE, 'head': HEAD, 'patch_digest': None},
        'contract': {'state': 'resolved', 'evidence': ['issue:321']},
        'coverage': {'mode': 'full', 'files': [
            {'path': 'src/paging.py', 'state': 'reviewed', 'evidence': ['static:src/paging.py:2']}
        ], 'dimensions_complete': True, 'context_complete': True,
            'baseline_head': None, 'delta_files': []},
        'checks': [{'id': 'tests', 'required': True, 'status': 'passed',
                    'attribution': 'not_applicable', 'head': HEAD, 'evidence': ['run:tests:exit-0']}],
        'findings': [],
        'requirements': [{'id': 'R1', 'text': 'First page starts at offset zero', 'state': 'met',
                          'implementation': ['src/paging.py:2'], 'verification': ['run:tests:exit-0']}],
        'verification_gaps': [], 'claimed_verdict': 'APPROVE',
    }


def finding(**overrides):
    value = {'id': 'F1', 'severity': 'Minor', 'route': 'finding', 'status': 'open',
             'verified': True, 'origin': 'change', 'defect': True, 'reachable': True,
             'anchors': ['changed:src/paging.py:2'], 'evidence': ['static:offset(1,10)=10'],
             'blocking_reasons': []}
    value.update(overrides)
    return value


class ReviewRecordTests(unittest.TestCase):
    def evaluate(self, value, **options):
        params = {'min_schema': 1, 'expected_profile': 'general', 'expected_base': BASE, 'expected_head': HEAD,
                  'changed_files': ['src/paging.py'], 'required_checks': ['tests'],
                  'policy_known': True, 'expected_requirements': EXPECTED_REQUIREMENTS}
        params.update(options)
        return MODULE.evaluate(value, **params)

    def test_untrusted_profile_cannot_bypass_self_or_peer_policy(self):
        value = record()
        value['findings'] = [finding(defect=False)]
        for profile in ('general', 'aura-peer'):
            with self.subTest(profile=profile):
                value['profile'] = profile
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value, expected_profile='aura-self')
        value = record()
        value['contract'] = {'state': 'missing_reference', 'evidence': ['missing issue']}
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value, expected_profile='aura-peer')

    def test_general_no_contract_is_distinct_from_unavailable(self):
        value = record()
        value['contract'] = {'state': 'none', 'evidence': []}
        value['requirements'] = []
        self.assertEqual('APPROVE', self.evaluate(value, expected_requirements=None)['verdict'])
        value['contract'] = {'state': 'unavailable', 'evidence': ['issue API unavailable']}
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        self.assertEqual('NEEDS_REVIEW', self.evaluate(value, expected_requirements=None)['verdict'])

    def test_reverted_delta_path_requires_documented_full_fallback(self):
        value = record()
        value['coverage'].update(mode='delta', baseline_head=PRIOR, delta_files=['src/reverted.py'])
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'perform a full review'):
            self.evaluate(value, baseline_head=PRIOR, delta_files=['src/reverted.py'])
        value['coverage'].update(mode='full', baseline_head=None, delta_files=[])
        self.assertEqual('APPROVE', self.evaluate(value)['verdict'])

    def test_unavailable_general_contract_cannot_be_approved(self):
        for state in ('unavailable', 'missing_reference'):
            with self.subTest(state=state):
                value = record()
                value['contract']['state'] = state
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value)

    def test_complete_record_and_stale_revision(self):
        self.assertEqual('APPROVE', self.evaluate(record())['verdict'])
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(record(), expected_head=PRIOR)

    def test_missing_or_downgraded_required_security_check(self):
        value = record()
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        result = self.evaluate(value, required_checks=['tests', 'security-diff'])
        self.assertEqual('NEEDS_REVIEW', result['verdict'])
        self.assertIn('missing required check: security-diff', result['incomplete_reasons'])
        value['checks'].append({'id': 'security-diff', 'required': False, 'status': 'passed',
                                'attribution': 'not_applicable', 'head': HEAD,
                                'evidence': ['specialist:report']})
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value, required_checks=['tests', 'security-diff'])

    def test_unknown_policy_and_unreviewed_file_prevent_approval(self):
        value = record()
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value, policy_known=False)
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        self.assertEqual('NEEDS_REVIEW', self.evaluate(value, policy_known=False)['verdict'])
        value['coverage']['files'][0]['state'] = 'unreviewed'
        self.assertIn('unreviewed file', self.evaluate(value)['incomplete_reasons'])

    def test_requirement_mapping_cannot_claim_unverified_success(self):
        value = record()
        value['requirements'][0]['verification'] = []
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)
        value = record()
        value['requirements'][0]['state'] = 'unmet'
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertIn('requirement:R1', self.evaluate(value)['blockers'])

    def test_author_recorded_criterion_is_met_and_disclosed(self):
        value = record()
        criterion = 'The paid probe has run once and its result is recorded in docs/probe.md'
        value['requirements'][0].update(
            text=criterion,
            implementation=['docs/probe.md:1-30'],
            verification=['author-recorded:docs/probe.md:1-30', 'author-recorded:pr-comment:42'],
            verification_basis='author-recorded')
        value['verification_gaps'] = [{'id': 'raw-probe-artifacts', 'material': False,
                                       'evidence': ['raw logs kept outside the repository']}]
        result = self.evaluate(value, expected_requirements={'R1': criterion})
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(['R1'], result['author_recorded_requirements'])
        value['verification_gaps'][0]['material'] = True
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        self.assertIn('material gap: raw-probe-artifacts',
                      self.evaluate(value, expected_requirements={'R1': criterion})['incomplete_reasons'])
        value = record()
        value['requirements'][0].update(state='unverified', verification=[],
                                        verification_basis='author-recorded')
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'author-recorded basis requires'):
            self.evaluate(value)
        value['requirements'][0].update(state='met', verification=['doc:probe.md'],
                                        verification_basis='hearsay')
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'verification basis'):
            self.evaluate(value)

    def test_minor_regression_blocks_even_without_declared_reason(self):
        value = record()
        value['findings'] = [finding()]
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertIn('finding:F1', self.evaluate(value)['blockers'])
        value['findings'][0]['route'] = 'carried'
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)

    def test_defect_class_lists_instances_without_changing_verdict(self):
        value = record()
        value['findings'] = [finding(**{'class': 'missing null check',
                                        'instances': ['src/a.py:4', 'src/b.py:9', 'src/c.py:2']})]
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertEqual(['finding:F1'], self.evaluate(value)['blockers'])
        for changes in ({'class': ''}, {'class': ['missing null check']}, {'instances': []},
                        {'instances': ['']}, {'instances': 'src/a.py:4'}, {'instances': None}):
            with self.subTest(changes=changes):
                value['findings'] = [finding(**dict({'class': 'missing null check',
                                                     'instances': ['src/a.py:4']}, **changes))]
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value)
        for field in ('class', 'instances'):
            with self.subTest(only=field):
                value['findings'] = [finding(**{field: {'class': 'missing null check',
                                                        'instances': ['src/a.py:4']}[field]})]
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value)

    def test_deferral_does_not_resolve_and_fixed_needs_evidence(self):
        value = record()
        value['findings'] = [finding(status='deferred-with-rationale')]
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertTrue(self.evaluate(value)['blockers'])
        value['findings'][0]['status'] = 'fixed-and-verified'
        value['claimed_verdict'] = 'APPROVE'
        self.assertEqual('APPROVE', self.evaluate(value)['verdict'])
        value['findings'][0]['evidence'] = []
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)

    def test_peer_and_self_minor_quality_decisions_differ(self):
        value = record()
        value['profile'] = 'aura-peer'
        value['findings'] = [finding(defect=False)]
        self.assertEqual('APPROVE', self.evaluate(
            value, expected_profile='aura-peer', expected_requirements=EXPECTED_REQUIREMENTS,
            min_schema=1)['verdict'])
        value['profile'] = 'aura-self'
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        result = self.evaluate(value, expected_profile='aura-self', expected_requirements=EXPECTED_REQUIREMENTS,
                               min_schema=1)
        self.assertEqual([], result['blockers'])
        self.assertEqual(['F1'], result['self_disqualifying'])

    def test_failed_gate_attribution_and_partial_required_run(self):
        for attribution, verdict in [('introduced', 'REQUEST_CHANGES'),
                                     ('pre_existing', 'NEEDS_REVIEW'), ('unknown', 'NEEDS_REVIEW')]:
            with self.subTest(attribution=attribution):
                value = record()
                value['checks'][0].update(status='failed', attribution=attribution)
                value['claimed_verdict'] = verdict
                self.assertEqual(verdict, self.evaluate(value)['verdict'])
        for state in ('pending', 'unavailable', 'skipped'):
            with self.subTest(state=state):
                value = record()
                value['timing'] = {'elapsed_seconds': 5, 'active_review_seconds': 3,
                                   'verification_seconds': 4, 'ci_wait_seconds': None,
                                   'evidence': ['fixture timing log']}
                value['checks'][0]['status'] = state
                value['claimed_verdict'] = 'NEEDS_REVIEW'
                self.assertEqual('NEEDS_REVIEW', self.evaluate(value)['verdict'])

    def test_missing_issue_is_a_peer_blocker_and_a_self_gap(self):
        for profile, verdict in [('aura-peer', 'REQUEST_CHANGES'), ('aura-self', 'NEEDS_REVIEW')]:
            with self.subTest(profile=profile):
                value = record()
                value['profile'] = profile
                value['contract'] = {'state': 'missing_reference', 'evidence': ['PR body has no issue']}
                value['claimed_verdict'] = verdict
                self.assertEqual(verdict, self.evaluate(value, expected_profile=profile, min_schema=1)['verdict'])

    def test_delta_cannot_hide_current_changes_as_prior_coverage(self):
        value = delta_record()
        self.assertEqual('APPROVE', self.evaluate(value, **DELTA)['verdict'])
        value['coverage']['files'][0]['state'] = 'baseline'
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'delta change hidden by baseline'):
            self.evaluate(value, **DELTA)

    def test_dirty_digest_and_file_identity_are_bound(self):
        value = record()
        value['subject']['patch_digest'] = 'd' * 64
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)
        self.assertEqual('APPROVE', self.evaluate(value, expected_patch_digest='d' * 64)['verdict'])
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value, changed_files=['src/other.py'], expected_patch_digest='d' * 64)

    def test_malformed_fields_and_duplicate_ids_fail_closed(self):
        value = record()
        value['coverage']['dimensions_complete'] = 'yes'
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)
        value = record()
        value['checks'].append(copy.deepcopy(value['checks'][0]))
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)

    def test_empty_target_cannot_gain_approval(self):
        value = record()
        value['coverage']['files'] = []
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        self.assertIn('no changed files', self.evaluate(value, changed_files=[])['incomplete_reasons'])

    def test_json_reader_rejects_nonfinite_and_oversized_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'record.json'
            path.write_text('{"value": NaN}')
            with self.assertRaises(MODULE.InvalidRecord):
                MODULE.read_json(path)
            path.write_bytes(b' ' * (MODULE.MAX_BYTES + 1))
            with self.assertRaises(MODULE.InvalidRecord):
                MODULE.read_json(path)

    def test_timing_records_overlap_and_preserves_unknowns_and_verdict(self):
        value = record()
        value['timing'] = {'elapsed_seconds': 180, 'active_review_seconds': 100,
                           'verification_seconds': 90, 'ci_wait_seconds': None,
                           'evidence': ['review-clock.jsonl:1-12']}
        result = self.evaluate(value)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(value['timing'], result['timing'])
        # Concurrent categories may legitimately sum to more than elapsed time.
        value['timing'] = {key: None for key in value['timing']}
        value['timing']['evidence'] = ['No timing clock was available']
        self.assertEqual('APPROVE', self.evaluate(value)['verdict'])
        del value['timing']
        self.assertNotIn('timing', self.evaluate(value))

    def test_timing_rejects_fabrication_shaped_or_inconsistent_values(self):
        template = {'elapsed_seconds': 180, 'active_review_seconds': 100,
                    'verification_seconds': 90, 'ci_wait_seconds': None,
                    'evidence': ['review-clock.jsonl:1-12']}
        for field in ('elapsed_seconds', 'active_review_seconds', 'verification_seconds', 'ci_wait_seconds'):
            for seconds in (True, -1, float('inf'), float('nan'), '12'):
                with self.subTest(field=field, seconds=seconds):
                    value = record()
                    value['timing'] = dict(template, **{field: seconds})
                    with self.assertRaises(MODULE.InvalidRecord):
                        self.evaluate(value)
        for changes in ({'ci_wait_seconds': 181}, {'evidence': []}, {'evidence': ['']}):
            value = record()
            value['timing'] = dict(template, **changes)
            with self.assertRaises(MODULE.InvalidRecord):
                self.evaluate(value)
        value = record()
        value['timing'] = dict(template)
        del value['timing']['elapsed_seconds']
        with self.assertRaises(MODULE.InvalidRecord):
            self.evaluate(value)

    def test_short_timing_does_not_clear_pending_required_gate(self):
        value = record()
        value['timing'] = {'elapsed_seconds': 0, 'active_review_seconds': 0,
                           'verification_seconds': 0, 'ci_wait_seconds': 0,
                           'evidence': ['Clock observed an immediate fixture result']}
        value['checks'][0]['status'] = 'pending'
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        self.assertEqual('NEEDS_REVIEW', self.evaluate(value)['verdict'])

    def test_cli_returns_machine_readable_safe_exit_codes(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            artifact = folder / 'review.json'
            changed = folder / 'changed.json'
            changed.write_text(json.dumps(['src/paging.py']))
            args = [sys.executable, str(SCRIPT), str(artifact), '--min-schema', '1', '--expected-profile', 'general', '--expected-base', BASE,
                    '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', *inventory_args(folder)]
            for state, expected_code in [('passed', 0), ('pending', 1)]:
                value = record()
                value['timing'] = {'elapsed_seconds': 5, 'active_review_seconds': 3,
                                   'verification_seconds': 4, 'ci_wait_seconds': None,
                                   'evidence': ['fixture timing log']}
                value['checks'][0]['status'] = state
                value['claimed_verdict'] = 'APPROVE' if state == 'passed' else 'NEEDS_REVIEW'
                artifact.write_text(json.dumps(value))
                result = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(expected_code, result.returncode, result.stdout + result.stderr)
                self.assertTrue(json.loads(result.stdout)['valid'])
                self.assertEqual(value['timing'], json.loads(result.stdout)['timing'])
            artifact.write_text('{"schema_version":1,"schema_version":1}')
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(2, result.returncode)
            self.assertFalse(json.loads(result.stdout)['valid'])
            self.assertEqual('NEEDS_REVIEW', json.loads(result.stdout)['verdict'])


SKILL_FILES = {'SKILL.md': 'name: demo\n', 'references/a.md': 'alpha\n',
               'scripts/tool.py': 'print(1)\n'}


def identity(**overrides):
    value = {'name': 'pr-review2', 'version': '2.7.0', 'fingerprint': 'e' * 64}
    value.update(overrides)
    return value


def rereview_record(*presence):
    value = record()
    value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': ['F0']}
    value['findings'] = [finding(id='F0', status='fixed-and-verified')]
    for number, state in enumerate(presence, 1):
        value['findings'].append(finding(id=f'F{number}', origin='base', defect=False,
                                         present_at_previous_head=state))
    return value


class SkillIdentityTests(unittest.TestCase):
    evaluate = ReviewRecordTests.evaluate

    def write_skill(self, root, files=SKILL_FILES):
        for name, content in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)

    def test_legacy_record_without_identity_still_validates(self):
        legacy = json.loads(json.dumps(record()))
        self.assertNotIn('skill', legacy)
        result = self.evaluate(legacy)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(MODULE.UNKNOWN_SKILL, result['skill'])
        self.assertEqual('unknown', result['skill_identity'])
        self.assertNotIn('new_findings_present_at_previous_head', result)
        legacy['skill'] = None
        self.assertEqual(MODULE.UNKNOWN_SKILL, self.evaluate(legacy)['skill'])

    def test_recorded_identity_is_reported_and_matches_expectations(self):
        value = record()
        value['skill'] = identity()
        result = self.evaluate(value, expected_skill_version='2.7.0',
                               expected_skill_fingerprint='e' * 64)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(identity(), result['skill'])
        self.assertEqual('verified', result['skill_identity'])
        self.assertEqual(identity(), self.evaluate(value)['skill'])
        self.assertEqual('self_reported', self.evaluate(value)['skill_identity'])

    def test_malformed_or_mismatched_identity_is_rejected(self):
        cases = [
            ({'version': 'v2.7'}, {}, 'skill version'),
            ({'version': 270}, {}, 'skill version'),
            ({'version': '\uff12.7.0'}, {}, 'skill version'),
            ({'fingerprint': 'E' * 64}, {}, 'skill fingerprint'),
            ({'fingerprint': 'e' * 40}, {}, 'skill fingerprint'),
            ({'name': ' '}, {}, 'skill name'),
            ({}, {'expected_skill_version': '2.6.0'}, 'version differs'),
            ({}, {'expected_skill_fingerprint': 'f' * 64}, 'fingerprint differs'),
            ({}, {'expected_skill_version': 'latest'}, 'expected skill version'),
            ({}, {'expected_skill_fingerprint': 'abc'}, 'expected skill fingerprint'),
        ]
        for overrides, options, message in cases:
            with self.subTest(overrides=overrides, options=options):
                value = record()
                value['skill'] = identity(**overrides)
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(value, **options)
        for skill in ({'name': 'pr-review2', 'version': '2.7.0'}, 'pr-review2', []):
            with self.subTest(skill=skill):
                value = record()
                value['skill'] = skill
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value)

    def test_expected_identity_refuses_a_legacy_record(self):
        for options in ({'expected_skill_version': '2.7.0'},
                        {'expected_skill_fingerprint': 'e' * 64}):
            with self.subTest(options=options):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'identity absent'):
                    self.evaluate(record(), **options)

    def test_fingerprint_covers_package_and_ignores_eval_and_caches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_skill(root)
            first = MODULE.skill_fingerprint(root)
            self.assertRegex(first, r'^[0-9a-f]{64}$')
            lines = ''.join(f"{hashlib.sha256(SKILL_FILES[name].encode()).hexdigest()}  {name}\n"
                            for name in sorted(SKILL_FILES))
            self.assertEqual(hashlib.sha256(lines.encode()).hexdigest(), first)
            self.write_skill(root, {'eval/cases/x/oracle.md': 'hidden\n',
                                    'tests/test_x.py': 'outside package\n',
                                    'scripts/__pycache__/tool.cpython-312.pyc': 'cache',
                                    'references/.DS_Store': 'finder'})
            self.assertEqual(first, MODULE.skill_fingerprint(root))
            self.write_skill(root, {'references/a.md': 'alpha changed\n'})
            self.assertNotEqual(first, MODULE.skill_fingerprint(root))
            for extra in ('references/b.md', 'scripts/.hidden.py', 'scripts/stale.pyc'):
                with self.subTest(extra=extra):
                    self.write_skill(root, {'references/a.md': 'alpha\n', extra: 'new\n'})
                    self.assertNotEqual(first, MODULE.skill_fingerprint(root))
                    (root / extra).unlink()
            self.assertEqual(first, MODULE.skill_fingerprint(root))

    def test_fingerprint_refuses_record_separators_in_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            left, right = Path(directory) / 'left', Path(directory) / 'right'
            first, second = 'first reference\n', 'second reference\n'
            self.write_skill(left, {'SKILL.md': 'name: demo\n', 'references/a.md': first,
                                    'references/b.md': second})
            digest = hashlib.sha256(second.encode()).hexdigest()
            self.write_skill(right, {'SKILL.md': 'name: demo\n',
                                     f'references/a.md\n{digest}  references/b.md': first})
            with self.assertRaisesRegex(MODULE.InvalidRecord, 'control character'):
                MODULE.skill_fingerprint(right)
            self.assertRegex(MODULE.skill_fingerprint(left), r'^[0-9a-f]{64}$')
            for number, name in enumerate(('references/tab\there.md', 'references/cr\rhere.md')):
                with self.subTest(name=name):
                    other = Path(directory) / f'other-{number}'
                    self.write_skill(other, {'SKILL.md': 'name: demo\n', name: first})
                    with self.assertRaisesRegex(MODULE.InvalidRecord, 'control character'):
                        MODULE.skill_fingerprint(other)

    def test_fingerprint_refuses_missing_entry_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaisesRegex(MODULE.InvalidRecord, 'lacks SKILL.md'):
                MODULE.skill_fingerprint(root)
            self.write_skill(root)
            (root / 'references/link.md').symlink_to(root / 'references/a.md')
            with self.assertRaisesRegex(MODULE.InvalidRecord, 'symlink'):
                MODULE.skill_fingerprint(root)
            (root / 'references/link.md').unlink()
            (root / 'references/nested').symlink_to(root / 'scripts', target_is_directory=True)
            with self.assertRaisesRegex(MODULE.InvalidRecord, 'symlink'):
                MODULE.skill_fingerprint(root)
            for empty in ('', ' '):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'skill directory'):
                    MODULE.skill_fingerprint(empty)

    def test_cli_prints_fingerprint_and_checks_expected_version(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            self.write_skill(folder / 'skill')
            result = subprocess.run([sys.executable, str(SCRIPT), '--skill-fingerprint',
                                     str(folder / 'skill')], capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(MODULE.skill_fingerprint(folder / 'skill'), result.stdout.strip())
            result = subprocess.run([sys.executable, str(SCRIPT), '--skill-fingerprint', str(folder)],
                                    capture_output=True, text=True)
            self.assertEqual(2, result.returncode)
            artifact, changed = folder / 'review.json', folder / 'changed.json'
            changed.write_text(json.dumps(['src/paging.py']))
            value = record()
            value['skill'] = identity()
            artifact.write_text(json.dumps(value))
            args = [sys.executable, str(SCRIPT), str(artifact), '--min-schema', '1', '--expected-profile', 'general',
                    '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', *inventory_args(folder)]
            for extra, code in [(['--expected-skill-version', '2.7.0'], 0),
                                (['--expected-skill-version', '2.6.0'], 2),
                                (['--expected-skill-fingerprint', 'e' * 64], 0),
                                (['--expected-skill-fingerprint', 'f' * 64], 2),
                                (['--expected-previous-head', PRIOR], 2)]:
                with self.subTest(extra=extra):
                    result = subprocess.run(args + extra, capture_output=True, text=True)
                    self.assertEqual(code, result.returncode, result.stdout + result.stderr)
            value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': []}
            artifact.write_text(json.dumps(value))
            result = subprocess.run(args + ['--expected-previous-head', PRIOR],
                                    capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertTrue(json.loads(result.stdout)['previous_head_verified'])
            for bad in (['--skill-fingerprint', ''], ['--skill-fingerprint', str(folder / 'skill'),
                                                       str(artifact)]):
                with self.subTest(bad=bad):
                    result = subprocess.run([sys.executable, str(SCRIPT)] + bad,
                                            capture_output=True, text=True)
                    self.assertEqual(2, result.returncode)
            result = subprocess.run(args[:3], capture_output=True, text=True)
            self.assertEqual(2, result.returncode)
            self.assertIn('missing required arguments', result.stderr)


class PreviousHeadPresenceTests(unittest.TestCase):
    evaluate = ReviewRecordTests.evaluate

    def test_new_findings_record_yes_no_or_unknown(self):
        value = rereview_record('yes', 'no', 'unknown')
        result = self.evaluate(value, expected_previous_head=PRIOR)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual({'yes': ['F1'], 'no': ['F2'], 'unknown': ['F3']},
                         result['new_findings_present_at_previous_head'])
        self.assertTrue(result['previous_head_verified'])
        self.assertFalse(self.evaluate(value)['previous_head_verified'])

    def test_presence_is_observational_not_a_verdict_input(self):
        for state in ('yes', 'no', 'unknown'):
            with self.subTest(state=state):
                value = rereview_record()
                value['findings'].append(finding(id='F9', present_at_previous_head=state))
                value['claimed_verdict'] = 'REQUEST_CHANGES'
                self.assertEqual(['finding:F9'], self.evaluate(value)['blockers'])

    def test_missing_or_invalid_presence_is_rejected(self):
        for state in ('maybe', 'Yes', '', True, None, ['yes']):
            with self.subTest(state=state):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'yes/no/unknown'):
                    self.evaluate(rereview_record(state))
        value = rereview_record()
        value['findings'].append(finding(id='F1', origin='base', defect=False))
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'yes/no/unknown'):
            self.evaluate(value)

    def test_presence_only_on_new_findings_of_a_rereview(self):
        value = rereview_record()
        value['findings'][0]['present_at_previous_head'] = 'yes'
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'only to new re-review findings'):
            self.evaluate(value)
        value = record()
        value['findings'] = [finding(origin='base', defect=False, present_at_previous_head='no')]
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'only to new re-review findings'):
            self.evaluate(value)

    def test_previous_head_identity_is_bound(self):
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'differs from expected'):
            self.evaluate(rereview_record('no'), expected_previous_head='d' * 40)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'expected but not recorded'):
            self.evaluate(record(), expected_previous_head=PRIOR)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'expected previous head'):
            self.evaluate(rereview_record('no'), expected_previous_head=PRIOR[:12])
        value = rereview_record('no')
        value['rereview']['prior_finding_ids'].append('F7')
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'prior finding missing'):
            self.evaluate(value)
        for rereview in ({'previous_head': PRIOR[:12], 'prior_finding_ids': []},
                         {'previous_head': PRIOR, 'prior_finding_ids': ['F0', 'F0']},
                         {'previous_head': PRIOR}, 'c' * 40):
            with self.subTest(rereview=rereview):
                value = record()
                value['rereview'] = rereview
                with self.assertRaises(MODULE.InvalidRecord):
                    self.evaluate(value)

    def test_delta_rereview_needs_previous_head(self):
        for value in (record(), dict(record(), skill=identity()), delta_record()):
            with self.subTest(schema=value['schema_version'], skill='skill' in value):
                value['coverage'].update(mode='delta', baseline_head=PRIOR, delta_files=['src/paging.py'])
                value.pop('rereview', None)
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'must record the previously reviewed head'):
                    self.evaluate(value, **DELTA)
        value = delta_record()
        value['rereview']['previous_head'] = 'd' * 40
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'differs from delta baseline'):
            self.evaluate(value, **DELTA)
        value['rereview']['previous_head'] = PRIOR
        result = self.evaluate(value, **DELTA)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertTrue(result['previous_head_verified'])


def current(**overrides):
    """A schema 2 record: every incompleteness source carries a cause."""
    value = record()
    value.update(schema_version=2, skill=identity(), stopped=None, claimed_run_status='complete')
    value.update(overrides)
    return value


def scoped(value, authority='brief: review src/paging.py only'):
    """Exclude a second changed file under an approved, narrower scope."""
    value['coverage']['files'].append({'path': 'src/other.py', 'state': 'unreviewed',
                                       'evidence': [], 'gap': 'G-scope'})
    value['verification_gaps'].append({'id': 'G-scope', 'material': True,
                                       'evidence': ['src/other.py excluded by the approved scope'],
                                       'cause': 'scope_limit', 'authority': authority})
    value['claimed_verdict'], value['claimed_run_status'] = 'NEEDS_REVIEW', 'incomplete'
    return value



def reviewer(model_family='claude', host='claude-code'):
    return {'host': host, 'model_family': model_family}


DELTA = {'baseline_head': PRIOR, 'delta_files': ['src/paging.py']}


def delta_record(**rereview):
    """A schema 2 delta re-review whose baseline came from this run's reviewer identity."""
    value = current(reviewer=reviewer())
    value['coverage'].update(mode='delta', baseline_head=PRIOR, delta_files=['src/paging.py'])
    value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': [],
                         'previous_skill': identity(), 'previous_reviewer': reviewer(),
                         'baseline_identity': 'same'}
    value['rereview'].update(rereview)
    return value


def as_full_pass(value):
    """The same re-review performed as a full pass: nothing is reused from the baseline."""
    value['coverage'].update(mode='full', baseline_head=None, delta_files=[])
    return value


TWO_FILES = ['src/paging.py', 'src/other.py']


class RunStatusTests(unittest.TestCase):
    evaluate = ReviewRecordTests.evaluate

    def test_complete_run_binds_revisions_and_skill_identity(self):
        result = self.evaluate(current())
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(2, result['schema_version'])
        self.assertEqual({'base': BASE, 'head': HEAD, 'patch_digest': None}, result['subject'])
        self.assertEqual(identity(), result['skill'])
        status = result['run_status']
        self.assertEqual(('complete', 'complete', 'complete'),
                         (status['state'], status['approved_scope_status'], status['claimed']))
        self.assertEqual(([], [], [], None),
                         (status['causes'], status['reasons'], status['authorities'], status['stopped']))

    def test_complete_run_can_request_changes(self):
        value = current(claimed_verdict='REQUEST_CHANGES', findings=[finding()])
        result = self.evaluate(value)
        self.assertEqual('REQUEST_CHANGES', result['verdict'])
        self.assertEqual('complete', result['run_status']['state'])

    def test_scope_limit_is_incomplete_but_distinct_from_an_abandoned_run(self):
        result = self.evaluate(scoped(current()), changed_files=TWO_FILES)
        status = result['run_status']
        self.assertEqual('NEEDS_REVIEW', result['verdict'])
        self.assertEqual(('incomplete', 'complete'), (status['state'], status['approved_scope_status']))
        self.assertEqual(['scope_limit'], status['causes'])
        self.assertEqual(['brief: review src/paging.py only'], status['authorities'])
        self.assertEqual({'file:src/other.py', 'gap:G-scope'}, {item['ref'] for item in status['reasons']})
        self.assertTrue(all(item['gap'] == 'G-scope' for item in status['reasons']))

        abandoned = scoped(current())
        abandoned['stopped'] = {'cause': 'tool_failure', 'evidence': ['session log: fetch timed out']}
        status = self.evaluate(abandoned, changed_files=TWO_FILES)['run_status']
        self.assertEqual(('incomplete', 'incomplete'), (status['state'], status['approved_scope_status']))
        self.assertEqual(['scope_limit', 'tool_failure'], status['causes'])
        self.assertEqual({'cause': 'tool_failure', 'evidence': ['session log: fetch timed out']},
                         status['stopped'])

    def test_scope_limited_required_check_keeps_approved_scope_complete(self):
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['checks'].append({'id': 'specialist:security', 'required': True, 'status': 'skipped',
                                'attribution': 'not_applicable', 'head': HEAD,
                                'evidence': ['specialist pass not run'], 'cause': 'scope_limit',
                                'authority': 'maintainer decision 2026-11-01'})
        status = self.evaluate(value, required_checks=['tests', 'specialist:security'])['run_status']
        self.assertEqual(('incomplete', 'complete'), (status['state'], status['approved_scope_status']))
        value['checks'][-1].update(cause='platform_refusal', evidence=['refusal text quoted in report'])
        del value['checks'][-1]['authority']
        status = self.evaluate(value, required_checks=['tests', 'specialist:security'])['run_status']
        self.assertEqual(['platform_refusal'], status['causes'])
        self.assertEqual('incomplete', status['approved_scope_status'])

    def test_claimed_status_must_match_the_computed_one(self):
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed run status inconsistent'):
            self.evaluate(scoped(current(), 'brief line 4') | {'claimed_run_status': 'complete'},
                          changed_files=TWO_FILES)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed run status inconsistent'):
            self.evaluate(current(claimed_run_status='incomplete'))
        for claimed in (None, 'partial', True):
            with self.subTest(claimed=claimed):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed run status'):
                    self.evaluate(current(claimed_run_status=claimed))
        value = current()
        del value['claimed_run_status']
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed run status'):
            self.evaluate(value)

    def test_every_open_source_needs_a_cause_and_evidence(self):
        cases = []
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['verification_gaps'] = [{'id': 'G1', 'material': True, 'evidence': ['probe not run']}]
        cases.append((value, {}, 'missing cause/authority: gap G1'))
        value = scoped(current())
        del value['coverage']['files'][-1]['gap']
        cases.append((value, {'changed_files': TWO_FILES}, 'missing gap: file:src/other.py'))
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['checks'][0]['status'] = 'pending'
        cases.append((value, {}, 'missing cause/authority: check tests'))
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['coverage']['dimensions_complete'] = False
        cases.append((value, {}, 'missing dimensions_gap'))
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['requirements'][0].update(state='unverified', implementation=[], verification=[])
        cases.append((value, {}, 'missing gap: requirement:R1'))
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['contract'] = {'state': 'unavailable', 'evidence': ['issue API unavailable']}
        cases.append((value, {}, 'missing gap: contract'))
        value = current()
        value['verification_gaps'] = [{'id': 'G2', 'material': False, 'evidence': ['raw logs elsewhere']}]
        cases.append((value, {}, 'missing cause/authority: gap G2'))
        for value, options, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(value, **options)

    def test_linked_sources_take_the_material_gap_cause(self):
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        value['verification_gaps'] = [{'id': 'G1', 'material': True, 'cause': 'environment',
                                       'evidence': ['no fixture database on this host']}]
        value['coverage'].update(dimensions_complete=False, dimensions_gap='G1',
                                 context_complete=False, context_gap='G1')
        value['contract'] = {'state': 'unavailable', 'evidence': ['issue API down'], 'gap': 'G1'}
        value['requirements'][0].update(state='unverified', implementation=[], verification=[], gap='G1')
        status = self.evaluate(value)['run_status']
        self.assertEqual(['environment'], status['causes'])
        self.assertEqual({'gap:G1', 'coverage:dimensions_complete', 'coverage:context_complete',
                          'contract', 'requirement:R1'}, {item['ref'] for item in status['reasons']})
        self.assertTrue(all(item['evidence'] == ['no fixture database on this host']
                            for item in status['reasons']))

    def test_malformed_causes_links_and_stops_are_rejected(self):
        def gap(**fields):
            value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
            value['verification_gaps'] = [dict({'id': 'G1', 'material': True, 'evidence': ['e']}, **fields)]
            return value
        cases = [
            (gap(cause='scope_limit'), 'authority is required with scope_limit'),
            (gap(cause='scope_limit', authority=' '), 'authority: gap G1'),
            (gap(cause='quota', authority='brief line 3'), 'authority is required with scope_limit'),
            (gap(cause='Quota'), 'cause class'),
            (gap(cause=['quota']), 'cause class'),
            (gap(authority='brief line 3'), 'authority without cause'),
            (current(stopped={'cause': 'scope_limit', 'authority': 'brief', 'evidence': ['e']}),
             'not a stopped run'),
            (current(stopped={'cause': 'quota', 'evidence': []}), 'stopped evidence'),
            (current(stopped={'evidence': ['e']}), 'missing cause/authority: stopped'),
            (current(stopped='quota'), 'stopped'),
            (current(skill=None), 'needs skill identity'),
        ]
        value = current()
        del value['stopped']
        cases.append((value, 'missing stopped'))
        value = scoped(current())
        value['verification_gaps'][0]['material'] = False
        cases.append((value, 'must name a material verification gap'))
        value = scoped(current())
        value['coverage']['files'][-1]['gap'] = 'G-missing'
        cases.append((value, 'must name a material verification gap'))
        value = current()
        value['checks'][0]['cause'] = 'other'
        cases.append((value, 'field not applicable: check tests'))
        value = current()
        value['coverage']['files'][0]['gap'] = 'G1'
        cases.append((value, 'field not applicable: file:src/paging.py'))
        for value, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(value, changed_files=[item['path'] for item in value['coverage']['files']])

    def test_validator_side_reasons_carry_unknown_cause_with_evidence(self):
        value = current(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        result = self.evaluate(value, policy_known=False, required_checks=['tests', 'security-diff'])
        status = result['run_status']
        self.assertEqual(('incomplete', 'incomplete'), (status['state'], status['approved_scope_status']))
        self.assertEqual(['unknown'], status['causes'])
        evidence = {item['ref']: item['evidence'] for item in status['reasons']}
        self.assertEqual({'policy': ['validator: --policy-known not supplied'],
                          'check:security-diff': ['validator: required check absent from record']},
                         evidence)

    def test_legacy_record_reads_unknown_and_refuses_half_migration(self):
        value = record()
        value['coverage']['files'].append({'path': 'src/other.py', 'state': 'unreviewed', 'evidence': []})
        value['claimed_verdict'] = 'NEEDS_REVIEW'
        result = self.evaluate(value, changed_files=TWO_FILES)
        status = result['run_status']
        self.assertEqual(1, result['schema_version'])
        self.assertEqual(('incomplete', 'unknown', 'unknown', 'unknown'),
                         (status['state'], status['approved_scope_status'], status['stopped'],
                          status['claimed']))
        self.assertEqual(['unknown'], status['causes'])
        self.assertEqual(MODULE.UNKNOWN_SKILL, result['skill'])
        self.assertEqual('complete', self.evaluate(record())['run_status']['approved_scope_status'])
        for field, item in (('claimed_run_status', 'incomplete'), ('stopped', None)):
            with self.subTest(field=field):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
                    self.evaluate(dict(value, **{field: item}), changed_files=TWO_FILES)
        value['coverage']['files'][-1]['gap'] = 'G1'
        value['verification_gaps'] = [{'id': 'G1', 'material': True, 'evidence': ['e'],
                                       'cause': 'quota'}]
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
            self.evaluate(value, changed_files=TWO_FILES)
        for version in (0, 6, '2', True):
            with self.subTest(version=version):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'unsupported schema'):
                    self.evaluate(current(schema_version=version))

    def test_schema1_rejects_schema2_keys_by_presence_even_when_null(self):
        legacy = record()
        self.assertNotIn('claimed_run_status', legacy)
        self.assertTrue(self.evaluate(legacy)['valid'])
        for field in ('claimed_run_status', 'stopped'):
            with self.subTest(field=field):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
                    self.evaluate(dict(record(), **{field: None}))
        unreviewed = {'path': 'src/other.py', 'state': 'unreviewed', 'evidence': []}
        for holder, key in (('gap', 'cause'), ('gap', 'authority'), ('file', 'gap'),
                            ('coverage', 'dimensions_gap'), ('coverage', 'context_gap'),
                            ('check', 'cause')):
            with self.subTest(holder=holder, key=key):
                value = record()
                value['claimed_verdict'] = 'NEEDS_REVIEW'
                value['checks'][0]['status'] = 'pending'
                value['coverage'].update(dimensions_complete=False, context_complete=False)
                value['coverage']['files'].append(dict(unreviewed))
                value['verification_gaps'] = [{'id': 'G1', 'material': True, 'evidence': ['e']}]
                target = {'gap': value['verification_gaps'][0], 'file': value['coverage']['files'][-1],
                          'coverage': value['coverage'], 'check': value['checks'][0]}[holder]
                self.assertTrue(self.evaluate(value, changed_files=TWO_FILES)['valid'])
                target[key] = None
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
                    self.evaluate(value, changed_files=TWO_FILES)

    def test_cli_rejects_explicit_null_claimed_run_status_in_schema1(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            artifact, changed = folder / 'review.json', folder / 'changed.json'
            changed.write_text(json.dumps(['src/paging.py']))
            args = [sys.executable, str(SCRIPT), str(artifact), '--min-schema', '1', '--expected-profile', 'general',
                    '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', *inventory_args(folder)]
            artifact.write_text(json.dumps(record()))
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            artifact.write_text(json.dumps(record() | {'claimed_run_status': None}))
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(2, result.returncode, result.stdout + result.stderr)
            output = json.loads(result.stdout)
            self.assertFalse(output['valid'])
            self.assertEqual('incomplete', output['run_status']['state'])

    def test_cli_reports_run_status_and_identity_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            artifact, changed = folder / 'review.json', folder / 'changed.json'
            changed.write_text(json.dumps(TWO_FILES))
            artifact.write_text(json.dumps(scoped(current())))
            args = [sys.executable, str(SCRIPT), str(artifact), '--min-schema', '1', '--expected-profile', 'general',
                    '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', *inventory_args(folder)]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)
            output = json.loads(result.stdout)
            self.assertEqual(('incomplete', 'complete'), (output['run_status']['state'],
                                                          output['run_status']['approved_scope_status']))
            self.assertEqual(HEAD, output['subject']['head'])
            self.assertEqual('2.7.0', output['skill']['version'])
            claimed = scoped(current()) | {'claimed_run_status': 'complete'}
            artifact.write_text(json.dumps(claimed))
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(2, result.returncode)
            output = json.loads(result.stdout)
            self.assertFalse(output['valid'])
            self.assertEqual(('incomplete', ['unknown']),
                             (output['run_status']['state'], output['run_status']['causes']))


class BaselineIdentityTests(unittest.TestCase):
    """The delta gate compares the previous review's reviewer identity with this run's."""
    evaluate = ReviewRecordTests.evaluate
    TRUSTED = {'expected_skill_version': '2.7.0', 'expected_skill_fingerprint': 'e' * 64,
               'expected_model_family': 'claude', 'expected_previous_skill_version': '2.7.0',
               'expected_previous_skill_fingerprint': 'e' * 64,
               'expected_previous_model_family': 'claude'}

    def test_same_identity_allows_a_plain_delta(self):
        result = self.evaluate(delta_record(), **DELTA)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(reviewer(), result['reviewer'])
        self.assertEqual('self_reported', result['reviewer_identity'])
        self.assertEqual({'state': 'same', 'delta_allowed': True, 'disclosure_required': False,
                          'previous_skill': identity(), 'previous_reviewer': reviewer(),
                          'verified': False}, result['baseline_identity'])
        result = self.evaluate(delta_record(), **DELTA, **self.TRUSTED)
        self.assertTrue(result['baseline_identity']['verified'])
        self.assertEqual('verified', result['reviewer_identity'])

    def test_skill_difference_allows_a_delta_only_when_disclosed(self):
        earlier = identity(version='2.6.0', fingerprint='f' * 64)
        result = self.evaluate(delta_record(previous_skill=earlier, baseline_identity='skill_differs'),
                               **DELTA)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(('skill_differs', True, True),
                         tuple(result['baseline_identity'][key]
                               for key in ('state', 'delta_allowed', 'disclosure_required')))
        self.assertEqual(earlier, result['baseline_identity']['previous_skill'])
        # A full pass reuses nothing from the baseline, so nothing needs disclosure.
        result = self.evaluate(as_full_pass(delta_record(previous_skill=earlier,
                                                         baseline_identity='skill_differs')))
        self.assertEqual(('skill_differs', True, False),
                         tuple(result['baseline_identity'][key]
                               for key in ('state', 'delta_allowed', 'disclosure_required')))
        for claimed, message in (('same', 'claimed baseline identity inconsistent'),
                                 (None, 'must state rereview.baseline_identity'),
                                 ('different', 'baseline identity state')):
            with self.subTest(claimed=claimed):
                value = delta_record(previous_skill=earlier, baseline_identity=claimed)
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(value, **DELTA)
        # A same-version label cannot hide a changed package: the fingerprint decides.
        relabelled = identity(fingerprint='f' * 64)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed baseline identity inconsistent'):
            self.evaluate(delta_record(previous_skill=relabelled), **DELTA)

    def test_model_family_difference_requires_a_full_pass(self):
        for claimed in ('model_family_differs', 'same', None):
            with self.subTest(claimed=claimed):
                value = delta_record(previous_reviewer=reviewer('gpt', 'codex'),
                                     baseline_identity=claimed)
                with self.assertRaisesRegex(MODULE.InvalidRecord,
                                            'different reviewer model family; perform a full review'):
                    self.evaluate(value, **DELTA)
        # Same family on another host is not a family change.
        result = self.evaluate(delta_record(previous_reviewer=reviewer(host='opencode')), **DELTA)
        self.assertEqual('same', result['baseline_identity']['state'])
        value = as_full_pass(delta_record(previous_reviewer=reviewer('gpt', 'codex'),
                                          baseline_identity='model_family_differs'))
        result = self.evaluate(value)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(('model_family_differs', False, False),
                         tuple(result['baseline_identity'][key]
                               for key in ('state', 'delta_allowed', 'disclosure_required')))

    def test_placeholder_model_family_is_missing_identity_not_a_family(self):
        # A run whose model was not recorded may write a placeholder such as unknown. Two
        # placeholders are not the same family: the delta must fall back to a full pass.
        for placeholder in MODULE.PLACEHOLDER_FAMILIES:
            for sides in (('record', 'rereview'), ('record',), ('rereview',)):
                with self.subTest(placeholder=placeholder, sides=sides):
                    value = delta_record()
                    if 'record' in sides:
                        value['reviewer'] = reviewer(placeholder, MODULE.UNKNOWN)
                    if 'rereview' in sides:
                        value['rereview']['previous_reviewer'] = reviewer(placeholder, MODULE.UNKNOWN)
                    for claimed in ('same', 'model_family_unknown'):
                        value['rereview']['baseline_identity'] = claimed
                        with self.assertRaisesRegex(MODULE.InvalidRecord,
                                                    'model family is unknown; perform a full review'):
                            self.evaluate(value, **DELTA)
                    full = as_full_pass(value)
                    result = self.evaluate(full)
                    self.assertEqual('model_family_unknown', result['baseline_identity']['state'])
                    self.assertFalse(result['baseline_identity']['delta_allowed'])
        value = as_full_pass(delta_record(previous_reviewer=reviewer('unknown'),
                                          baseline_identity='model_family_unknown'))
        value['reviewer'] = reviewer('unknown')
        result = self.evaluate(value)
        self.assertEqual(MODULE.UNKNOWN_REVIEWER, result['reviewer'])
        self.assertEqual('unknown', result['reviewer_identity'])
        self.assertEqual(MODULE.UNKNOWN_REVIEWER, result['baseline_identity']['previous_reviewer'])
        # A placeholder can neither satisfy nor stand in for a trusted expectation.
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'reviewer identity absent'):
            self.evaluate(value, expected_model_family='claude')
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'previous reviewer identity absent'):
            self.evaluate(value, expected_previous_model_family='claude')
        for option in ('expected_model_family', 'expected_previous_model_family'):
            with self.subTest(option=option):
                with self.assertRaisesRegex(MODULE.InvalidRecord, option.replace('_', ' ')):
                    self.evaluate(delta_record(), **DELTA, **{option: 'unknown'})

    def test_missing_previous_identity_reads_unknown_never_same(self):
        for holder, key in (('rereview', 'previous_reviewer'), ('record', 'reviewer')):
            for absent in ('omitted', 'null'):
                with self.subTest(missing=key, absent=absent):
                    value = delta_record(baseline_identity='model_family_unknown')
                    target = value['rereview'] if holder == 'rereview' else value
                    if absent == 'omitted':
                        del target[key]
                    else:
                        target[key] = None
                    with self.assertRaisesRegex(MODULE.InvalidRecord,
                                                'model family is unknown; perform a full review'):
                        self.evaluate(value, **DELTA)
                    result = self.evaluate(as_full_pass(value))
                    self.assertEqual('model_family_unknown', result['baseline_identity']['state'])
                    self.assertFalse(result['baseline_identity']['delta_allowed'])
        for absent in ('omitted', 'null'):
            with self.subTest(missing='previous_skill', absent=absent):
                value = delta_record(baseline_identity='skill_unknown')
                if absent == 'omitted':
                    del value['rereview']['previous_skill']
                else:
                    value['rereview']['previous_skill'] = None
                result = self.evaluate(value, **DELTA)
                self.assertEqual(('skill_unknown', True, True),
                                 tuple(result['baseline_identity'][key]
                                       for key in ('state', 'delta_allowed', 'disclosure_required')))
                self.assertEqual(MODULE.UNKNOWN_SKILL, result['baseline_identity']['previous_skill'])
                value['rereview']['baseline_identity'] = 'same'
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'claimed baseline identity inconsistent'):
                    self.evaluate(value, **DELTA)
        # A baseline record that predates the fields: a full-pass re-review still validates.
        value = rereview_record('no')
        value.update(schema_version=2, skill=identity(), stopped=None, claimed_run_status='complete')
        result = self.evaluate(value)
        self.assertEqual(MODULE.UNKNOWN_REVIEWER, result['reviewer'])
        self.assertEqual('unknown', result['reviewer_identity'])
        self.assertEqual({'state': 'model_family_unknown', 'delta_allowed': False,
                          'disclosure_required': False, 'previous_skill': MODULE.UNKNOWN_SKILL,
                          'previous_reviewer': MODULE.UNKNOWN_REVIEWER, 'verified': False},
                         result['baseline_identity'])
        self.assertNotIn('baseline_identity', self.evaluate(current()))

    def test_schema1_cannot_carry_identity_or_qualify_a_delta(self):
        legacy = rereview_record('no')
        self.assertEqual('model_family_unknown', self.evaluate(legacy)['baseline_identity']['state'])
        legacy['coverage'].update(mode='delta', baseline_head=PRIOR, delta_files=['src/paging.py'])
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'model family is unknown'):
            self.evaluate(legacy, **DELTA)
        for key in ('previous_skill', 'previous_reviewer', 'baseline_identity'):
            with self.subTest(key=key):
                value = rereview_record('no')
                value['rereview'][key] = None
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 1 record: rereview.' + key):
                    self.evaluate(value)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 1 record: reviewer'):
            self.evaluate(dict(record(), reviewer=None))

    def test_expected_identities_bind_the_record(self):
        cases = [
            ({'expected_model_family': 'gpt'}, 'reviewer model family differs from expected'),
            ({'expected_previous_model_family': 'gpt'},
             'previous reviewer model family differs from expected'),
            ({'expected_previous_skill_fingerprint': 'f' * 64},
             'previous skill fingerprint differs from expected'),
            ({'expected_previous_skill_version': '2.6.0'}, 'previous skill version differs from expected'),
            ({'expected_previous_model_family': 'Claude'}, 'expected previous model family'),
            ({'expected_model_family': ''}, 'expected model family'),
            ({'expected_previous_skill_fingerprint': 'abc'}, 'expected previous skill fingerprint'),
            ({'expected_previous_skill_version': 'latest'}, 'expected previous skill version'),
        ]
        for options, message in cases:
            with self.subTest(options=options):
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(delta_record(), **DELTA, **options)
        for key, options in (('previous_reviewer', {'expected_previous_model_family': 'claude'}),
                             ('previous_skill', {'expected_previous_skill_fingerprint': 'e' * 64})):
            with self.subTest(absent=key):
                value = as_full_pass(delta_record(**{key: None}))
                value['rereview'].pop('baseline_identity')
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'identity absent'):
                    self.evaluate(value, **options)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'reviewer identity absent'):
            self.evaluate(current(), expected_model_family='claude')
        for options in ({'expected_previous_model_family': 'claude'},
                        {'expected_previous_skill_version': '2.7.0'},
                        {'expected_previous_skill_fingerprint': 'e' * 64}):
            with self.subTest(without_rereview=options):
                with self.assertRaisesRegex(MODULE.InvalidRecord,
                                            'previous reviewer identity expected but not recorded'):
                    self.evaluate(current(reviewer=reviewer()), **options)

    def test_malformed_reviewer_identity_is_rejected(self):
        for bad, message in ((reviewer('Claude'), 'reviewer model family'),
                             (reviewer('claude opus'), 'reviewer model family'),
                             (reviewer(''), 'reviewer model family'),
                             (reviewer(host=' '), 'reviewer host'),
                             ({'host': 'claude-code'}, 'malformed record field'),
                             ('claude', 'reviewer host')):
            for holder in ('record', 'rereview'):
                with self.subTest(bad=bad, holder=holder):
                    value = as_full_pass(delta_record())
                    value['rereview'].pop('baseline_identity')
                    if holder == 'record':
                        value['reviewer'] = bad
                    else:
                        value['rereview']['previous_reviewer'] = bad
                    with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                        self.evaluate(value)
        value = delta_record(previous_skill=identity(fingerprint='E' * 64))
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'previous skill fingerprint'):
            self.evaluate(value, **DELTA)

    def test_cli_reports_baseline_identity_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            artifact, changed, delta = (folder / name for name in ('review.json', 'changed.json',
                                                                    'delta.json'))
            changed.write_text(json.dumps(['src/paging.py']))
            delta.write_text(json.dumps(['src/paging.py']))
            args = [sys.executable, str(SCRIPT), str(artifact), '--min-schema', '1', '--expected-profile', 'general',
                    '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', '--baseline-head', PRIOR,
                    '--delta-files', str(delta), '--expected-previous-head', PRIOR, *inventory_args(folder)]
            trusted = ['--expected-skill-version', '2.7.0', '--expected-skill-fingerprint', 'e' * 64,
                       '--expected-model-family', 'claude', '--expected-previous-skill-version', '2.6.0',
                       '--expected-previous-skill-fingerprint', 'f' * 64,
                       '--expected-previous-model-family', 'claude']
            earlier = identity(version='2.6.0', fingerprint='f' * 64)
            artifact.write_text(json.dumps(delta_record(previous_skill=earlier,
                                                        baseline_identity='skill_differs')))
            result = subprocess.run(args + trusted, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            output = json.loads(result.stdout)
            self.assertEqual(('skill_differs', True, True),
                             tuple(output['baseline_identity'][key]
                                   for key in ('state', 'disclosure_required', 'verified')))
            self.assertEqual(reviewer(), output['reviewer'])
            mismatch = trusted[:-1] + ['gpt']
            result = subprocess.run(args + mismatch, capture_output=True, text=True)
            self.assertEqual(2, result.returncode, result.stdout + result.stderr)
            artifact.write_text(json.dumps(delta_record(previous_reviewer=reviewer('gpt', 'codex'),
                                                        baseline_identity='model_family_differs')))
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(2, result.returncode, result.stdout + result.stderr)
            output = json.loads(result.stdout)
            self.assertFalse(output['valid'])
            self.assertIn('perform a full review', output['errors'][0])
            self.assertEqual('incomplete', output['run_status']['state'])


class AnchorShapeTests(unittest.TestCase):
    """The validator checks anchor shape only; locating anchors belongs to verify_anchors.py."""

    def evaluate(self, *anchors, route='finding'):
        value = record()
        value['findings'] = [finding(anchors=list(anchors), route=route, origin='base', defect=False)]
        value['claimed_verdict'] = 'APPROVE'
        return MODULE.evaluate(value, min_schema=1, expected_profile='general', expected_base=BASE,
                               expected_head=HEAD, changed_files=['src/paging.py'],
                               required_checks=['tests'], policy_known=True,
                               expected_requirements=EXPECTED_REQUIREMENTS)

    def test_string_and_object_anchors_are_accepted_without_reading_targets(self):
        accepted = [
            ('changed:src/paging.py:2',),
            ({'path': 'src/paging.py'},),
            ({'path': 'src/paging.py', 'line': 2, 'quote': '    return page * size'},),
            ({'path': 'src/paging.py', 'line': 2, 'quote': 'return page * size', 'commit': PRIOR},),
            # Shape only: a path outside the changed set or absent on disk is still well formed.
            ({'path': 'docs/never-read.md', 'quote': 'not opened by the validator'},
             'issue:321'),
        ]
        for anchors in accepted:
            with self.subTest(anchors=anchors):
                self.assertEqual('APPROVE', self.evaluate(*anchors)['verdict'])
        self.assertEqual('APPROVE', self.evaluate(route='observation')['verdict'])

    def test_malformed_anchor_objects_are_rejected(self):
        rejected = [
            {},
            {'line': 2, 'quote': 'x = 1'},
            {'path': 'src/paging.py', 'qoute': 'typo keys are not silently ignored'},
            {'path': '/abs/src/paging.py'},
            {'path': '../src/paging.py'},
            {'path': 'src/paging.py', 'line': 2},
            {'path': 'src/paging.py', 'commit': PRIOR},
            {'path': 'src/paging.py', 'quote': 'x = 1', 'commit': 'not-a-sha'},
            {'path': 'src/paging.py', 'quote': 'x = 1', 'commit': PRIOR.upper()},
            {'path': 'src/paging.py', 'line': 0},
            {'path': 'src/paging.py', 'line': True},
            {'path': 'src/paging.py', 'line': '2'},
            {'path': 'src/paging.py', 'quote': '   '},
            {'path': 'src/paging.py', 'quote': 'two\nlines'},
            {'path': 'src/paging.py', 'quote': 'carriage\rreturn'},
            {'path': 'src/paging.py', 'quote': 7},
            '',
            7,
        ]
        for anchor in rejected:
            with self.subTest(anchor=anchor):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'finding anchors'):
                    self.evaluate(anchor)
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'finding anchors'):
            self.evaluate()



def peer(*findings, **overrides):
    """A schema 2 aura-peer record carrying the given findings."""
    value = current(profile='aura-peer', findings=list(findings))
    value.update(overrides)
    return value


def relief(basis='immaterial', evidence=('trigger: only a renamed launcher symlink reaches it',)):
    return {'basis': basis, 'evidence': list(evidence)}


class NonBlockingTests(unittest.TestCase):
    """Peer materiality relaxes only branch 1 for a Minor; self and general stay strict."""

    def evaluate(self, value, **options):
        options.setdefault('min_schema', 2)
        options.setdefault('expected_profile', value['profile'])
        options.setdefault('expected_requirements', EXPECTED_REQUIREMENTS)
        return ReviewRecordTests.evaluate(self, value, **options)

    def test_relaxed_peer_minor_does_not_block_and_is_listed(self):
        for basis in ('immaterial', 'guard_bypass'):
            with self.subTest(basis=basis):
                result = self.evaluate(peer(finding(security_boundary=False, non_blocking=relief(basis))))
                self.assertEqual('APPROVE', result['verdict'])
                self.assertEqual([], result['blockers'])
                self.assertEqual(['F1'], result['non_blocking'][basis])

    def test_realistic_peer_minor_still_blocks_without_relief(self):
        result = self.evaluate(peer(finding(), claimed_verdict='REQUEST_CHANGES'))
        self.assertEqual(['finding:F1'], result['blockers'])
        self.assertEqual({'immaterial': [], 'guard_bypass': [], 'fix_surface': [], 'follow_up': []},
                         result['non_blocking'])

    def test_relief_is_rejected_outside_aura_peer(self):
        for profile in ('general', 'aura-self'):
            with self.subTest(profile=profile):
                value = peer(finding(security_boundary=False, non_blocking=relief()), profile=profile)
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'only to the aura-peer profile'):
                    self.evaluate(value)
        value = peer(finding(), profile='aura-self', claimed_verdict='REQUEST_CHANGES')
        self.assertEqual(['finding:F1'], self.evaluate(value)['blockers'])

    def test_relief_is_rejected_in_a_schema1_record(self):
        value = record()
        value['profile'] = 'aura-peer'
        value['findings'] = [finding(security_boundary=False, non_blocking=relief())]
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
            self.evaluate(value, min_schema=1)

    def test_relief_cannot_cover_critical_routed_or_other_branches(self):
        cases = [
            ({'severity': 'Critical'}, 'only to a Minor finding'),
            ({'severity': 'Style'}, 'only to a Minor finding'),
            ({'route': 'observation'}, 'introduced-defect branch'),
            ({'origin': 'base'}, 'introduced-defect branch'),
            ({'reachable': False}, 'introduced-defect branch'),
            ({'defect': False}, 'introduced-defect branch'),
            ({'blocking_reasons': ['contradicted_claim']}, 'introduced-defect branch'),
            ({'blocking_reasons': ['introduced_defect']}, 'introduced-defect branch'),
        ]
        for changes, message in cases:
            with self.subTest(changes=changes):
                value = peer(finding(security_boundary=False, non_blocking=relief(), **changes))
                with self.assertRaisesRegex(MODULE.InvalidRecord, message):
                    self.evaluate(value)

    def test_security_or_trust_boundary_defect_is_never_relaxed(self):
        evidence = ['issue: author-opened follow-up', 'PR body: discloses the follow-up issue']
        for basis in ('immaterial', 'guard_bypass', 'follow_up'):
            with self.subTest(basis=basis):
                status = 'deferred-with-rationale' if basis == 'follow_up' else 'open'
                value = peer(finding(status=status, security_boundary=True,
                                     non_blocking=relief(basis, evidence)))
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'never relaxed'):
                    self.evaluate(value)
        value = peer(finding(id='F0', status='fixed-and-verified'),
                     finding(security_boundary=True, present_at_previous_head='no',
                             non_blocking=relief('fix_surface', ['added only to fix F0'])))
        value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': ['F0']}
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'never relaxed'):
            self.evaluate(value)
        value = peer(finding(security_boundary=True), claimed_verdict='REQUEST_CHANGES')
        self.assertEqual(['finding:F1'], self.evaluate(value)['blockers'])

    def test_relief_must_deny_a_security_or_trust_boundary_defect(self):
        value = peer(finding(non_blocking=relief()))
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'needs security_boundary false'):
            self.evaluate(value)

    def test_security_boundary_field_is_bound_to_aura_peer_schema2(self):
        for flag in (None, 'false', 0, 1, []):
            with self.subTest(flag=flag):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'security_boundary'):
                    self.evaluate(peer(finding(security_boundary=flag)))
        for profile in ('general', 'aura-self'):
            with self.subTest(profile=profile):
                value = peer(finding(security_boundary=True), profile=profile,
                             claimed_verdict='REQUEST_CHANGES')
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'only to the aura-peer profile'):
                    self.evaluate(value)
        value = record()
        value['profile'] = 'aura-peer'
        value['findings'] = [finding(security_boundary=False)]
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'schema 2 field in schema 1 record'):
            self.evaluate(value, min_schema=1)

    def test_pre_existing_residual_uses_base_origin_without_relief(self):
        value = peer(finding(origin='base'))
        self.assertEqual('APPROVE', self.evaluate(value)['verdict'])

    def test_malformed_relief_is_rejected(self):
        for value in (None, 'immaterial', {}, {'basis': 'immaterial'},
                      {'basis': 'immaterial', 'evidence': []},
                      {'basis': 'immaterial', 'evidence': ['']},
                      {'basis': 'immaterial', 'evidence': ['x'], 'note': 'y'},
                      {'basis': 'cosmetic', 'evidence': ['x']},
                      {'basis': ['immaterial'], 'evidence': ['x']}):
            with self.subTest(value=value):
                with self.assertRaisesRegex(MODULE.InvalidRecord, 'non_blocking'):
                    self.evaluate(peer(finding(security_boundary=False, non_blocking=value)))

    def test_fix_surface_applies_only_to_a_new_rereview_finding(self):
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'new finding on a re-review'):
            self.evaluate(peer(finding(security_boundary=False, non_blocking=relief('fix_surface'))))
        value = peer(finding(id='F0', status='fixed-and-verified'),
                     finding(security_boundary=False, non_blocking=relief('fix_surface', ['added only to fix F0']),
                             present_at_previous_head='no'))
        value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': ['F0']}
        result = self.evaluate(value)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(['F1'], result['non_blocking']['fix_surface'])
        value['findings'][1].pop('present_at_previous_head')
        value['rereview']['prior_finding_ids'] = ['F0', 'F1']
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'new finding on a re-review'):
            self.evaluate(value)

    def test_fix_surface_needs_a_prior_finding_on_the_rereview(self):
        value = peer(finding(security_boundary=False, present_at_previous_head='no',
                             non_blocking=relief('fix_surface', ['added only to fix F9'])))
        value['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': []}
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'with prior findings'):
            self.evaluate(value)
        value['findings'][0].pop('non_blocking')
        value['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertEqual(['finding:F1'], self.evaluate(value)['blockers'])

    def test_follow_up_needs_the_finding_moved_out_of_open(self):
        evidence = ['issue: author-opened follow-up', 'PR body: discloses the follow-up issue']
        with self.assertRaisesRegex(MODULE.InvalidRecord, 'moved out of open'):
            self.evaluate(peer(finding(security_boundary=False, non_blocking=relief('follow_up', evidence))))
        value = peer(finding(status='deferred-with-rationale',
                             security_boundary=False, non_blocking=relief('follow_up', evidence)))
        result = self.evaluate(value)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual(['F1'], result['non_blocking']['follow_up'])
        value = peer(finding(status='deferred-with-rationale'), claimed_verdict='REQUEST_CHANGES')
        self.assertEqual(['finding:F1'], self.evaluate(value)['blockers'])

    def test_closed_relieved_finding_is_not_listed_as_active(self):
        value = peer(finding(status='fixed-and-verified', security_boundary=False, non_blocking=relief()))
        result = self.evaluate(value)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertEqual([], result['non_blocking']['immaterial'])

    def test_cli_reports_relieved_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact, changed = root / 'review.json', root / 'changed.json'
            requirements = root / 'expected-requirements.json'
            artifact.write_text(json.dumps(peer(finding(security_boundary=False, non_blocking=relief('guard_bypass')))))
            changed.write_text(json.dumps(['src/paging.py']))
            requirements.write_text(json.dumps(EXPECTED_REQUIREMENTS))
            args = [sys.executable, str(SCRIPT), str(artifact), '--expected-profile', 'aura-peer',
                    '--min-schema', '2', '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', '--expected-requirements', str(requirements)]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stdout + result.stderr)
            self.assertEqual(['F1'], json.loads(result.stdout)['non_blocking']['guard_bypass'])


PEER_SCRIPT = ROOT / 'config/skills/pr-review2/scripts/review_record.py'
PEER_SPEC = importlib.util.spec_from_file_location('review_record_peer', PEER_SCRIPT)
PEER_MODULE = importlib.util.module_from_spec(PEER_SPEC)
PEER_SPEC.loader.exec_module(PEER_MODULE)
COPIES = {'code-review-expert2': MODULE, 'pr-review2': PEER_MODULE}


class AcceptanceInventoryTests(unittest.TestCase):
    def test_cli_checks_omitted_criteria_and_preserves_verified_blockers(self):
        for script, profile in ((SCRIPT, 'general'), (PEER_SCRIPT, 'aura-peer')):
            with self.subTest(profile=profile):
                self.check_cli_inventory(script, profile)

    def check_cli_inventory(self, script, profile):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact, changed = root / 'review.json', root / 'changed.json'
            requirements = root / 'expected-requirements.json'
            changed.write_text(json.dumps(['src/paging.py']))
            requirements.write_text(json.dumps({
                **EXPECTED_REQUIREMENTS, 'R2': 'Empty input returns an empty page',
                'R3': 'An invalid offset returns an error',
            }))
            args = [sys.executable, str(script), str(artifact), '--expected-profile', profile,
                    '--min-schema', '2', '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                    '--require-check', 'tests', '--policy-known', '--expected-requirements', str(requirements)]
            second = {'id': 'R2', 'text': 'Empty input returns an empty page',
                      'state': 'met', 'implementation': ['src/paging.py:3'],
                      'verification': ['run:tests:exit-0']}
            third = {**second, 'id': 'R3', 'text': 'An invalid offset returns an error'}
            unmet = {**second, 'state': 'unmet', 'implementation': [], 'verification': []}
            cases = (
                ('complete', [second, third], 'complete', 'APPROVE', 0, [], []),
                ('omitted with claimed approval', [third], 'complete', 'APPROVE', 2, None, None),
                ('omitted', [third], 'incomplete', 'NEEDS_REVIEW', 1, [],
                 ['missing acceptance criterion: R2']),
                ('known failure', [unmet, third], 'complete', 'REQUEST_CHANGES', 1, ['requirement:R2'], []),
                ('known failure and omission', [unmet], 'incomplete', 'REQUEST_CHANGES', 1, ['requirement:R2'],
                 ['missing acceptance criterion: R3']),
            )
            for name, rows, state, verdict, exit_code, blockers, gaps in cases:
                with self.subTest(name=name):
                    value = current(profile=profile, claimed_verdict=verdict, claimed_run_status=state)
                    value['requirements'].extend(rows)
                    artifact.write_text(json.dumps(value))
                    result = subprocess.run(args, capture_output=True, text=True)
                    self.assertEqual(exit_code, result.returncode, result.stdout + result.stderr)
                    output = json.loads(result.stdout)
                    self.assertEqual(exit_code != 2, output['valid'])
                    if exit_code == 2:
                        self.assertEqual('NEEDS_REVIEW', output['verdict'])
                    else:
                        self.assertEqual(verdict, output['verdict'])
                        self.assertEqual(blockers, output['blockers'])
                        self.assertEqual(gaps, output['incomplete_reasons'])

    def test_resolved_contract_requires_an_inventory_even_for_legacy_records(self):
        for module, profile in ((MODULE, 'general'), (PEER_MODULE, 'aura-peer'), (PEER_MODULE, 'aura-self')):
            for fixture in (record, current):
                with self.subTest(profile=profile, fixture=fixture.__name__):
                    value = fixture()
                    value.update(profile=profile, requirements=[])
                    options = {'expected_profile': profile, 'expected_base': BASE, 'expected_head': HEAD,
                               'changed_files': ['src/paging.py'], 'required_checks': ['tests'],
                               'policy_known': True, 'min_schema': 1}
                    with self.assertRaises(module.InvalidRecord):
                        module.evaluate(value, **options)
                    self.assertEqual('APPROVE', module.evaluate(
                        value, expected_requirements={}, **options)['verdict'])
                    value['claimed_verdict'] = 'NEEDS_REVIEW'
                    if fixture is current:
                        value['claimed_run_status'] = 'incomplete'
                    result = module.evaluate(value, **options)
                    self.assertIn('acceptance criteria inventory unresolved', result['incomplete_reasons'])

    def test_changed_criterion_text_does_not_satisfy_expected_id(self):
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'criterion text differs'):
            PEER_MODULE.evaluate(
                peer(), min_schema=2, expected_profile='aura-peer', expected_base=BASE, expected_head=HEAD,
                changed_files=['src/paging.py'], required_checks=['tests'], policy_known=True,
                expected_requirements={'R1': 'First page starts at offset one'})


def open_boundary(value, gap_id='G1', material=True):
    """Add the verification gap that holds an unresolved boundary question."""
    value['verification_gaps'].append({'id': gap_id, 'material': material, 'cause': 'environment',
                                       'evidence': ['CI config not supplied; boundary question open']})
    return value


class BoundaryGapTests(unittest.TestCase):
    """A proven Minor defect with an unresolved boundary is neither blocker nor relief: NEEDS_REVIEW."""

    def evaluate(self, module, value, **options):
        params = {'min_schema': 2 if value['profile'] != 'general' else 1,
                  'expected_profile': value['profile'], 'expected_base': BASE, 'expected_head': HEAD,
                  'changed_files': ['src/paging.py'], 'required_checks': ['tests'], 'policy_known': True,
                  'expected_requirements': EXPECTED_REQUIREMENTS}
        params.update(options)
        return module.evaluate(value, **params)

    def each_copy(self, check):
        for name, module in COPIES.items():
            with self.subTest(copy=name):
                check(module)

    def test_unresolved_boundary_reads_needs_review_not_a_blocker(self):
        def check(module):
            value = open_boundary(peer(finding(boundary_gap='G1'), claimed_verdict='NEEDS_REVIEW',
                                       claimed_run_status='incomplete'))
            result = self.evaluate(module, value)
            self.assertEqual('NEEDS_REVIEW', result['verdict'])
            self.assertEqual([], result['blockers'])
            self.assertEqual(['F1'], result['unresolved_boundaries'])
            reason = [item for item in result['run_status']['reasons'] if item['ref'] == 'finding:F1']
            self.assertEqual([('environment', 'G1')], [(item['cause'], item['gap']) for item in reason])
        self.each_copy(check)

    def test_the_three_boundary_states_decide_the_verdict(self):
        def check(module):
            proven = peer(finding(security_boundary=True), claimed_verdict='REQUEST_CHANGES')
            self.assertEqual('REQUEST_CHANGES', self.evaluate(module, proven)['verdict'])
            cleared = peer(finding(security_boundary=False, non_blocking=relief('guard_bypass')))
            self.assertEqual('APPROVE', self.evaluate(module, cleared)['verdict'])
            unresolved = open_boundary(peer(finding(boundary_gap='G1'), claimed_verdict='NEEDS_REVIEW',
                                            claimed_run_status='incomplete'))
            self.assertEqual('NEEDS_REVIEW', self.evaluate(module, unresolved)['verdict'])
        self.each_copy(check)

    def test_another_blocker_still_decides_the_verdict(self):
        def check(module):
            value = open_boundary(peer(finding(boundary_gap='G1'), finding(id='F2'),
                                       claimed_verdict='REQUEST_CHANGES', claimed_run_status='incomplete'))
            result = self.evaluate(module, value)
            self.assertEqual(['finding:F2'], result['blockers'])
            self.assertEqual(['F1'], result['unresolved_boundaries'])
        self.each_copy(check)

    def test_gap_link_must_name_a_material_gap(self):
        def check(module):
            for value, message in (
                    (peer(finding(boundary_gap='G1')), 'material verification gap'),
                    (open_boundary(peer(finding(boundary_gap='G1')), material=False),
                     'material verification gap'),
                    (open_boundary(peer(finding(boundary_gap='G9'))), 'material verification gap'),
                    (open_boundary(peer(finding(boundary_gap=''))), 'material verification gap'),
                    (open_boundary(peer(finding(boundary_gap=['G1']))), 'material verification gap')):
                with self.assertRaisesRegex(module.InvalidRecord, message):
                    self.evaluate(module, value)
        self.each_copy(check)

    def test_boundary_gap_needs_an_active_change_origin_minor_defect(self):
        cases = [
            ({'severity': 'Critical'}, 'only to a Minor finding'),
            ({'severity': 'Style'}, 'only to a Minor finding'),
            ({'status': 'fixed-and-verified'}, 'only to an active finding'),
            ({'status': 'rejected-with-evidence'}, 'only to an active finding'),
            ({'origin': 'base'}, 'change-introduced defect'),
            ({'origin': 'unknown'}, 'change-introduced defect'),
            ({'reachable': False}, 'change-introduced defect'),
            ({'defect': False}, 'change-introduced defect'),
            ({'route': 'observation'}, 'change-introduced defect'),
            ({'route': 'carried'}, 'change-introduced defect'),
        ]

        def check(module):
            for changes, message in cases:
                with self.subTest(changes=changes):
                    value = open_boundary(peer(finding(boundary_gap='G1', **changes)))
                    with self.assertRaisesRegex(module.InvalidRecord, message):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_boundary_gap_excludes_every_other_decision_field(self):
        cases = [
            {'security_boundary': True}, {'security_boundary': False},
            {'security_boundary': False, 'non_blocking': relief('guard_bypass')},
            {'blocking_reasons': ['contradicted_claim']}, {'blocking_reasons': ['unmet_requirement']},
            {'blocking_reasons': ['introduced_defect']}, {'blocking_reasons': ['introduced_gate_failure']},
            {'blocking_reasons': ['aspirational_doc']}, {'blocking_reasons': ['missing_issue']},
        ]

        def check(module):
            for changes in cases:
                with self.subTest(changes=changes):
                    value = open_boundary(peer(finding(boundary_gap='G1', **changes)))
                    with self.assertRaisesRegex(module.InvalidRecord, 'boundary_gap'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_boundary_gap_is_bound_to_aura_peer_schema2(self):
        def check(module):
            for profile in ('general', 'aura-self'):
                with self.subTest(profile=profile):
                    value = open_boundary(peer(finding(boundary_gap='G1'), profile=profile))
                    with self.assertRaisesRegex(module.InvalidRecord, 'only to the aura-peer profile'):
                        self.evaluate(module, value)
            value = record()
            value['profile'] = 'aura-peer'
            value['findings'] = [finding(boundary_gap='G1')]
            value['verification_gaps'] = [{'id': 'G1', 'material': True, 'evidence': ['open']}]
            value['claimed_verdict'] = 'NEEDS_REVIEW'
            with self.assertRaisesRegex(module.InvalidRecord, 'schema 2 field in schema 1 record'):
                self.evaluate(module, value, min_schema=1)
        self.each_copy(check)

    def test_unresolved_boundary_cannot_claim_approval_or_completion(self):
        def check(module):
            value = open_boundary(peer(finding(boundary_gap='G1'), claimed_verdict='APPROVE',
                                       claimed_run_status='incomplete'))
            with self.assertRaisesRegex(module.InvalidRecord, 'claimed verdict inconsistent'):
                self.evaluate(module, value)
            value = open_boundary(peer(finding(boundary_gap='G1'), claimed_verdict='NEEDS_REVIEW'))
            with self.assertRaisesRegex(module.InvalidRecord, 'claimed run status inconsistent'):
                self.evaluate(module, value)
        self.each_copy(check)


FROZEN = dict(EXPECTED_REQUIREMENTS)


def bound(*findings, **overrides):
    """A schema 2 aura-peer record under the opt-in issue-bound scope."""
    value = peer(*findings, scope='issue-bound')
    value.update(overrides)
    return value


def outside(evidence=('criteria: R1 names only the first page offset',), requirements=('R1',)):
    return {'basis': 'out_of_scope', 'evidence': list(evidence), 'requirements': list(requirements)}


class IssueBoundScopeTests(unittest.TestCase):
    """Issue-bound peer scope turns verified out-of-criteria findings into notes; default stays strict."""

    def evaluate(self, module, value, **options):
        params = {'min_schema': 2 if value['profile'] != 'general' else 1,
                  'expected_profile': value['profile'], 'expected_base': BASE, 'expected_head': HEAD,
                  'changed_files': ['src/paging.py'], 'required_checks': ['tests'], 'policy_known': True,
                  'expected_requirements': EXPECTED_REQUIREMENTS}
        if value.get('scope') == 'issue-bound':
            params.update(expected_scope='issue-bound', frozen_requirements=FROZEN)
        params.update(options)
        return module.evaluate(value, **params)

    def each_copy(self, check):
        for name, module in COPIES.items():
            with self.subTest(copy=name):
                check(module)

    def test_out_of_scope_note_does_not_block_a_minor_or_critical(self):
        def check(module):
            for severity in ('Minor', 'Critical'):
                with self.subTest(severity=severity):
                    value = bound(finding(severity=severity, security_boundary=False, non_blocking=outside()))
                    result = self.evaluate(module, value)
                    self.assertEqual('APPROVE', result['verdict'])
                    self.assertEqual([], result['blockers'])
                    self.assertEqual(['F1'], result['non_blocking']['out_of_scope'])
                    self.assertEqual('issue-bound', result['scope'])
                    self.assertTrue(result['requirements_frozen'])
        self.each_copy(check)

    def test_out_of_scope_may_relax_a_claim_beyond_the_criteria(self):
        def check(module):
            value = bound(finding(defect=False, blocking_reasons=['contradicted_claim'],
                                  security_boundary=False, non_blocking=outside()))
            self.assertEqual('APPROVE', self.evaluate(module, value)['verdict'])
            for reasons in (['unmet_requirement'], ['introduced_gate_failure'], ['missing_issue'],
                            ['contradicted_claim', 'unmet_requirement']):
                with self.subTest(reasons=reasons):
                    value = bound(finding(blocking_reasons=reasons, security_boundary=False,
                                          non_blocking=outside()))
                    with self.assertRaisesRegex(module.InvalidRecord, 'out_of_scope'):
                        self.evaluate(module, value)
            value = bound(finding(defect=False, security_boundary=False, non_blocking=outside()))
            with self.assertRaisesRegex(module.InvalidRecord, 'out_of_scope'):
                self.evaluate(module, value)
        self.each_copy(check)

    def test_out_of_scope_is_rejected_without_issue_bound_scope(self):
        def check(module):
            for severity in ('Minor', 'Critical'):
                with self.subTest(severity=severity):
                    value = peer(finding(severity=severity, security_boundary=False, non_blocking=outside()))
                    with self.assertRaisesRegex(module.InvalidRecord, 'issue-bound'):
                        self.evaluate(module, value)
                    value['scope'] = 'full'
                    with self.assertRaisesRegex(module.InvalidRecord, 'issue-bound'):
                        self.evaluate(module, value, expected_scope='full')
        self.each_copy(check)

    def test_out_of_scope_is_rejected_on_a_security_boundary(self):
        def check(module):
            for flag in (True, None):
                with self.subTest(security_boundary=flag):
                    changes = {} if flag is None else {'security_boundary': flag}
                    value = bound(finding(severity='Critical', non_blocking=outside(), **changes))
                    with self.assertRaisesRegex(module.InvalidRecord, 'security_boundary false'):
                        self.evaluate(module, value)
            value = bound(finding(severity='Critical', security_boundary=True), claimed_verdict='REQUEST_CHANGES')
            self.assertEqual(['finding:F1'], self.evaluate(module, value)['blockers'])
        self.each_copy(check)

    def test_out_of_scope_needs_its_related_requirement_met(self):
        def check(module):
            for state in ('unmet', 'partial', 'unverified'):
                with self.subTest(state=state):
                    value = bound(finding(security_boundary=False, non_blocking=outside()))
                    value['requirements'][0]['state'] = state
                    if state == 'unverified':
                        value['requirements'][0]['gap'] = 'G1'
                        value['verification_gaps'].append({'id': 'G1', 'material': True, 'cause': 'pending',
                                                           'evidence': ['CI run still pending']})
                    with self.assertRaisesRegex(module.InvalidRecord, 'met requirement'):
                        self.evaluate(module, value)
            for requirements in ((), ('R9',), ('R1', 'R1'), ('',), (7,)):
                with self.subTest(requirements=requirements):
                    value = bound(finding(security_boundary=False, non_blocking=outside(requirements=requirements)))
                    with self.assertRaisesRegex(module.InvalidRecord, 'requirement'):
                        self.evaluate(module, value)
            value = bound(finding(security_boundary=False, non_blocking=outside()))
            value['findings'][0]['non_blocking'].pop('requirements')
            with self.assertRaisesRegex(module.InvalidRecord, 'non_blocking'):
                self.evaluate(module, value)
        self.each_copy(check)

    def test_requirement_id_drift_from_the_frozen_inventory_is_rejected(self):
        extra = {'id': 'R2', 'text': 'Empty input returns an empty page', 'state': 'met',
                 'implementation': ['src/paging.py:3'], 'verification': ['run:tests:exit-0']}

        def check(module):
            drifted = {**EXPECTED_REQUIREMENTS, 'R2': extra['text']}
            value = bound(finding(security_boundary=False, non_blocking=outside()))
            value['requirements'].append(extra)
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements=drifted)
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements=drifted, frozen_requirements=FROZEN)
            value['requirements'] = [{**value['requirements'][0], 'id': 'R1b'}]
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements={'R1b': EXPECTED_REQUIREMENTS['R1']})
            changed_text = {'R1': 'First page starts at offset one'}
            value = bound()
            value['requirements'][0]['text'] = changed_text['R1']
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements=changed_text)
            self.assertEqual('APPROVE', self.evaluate(module, value, expected_requirements=changed_text,
                                                      frozen_requirements=changed_text)['verdict'])
        self.each_copy(check)

    def test_issue_bound_scope_needs_the_frozen_inventory_on_every_round(self):
        def check(module):
            first_round = bound()
            rereview = bound()
            rereview['rereview'] = {'previous_head': PRIOR, 'prior_finding_ids': []}
            cases = (bound(finding(security_boundary=False, non_blocking=outside())), first_round, rereview,
                     bound(finding(), claimed_verdict='REQUEST_CHANGES'))
            for value in cases:
                with self.subTest(record=value):
                    with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                        self.evaluate(module, value, frozen_requirements=None)
            # Healthy control: round one supplies its own inventory as the frozen one.
            result = self.evaluate(module, bound(), frozen_requirements=dict(EXPECTED_REQUIREMENTS))
            self.assertEqual('APPROVE', result['verdict'])
            self.assertTrue(result['requirements_frozen'])
            result = self.evaluate(module, rereview)
            self.assertEqual('APPROVE', result['verdict'])
            for frozen in ({'R1': ''}, ['R1'], {'': 'x'}):
                with self.subTest(frozen=frozen):
                    with self.assertRaisesRegex(module.InvalidRecord, 'frozen'):
                        self.evaluate(module, bound(), frozen_requirements=frozen)
        self.each_copy(check)

    def test_explicit_empty_current_inventory_cannot_skip_the_frozen_match(self):
        def check(module):
            value = bound()
            with self.assertRaisesRegex(module.InvalidRecord, 'differ from the frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements={})
            self.assertEqual('APPROVE', self.evaluate(module, value)['verdict'])
        self.each_copy(check)

    def test_record_side_criterion_drift_is_rejected_with_fixed_trusted_files(self):
        extra = {'id': 'R2', 'text': 'Empty input returns an empty page', 'state': 'met',
                 'implementation': ['src/paging.py:3'], 'verification': ['run:tests:exit-0']}

        def check(module):
            value = bound()
            value['requirements'].append(extra)
            with self.assertRaisesRegex(module.InvalidRecord,
                                        'requirement IDs or text differ from the frozen first-round inventory'):
                self.evaluate(module, value, expected_requirements=dict(EXPECTED_REQUIREMENTS),
                              frozen_requirements=dict(FROZEN))
        self.each_copy(check)

    def test_verified_empty_inventory_keeps_the_missing_issue_blocker(self):
        def check(module):
            missing = bound(requirements=[], claimed_verdict='REQUEST_CHANGES',
                            contract={'state': 'missing_reference', 'evidence': ['PR body names no issue']})
            result = self.evaluate(module, missing, expected_requirements={}, frozen_requirements={})
            self.assertEqual('REQUEST_CHANGES', result['verdict'])
            self.assertEqual(['missing-issue-reference'], result['blockers'])
            no_criteria = bound(requirements=[])
            result = self.evaluate(module, no_criteria, expected_requirements={}, frozen_requirements={})
            self.assertEqual('APPROVE', result['verdict'])
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, no_criteria, expected_requirements={}, frozen_requirements=None)
            with self.assertRaisesRegex(module.InvalidRecord, 'frozen first-round inventory'):
                self.evaluate(module, no_criteria, expected_requirements={}, frozen_requirements=dict(FROZEN))
        self.each_copy(check)

    def test_scope_is_bound_to_the_trusted_invocation(self):
        def check(module):
            value = bound(finding(security_boundary=False, non_blocking=outside()))
            for expected in (None, 'full'):
                with self.subTest(expected=expected):
                    with self.assertRaisesRegex(module.InvalidRecord, 'scope differs'):
                        self.evaluate(module, value, expected_scope=expected)
            with self.assertRaisesRegex(module.InvalidRecord, 'scope differs'):
                self.evaluate(module, peer(), expected_scope='issue-bound')
            for scope in ('issue_bound', 'narrow', None, 1):
                with self.subTest(scope=scope):
                    with self.assertRaisesRegex(module.InvalidRecord, 'scope'):
                        self.evaluate(module, peer(scope=scope), expected_scope='issue-bound')
            for expected in ('narrow', 1):
                with self.subTest(expected_scope=expected):
                    with self.assertRaisesRegex(module.InvalidRecord, 'expected scope'):
                        self.evaluate(module, peer(), expected_scope=expected)
        self.each_copy(check)

    def test_issue_bound_scope_is_peer_schema2_only(self):
        def check(module):
            for profile in ('general', 'aura-self'):
                with self.subTest(profile=profile):
                    value = bound(profile=profile)
                    with self.assertRaisesRegex(module.InvalidRecord, 'aura-peer'):
                        self.evaluate(module, value)
            value = record()
            value.update(profile='aura-peer', scope='issue-bound')
            with self.assertRaisesRegex(module.InvalidRecord, 'schema 2 field in schema 1 record'):
                self.evaluate(module, value, expected_scope='issue-bound', frozen_requirements=FROZEN,
                              min_schema=1)
            with self.assertRaisesRegex(module.InvalidRecord, 'issue-bound'):
                self.evaluate(module, peer(), frozen_requirements=FROZEN)
        self.each_copy(check)

    def test_default_scope_records_are_unchanged(self):
        def check(module):
            result = self.evaluate(module, peer(finding(security_boundary=False, non_blocking=relief())))
            self.assertEqual('APPROVE', result['verdict'])
            self.assertEqual({'immaterial': ['F1'], 'guard_bypass': [], 'fix_surface': [], 'follow_up': []},
                             result['non_blocking'])
            self.assertNotIn('scope', result)
            self.assertNotIn('requirements_frozen', result)
            critical = peer(finding(severity='Critical'), claimed_verdict='REQUEST_CHANGES')
            self.assertEqual(['finding:F1'], self.evaluate(module, critical)['blockers'])
            explicit = self.evaluate(module, peer(scope='full'), expected_scope='full')
            self.assertEqual('full', explicit['scope'])
            with self.assertRaisesRegex(module.InvalidRecord, 'only to a Minor finding'):
                self.evaluate(module, peer(finding(severity='Critical', security_boundary=False,
                                                   non_blocking=relief())))
            under_bound = bound(finding(severity='Critical', security_boundary=False, non_blocking=relief()))
            with self.assertRaisesRegex(module.InvalidRecord, 'only to a Minor finding'):
                self.evaluate(module, under_bound)
            blocker = bound(finding(severity='Critical'), claimed_verdict='REQUEST_CHANGES')
            self.assertEqual(['finding:F1'], self.evaluate(module, blocker)['blockers'])
        self.each_copy(check)

    def test_cli_binds_scope_and_frozen_inventory(self):
        for script in (SCRIPT, PEER_SCRIPT):
            with self.subTest(script=script.parent.parent.name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                artifact, changed = root / 'review.json', root / 'changed.json'
                requirements, frozen = root / 'expected-requirements.json', root / 'frozen-requirements.json'
                artifact.write_text(json.dumps(bound(finding(severity='Critical', security_boundary=False,
                                                             non_blocking=outside()))))
                changed.write_text(json.dumps(['src/paging.py']))
                requirements.write_text(json.dumps(EXPECTED_REQUIREMENTS))
                frozen.write_text(json.dumps(FROZEN))
                base = [sys.executable, str(script), str(artifact), '--expected-profile', 'aura-peer',
                        '--min-schema', '2', '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                        '--require-check', 'tests', '--policy-known', '--expected-requirements', str(requirements)]
                bound_args = base + ['--expected-scope', 'issue-bound', '--frozen-requirements', str(frozen)]
                result = subprocess.run(bound_args, capture_output=True, text=True)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(['F1'], output['non_blocking']['out_of_scope'])
                self.assertEqual(('issue-bound', True), (output['scope'], output['requirements_frozen']))
                empty = root / 'empty-requirements.json'
                empty.write_text('{}')
                empty_current = [str(empty) if item == str(requirements) else item for item in bound_args]
                result = subprocess.run(empty_current, capture_output=True, text=True)
                self.assertEqual(2, result.returncode, result.stdout + result.stderr)
                for args in (base, base + ['--expected-scope', 'issue-bound']):
                    result = subprocess.run(args, capture_output=True, text=True)
                    self.assertEqual(2, result.returncode, result.stdout + result.stderr)
                    self.assertFalse(json.loads(result.stdout)['valid'])


def origin_gap(value, gap_id='G-origin', material=True):
    value['verification_gaps'].append({'id': gap_id, 'material': material, 'cause': 'environment',
                                       'evidence': ['merge-base build failed; origin of the defect not evidenced']})
    return value


MAINTAINER_ITEM = 'Maintainer decision: accept the pre-existing page overflow as a residual or fix it first'


class HardeningCase(unittest.TestCase):
    def evaluate(self, module, value, **options):
        params = {'min_schema': 2 if value['profile'] != 'general' else 1,
                  'expected_profile': value['profile'], 'expected_base': BASE, 'expected_head': HEAD,
                  'changed_files': ['src/paging.py'], 'required_checks': ['tests'], 'policy_known': True,
                  'expected_requirements': EXPECTED_REQUIREMENTS}
        params.update(options)
        return module.evaluate(value, **params)

    def each_copy(self, check):
        for name, module in COPIES.items():
            with self.subTest(copy=name):
                check(module)


class UnknownOriginTests(HardeningCase):
    def test_unknown_origin_critical_defect_cannot_approve(self):
        def check(module):
            for profile in ('general', 'aura-peer', 'aura-self'):
                with self.subTest(profile=profile):
                    value = current(profile=profile, findings=[finding(severity='Critical', origin='unknown')])
                    with self.assertRaisesRegex(module.InvalidRecord, 'missing origin_gap: finding:F1'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_origin_decides_between_blocker_residual_and_gap(self):
        def check(module):
            for profile in ('general', 'aura-peer'):
                with self.subTest(profile=profile):
                    change = current(profile=profile, findings=[finding(severity='Critical')],
                                     claimed_verdict='REQUEST_CHANGES')
                    result = self.evaluate(module, change)
                    self.assertEqual(('REQUEST_CHANGES', ['finding:F1'], [], []),
                                     (result['verdict'], result['blockers'], result['residuals'],
                                      result['unresolved_origins']))
                    base = current(profile=profile, findings=[finding(origin='base')])
                    result = self.evaluate(module, base)
                    self.assertEqual(('APPROVE', [], ['F1'], []),
                                     (result['verdict'], result['blockers'], result['residuals'],
                                      result['unresolved_origins']))
                    unknown = origin_gap(current(
                        profile=profile, claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete',
                        findings=[finding(severity='Critical', origin='unknown', origin_gap='G-origin')]))
                    result = self.evaluate(module, unknown)
                    self.assertEqual(('NEEDS_REVIEW', [], [], ['F1']),
                                     (result['verdict'], result['blockers'], result['residuals'],
                                      result['unresolved_origins']))
                    self.assertIn('unresolved origin: F1', result['incomplete_reasons'])
                    self.assertEqual(('incomplete', ['environment']),
                                     (result['run_status']['state'], result['run_status']['causes']))
        self.each_copy(check)

    def test_self_mode_still_refuses_and_records_the_gap(self):
        def check(module):
            value = origin_gap(current(profile='aura-self', claimed_verdict='REQUEST_CHANGES',
                                       claimed_run_status='incomplete',
                                       findings=[finding(origin='unknown', origin_gap='G-origin')]))
            result = self.evaluate(module, value)
            self.assertEqual(('REQUEST_CHANGES', ['F1'], ['F1']),
                             (result['verdict'], result['self_disqualifying'], result['unresolved_origins']))
        self.each_copy(check)

    def test_another_blocker_still_decides_the_verdict(self):
        def check(module):
            value = origin_gap(current(profile='aura-peer', claimed_verdict='REQUEST_CHANGES',
                                       claimed_run_status='incomplete',
                                       findings=[finding(origin='unknown', origin_gap='G-origin'),
                                                 finding(id='F2')]))
            result = self.evaluate(module, value)
            self.assertEqual((['finding:F2'], ['F1']), (result['blockers'], result['unresolved_origins']))
        self.each_copy(check)

    def test_unknown_origin_needs_a_gap_on_every_route_and_active_state(self):
        def check(module):
            for changes in ({'route': 'observation'}, {'route': 'carried'},
                            {'status': 'deferred-with-rationale'}, {'severity': 'Style'}):
                with self.subTest(changes=changes):
                    value = current(profile='aura-peer', findings=[finding(origin='unknown', **changes)])
                    with self.assertRaisesRegex(module.InvalidRecord, 'missing origin_gap'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_origin_gap_applies_only_to_an_active_unevidenced_defect(self):
        def check(module):
            for changes in ({'origin': 'change'}, {'origin': 'base'}, {'defect': False},
                            {'reachable': False}, {'status': 'fixed-and-verified'},
                            {'status': 'rejected-with-evidence'}):
                with self.subTest(changes=changes):
                    fields = {'origin': 'unknown', 'origin_gap': 'G-origin'}
                    fields.update(changes)
                    value = origin_gap(current(profile='aura-peer', findings=[finding(**fields)]))
                    with self.assertRaisesRegex(module.InvalidRecord, 'field not applicable'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_origin_gap_must_name_a_material_gap(self):
        def check(module):
            for value in (current(profile='aura-peer', findings=[finding(origin='unknown', origin_gap='G-origin')]),
                          origin_gap(current(profile='aura-peer',
                                             findings=[finding(origin='unknown', origin_gap='G-origin')]),
                                     material=False),
                          origin_gap(current(profile='aura-peer', findings=[finding(origin='unknown', origin_gap='G9')])),
                          origin_gap(current(profile='aura-peer', findings=[finding(origin='unknown', origin_gap='')])),
                          origin_gap(current(profile='aura-peer',
                                             findings=[finding(origin='unknown', origin_gap=['G-origin'])]))):
                with self.subTest(value=value['findings'][0]['origin_gap']):
                    value.update(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
                    with self.assertRaisesRegex(module.InvalidRecord, 'material verification gap'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_legacy_record_reads_unknown_origin_as_incomplete(self):
        def check(module):
            value = record()
            value['findings'] = [finding(severity='Critical', origin='unknown')]
            with self.assertRaisesRegex(module.InvalidRecord, 'claimed verdict inconsistent'):
                self.evaluate(module, value)
            value['claimed_verdict'] = 'NEEDS_REVIEW'
            result = self.evaluate(module, value)
            self.assertEqual(('NEEDS_REVIEW', ['F1'], ['unknown']),
                             (result['verdict'], result['unresolved_origins'], result['run_status']['causes']))
            value['findings'][0]['origin_gap'] = 'G-origin'
            with self.assertRaisesRegex(module.InvalidRecord, 'schema 2 field in schema 1 record'):
                self.evaluate(module, origin_gap(value))
        self.each_copy(check)


class ResidualTests(HardeningCase):
    def test_active_base_origin_findings_are_listed(self):
        def check(module):
            for profile in ('general', 'aura-peer'):
                with self.subTest(profile=profile):
                    value = current(profile=profile, findings=[
                        finding(origin='base'),
                        finding(id='F2', origin='base', severity='Style'),
                        finding(id='F3', origin='base', status='fixed-and-verified'),
                        finding(id='F4', origin='base', route='observation'),
                        finding(id='F5', origin='base', defect=False, status='deferred-with-rationale')])
                    result = self.evaluate(module, value)
                    self.assertEqual(('APPROVE', ['F1', 'F5'], {}),
                                     (result['verdict'], result['residuals'], result['maintainer_decisions']))
        self.each_copy(check)

    def test_critical_peer_residual_needs_a_maintainer_decision(self):
        def check(module):
            value = current(profile='aura-peer', findings=[finding(severity='Critical', origin='base')])
            with self.assertRaisesRegex(module.InvalidRecord, 'missing maintainer_decision: finding:F1'):
                self.evaluate(module, value)
            value['findings'][0]['maintainer_decision'] = MAINTAINER_ITEM
            result = self.evaluate(module, value)
            self.assertEqual(('APPROVE', ['F1'], {'F1': MAINTAINER_ITEM}),
                             (result['verdict'], result['residuals'], result['maintainer_decisions']))
        self.each_copy(check)

    def test_maintainer_decision_applies_only_to_an_active_critical_peer_residual(self):
        def check(module):
            cases = [({'severity': 'Minor'}, 'aura-peer'), ({'origin': 'change'}, 'aura-peer'),
                     ({'origin': 'unknown', 'origin_gap': 'G-origin'}, 'aura-peer'),
                     ({'status': 'fixed-and-verified'}, 'aura-peer'), ({'route': 'observation'}, 'aura-peer'),
                     ({}, 'general'), ({}, 'aura-self')]
            for changes, profile in cases:
                with self.subTest(changes=changes, profile=profile):
                    fields = {'severity': 'Critical', 'origin': 'base', 'maintainer_decision': MAINTAINER_ITEM}
                    fields.update(changes)
                    value = origin_gap(current(profile=profile, findings=[finding(**fields)]))
                    with self.assertRaisesRegex(module.InvalidRecord, 'field not applicable'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_malformed_maintainer_decision_is_rejected(self):
        def check(module):
            for item in ('', '   ', ['decision'], 7, None):
                with self.subTest(item=item):
                    value = current(profile='aura-peer', findings=[finding(severity='Critical', origin='base',
                                                                           maintainer_decision=item)])
                    with self.assertRaisesRegex(module.InvalidRecord, 'maintainer decision'):
                        self.evaluate(module, value)
        self.each_copy(check)

    def test_legacy_peer_residual_reads_incomplete(self):
        def check(module):
            value = record()
            value['profile'] = 'aura-peer'
            value['findings'] = [finding(severity='Critical', origin='base')]
            with self.assertRaisesRegex(module.InvalidRecord, 'claimed verdict inconsistent'):
                self.evaluate(module, value, min_schema=1)
            value['claimed_verdict'] = 'NEEDS_REVIEW'
            result = self.evaluate(module, value, min_schema=1)
            self.assertIn('residual without maintainer decision: F1', result['incomplete_reasons'])
            self.assertEqual(['unknown'], result['run_status']['causes'])
        self.each_copy(check)


class MinimumSchemaTests(HardeningCase):
    def evaluate(self, module, value, **options):
        options.setdefault('min_schema', None)
        return super().evaluate(module, value, **options)

    def legacy(self, profile):
        value = record()
        value['profile'] = profile
        return value

    def test_aura_profiles_refuse_schema_1_by_default(self):
        def check(module):
            for profile in ('aura-peer', 'aura-self'):
                with self.subTest(profile=profile):
                    with self.assertRaisesRegex(module.InvalidRecord,
                                                'schema 1 is below the minimum schema 5'):
                        self.evaluate(module, self.legacy(profile))
                    self.assertEqual('APPROVE', self.evaluate(module, self.legacy(profile), min_schema=1)['verdict'])
                    with self.assertRaisesRegex(module.InvalidRecord, 'schema 2 is below the minimum schema 5'):
                        self.evaluate(module, current(profile=profile))
                    self.assertEqual('APPROVE', self.evaluate(module, current(profile=profile), min_schema=2)['verdict'])
        self.each_copy(check)

    def test_general_legacy_requires_explicit_archive_mode(self):
        def check(module):
            with self.assertRaisesRegex(module.InvalidRecord, 'minimum schema 5'):
                self.evaluate(module, record())
            self.assertFalse(self.evaluate(module, record(), min_schema=1)['ready'])
            with self.assertRaisesRegex(module.InvalidRecord, 'below the minimum'):
                self.evaluate(module, record(), min_schema=2)
            self.assertEqual('APPROVE', self.evaluate(module, current(), min_schema=2)['verdict'])
        self.each_copy(check)

    def test_minimum_schema_value_is_checked(self):
        def check(module):
            for value in (0, 6, '2', True, 2.0):
                with self.subTest(value=value):
                    with self.assertRaisesRegex(module.InvalidRecord, 'minimum schema'):
                        self.evaluate(module, current(), min_schema=value)
        self.each_copy(check)

    def test_cli_min_schema(self):
        for script in (SCRIPT, PEER_SCRIPT):
            with self.subTest(script=script.parent.parent.name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                artifact, changed = root / 'review.json', root / 'changed.json'
                artifact.write_text(json.dumps(self.legacy('aura-peer')))
                changed.write_text(json.dumps(['src/paging.py']))
                args = [sys.executable, str(script), str(artifact), '--expected-profile', 'aura-peer',
                        '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                        '--require-check', 'tests', '--policy-known', *inventory_args(root)]
                result = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(2, result.returncode, result.stdout + result.stderr)
                self.assertIn('below the minimum', json.loads(result.stdout)['errors'][0])
                result = subprocess.run(args + ['--min-schema', '1'], capture_output=True, text=True)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                result = subprocess.run(args + ['--min-schema', '3'], capture_output=True, text=True)
                self.assertEqual(2, result.returncode, result.stdout + result.stderr)


class RequiredCheckIdentityTests(HardeningCase):
    NAMES = ['CI//lint', 'lint/', './lint', 'win\\build', 'build / test (ubuntu-latest)', '../escape', '/abs']

    def with_checks(self, names):
        value = record()
        value['checks'] = [{'id': name, 'required': True, 'status': 'passed', 'attribution': 'not_applicable',
                            'head': HEAD, 'evidence': ['run:' + name]} for name in names]
        return value

    def test_any_nonempty_unique_check_name_is_accepted(self):
        def check(module):
            result = self.evaluate(module, self.with_checks(self.NAMES), required_checks=self.NAMES)
            self.assertEqual('APPROVE', result['verdict'])
            value = self.with_checks([])
            value['claimed_verdict'] = 'NEEDS_REVIEW'
            result = self.evaluate(module, value, required_checks=['CI//lint'])
            self.assertEqual(['missing required check: CI//lint'], result['incomplete_reasons'])
        self.each_copy(check)

    def test_empty_or_duplicate_check_names_are_rejected(self):
        def check(module):
            for names in ([''], ['   '], ['lint', 'lint'], [7], [None]):
                with self.subTest(names=names):
                    with self.assertRaisesRegex(module.InvalidRecord, 'required check identities'):
                        self.evaluate(module, self.with_checks(['lint']), required_checks=names)
        self.each_copy(check)

    def test_cli_accepts_a_slash_check_name(self):
        for script in (SCRIPT, PEER_SCRIPT):
            with self.subTest(script=script.parent.parent.name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                artifact, changed = root / 'review.json', root / 'changed.json'
                artifact.write_text(json.dumps(self.with_checks(['CI//lint'])))
                changed.write_text(json.dumps(['src/paging.py']))
                result = subprocess.run([sys.executable, str(script), str(artifact), '--min-schema', '1', '--expected-profile', 'general',
                                         '--expected-base', BASE, '--expected-head', HEAD,
                                         '--changed-files', str(changed), '--require-check', 'CI//lint',
                                         '--policy-known', *inventory_args(root)], capture_output=True, text=True)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)


class DocumentedBehaviorTests(HardeningCase):
    """Pin validator behavior that the skill text describes, without changing policy."""

    def issue_bound(self, module, value, **options):
        params = {'expected_scope': 'issue-bound', 'frozen_requirements': FROZEN}
        params.update(options)
        return self.evaluate(module, value, **params)

    def test_issue_bound_scope_alone_keeps_the_run_complete(self):
        def check(module):
            for value in (bound(), bound(finding(severity='Critical', security_boundary=False,
                                                 non_blocking=outside()))):
                with self.subTest(findings=len(value['findings'])):
                    result = self.issue_bound(module, value)
                    status = result['run_status']
                    self.assertEqual('APPROVE', result['verdict'])
                    self.assertEqual(('complete', 'complete'), (status['state'], status['approved_scope_status']))
                    self.assertEqual(([], [], []), (status['causes'], status['reasons'], status['authorities']))
            with self.assertRaisesRegex(module.InvalidRecord, 'claimed run status inconsistent'):
                self.issue_bound(module, bound(claimed_run_status='incomplete'))
            limited = scoped(bound(), 'brief: review src/paging.py only')
            result = self.issue_bound(module, limited, changed_files=TWO_FILES)
            status = result['run_status']
            self.assertEqual('NEEDS_REVIEW', result['verdict'])
            self.assertEqual(('incomplete', 'complete'), (status['state'], status['approved_scope_status']))
            self.assertEqual(['scope_limit'], status['causes'])
        self.each_copy(check)

    def test_issue_bound_empty_inventory_files_no_note_and_keeps_the_default_pipeline(self):
        def empty(*findings, **overrides):
            return bound(*findings, requirements=[], **overrides)

        def check(module):
            options = {'expected_requirements': {}, 'frozen_requirements': {}}
            for requirements in ((), ('R1',)):
                with self.subTest(requirements=requirements):
                    note = empty(finding(severity='Critical', security_boundary=False,
                                         non_blocking=outside(requirements=requirements)))
                    with self.assertRaisesRegex(module.InvalidRecord, 'out_of_scope'):
                        self.issue_bound(module, note, **options)
            critical = empty(finding(severity='Critical'), claimed_verdict='REQUEST_CHANGES')
            result = self.issue_bound(module, critical, **options)
            self.assertEqual(['finding:F1'], result['blockers'])
            self.assertEqual('complete', result['run_status']['state'])
            minor = empty(finding(security_boundary=False, non_blocking=relief()))
            result = self.issue_bound(module, minor, **options)
            self.assertEqual('APPROVE', result['verdict'])
            self.assertEqual(['F1'], result['non_blocking']['immaterial'])
            self.assertEqual([], result['non_blocking']['out_of_scope'])
        self.each_copy(check)

    def test_base_attributed_required_failure_is_an_open_gate_not_a_blocker(self):
        def check(module):
            for profile in ('general', 'aura-peer'):
                with self.subTest(profile=profile):
                    value = current(profile=profile, claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
                    value['checks'][0].update(status='failed', attribution='pre_existing', cause='other',
                                              evidence=['run:tests:exit-1', 'merge-base run:tests:exit-1'])
                    result = self.evaluate(module, value)
                    self.assertEqual('NEEDS_REVIEW', result['verdict'])
                    self.assertEqual([], result['blockers'])
                    self.assertEqual(['unresolved check: tests'], result['incomplete_reasons'])
                    self.assertEqual(['other'], result['run_status']['causes'])
                    for claimed in ('APPROVE', 'REQUEST_CHANGES'):
                        with self.subTest(claimed=claimed):
                            with self.assertRaisesRegex(module.InvalidRecord, 'claimed verdict inconsistent'):
                                self.evaluate(module, dict(value, claimed_verdict=claimed))
                    with self.assertRaisesRegex(module.InvalidRecord, 'claimed run status inconsistent'):
                        self.evaluate(module, dict(value, claimed_run_status='complete'))
                    with_blocker = copy.deepcopy(value)
                    with_blocker.update(findings=[finding(severity='Critical')], claimed_verdict='REQUEST_CHANGES')
                    result = self.evaluate(module, with_blocker)
                    self.assertEqual('REQUEST_CHANGES', result['verdict'])
                    self.assertEqual(['finding:F1'], result['blockers'])
                    self.assertEqual(['unresolved check: tests'], result['incomplete_reasons'])
                    self.assertEqual(('incomplete', ['other']),
                                     (result['run_status']['state'], result['run_status']['causes']))
                    with self.assertRaisesRegex(module.InvalidRecord, 'claimed verdict inconsistent'):
                        self.evaluate(module, dict(with_blocker, claimed_verdict='NEEDS_REVIEW'))
                    introduced = copy.deepcopy(value)
                    introduced['checks'][0]['attribution'] = 'introduced'
                    del introduced['checks'][0]['cause']
                    introduced.update(claimed_verdict='REQUEST_CHANGES', claimed_run_status='complete')
                    self.assertEqual(['check:tests'], self.evaluate(module, introduced)['blockers'])
        self.each_copy(check)


class NonBlockingNegativeTests(unittest.TestCase):
    """Negative controls for the non_blocking relief and the security_boundary key, in both validator copies."""

    RELAXES = 'non_blocking relaxes only the introduced-defect branch'

    def evaluate(self, module, value):
        return module.evaluate(value, min_schema=2, expected_profile='aura-peer', expected_base=BASE, expected_head=HEAD,
                               changed_files=['src/paging.py'], required_checks=['tests'], policy_known=True,
                               expected_requirements=EXPECTED_REQUIREMENTS)

    def each_copy(self, check):
        for name, module in COPIES.items():
            with self.subTest(copy=name):
                check(module)

    def test_relief_is_rejected_for_an_unknown_origin(self):
        def check(module):
            value = peer(finding(security_boundary=False, origin='unknown', non_blocking=relief()))
            with self.assertRaisesRegex(module.InvalidRecord, self.RELAXES):
                self.evaluate(module, value)
        self.each_copy(check)

    def test_relief_is_rejected_for_a_carried_route(self):
        def check(module):
            value = peer(finding(security_boundary=False, route='carried', non_blocking=relief()))
            with self.assertRaisesRegex(module.InvalidRecord, self.RELAXES):
                self.evaluate(module, value)
        self.each_copy(check)

    def test_relieved_finding_does_not_hide_an_open_boundary_finding(self):
        def check(module):
            value = peer(finding(security_boundary=False, non_blocking=relief()),
                         finding(id='F2', security_boundary=True), claimed_verdict='REQUEST_CHANGES')
            result = self.evaluate(module, value)
            self.assertEqual('REQUEST_CHANGES', result['verdict'])
            self.assertEqual(['finding:F2'], result['blockers'])
        self.each_copy(check)

    def test_security_boundary_key_with_an_invisible_character_does_not_count(self):
        def check(module):
            value = peer(finding(non_blocking=relief()))
            value['findings'][0]['security_boundary\u200b'] = False
            with self.assertRaisesRegex(module.InvalidRecord, 'needs security_boundary false'):
                self.evaluate(module, value)
        self.each_copy(check)

    def test_cli_rejects_a_duplicate_security_boundary_key(self):
        text = json.dumps(peer(finding(security_boundary=False)))
        marker = '"security_boundary": false'
        self.assertEqual(1, text.count(marker))
        duplicated = text.replace(marker, marker + ', ' + marker)
        for name, script in (('code-review-expert2', SCRIPT), ('pr-review2', PEER_SCRIPT)):
            with self.subTest(copy=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                artifact, changed = root / 'review.json', root / 'changed.json'
                artifact.write_text(duplicated)
                changed.write_text(json.dumps(['src/paging.py']))
                args = [sys.executable, str(script), str(artifact), '--expected-profile', 'aura-peer',
                        '--expected-base', BASE, '--expected-head', HEAD, '--changed-files', str(changed),
                        '--require-check', 'tests', '--policy-known', *inventory_args(root)]
                result = subprocess.run(args, capture_output=True, text=True)
                self.assertEqual(2, result.returncode, result.stdout + result.stderr)
                self.assertIn('duplicate JSON key', json.loads(result.stdout)['errors'])

    def test_relief_is_rejected_with_every_declared_blocking_reason(self):
        def check(module):
            for reason in ('unmet_requirement', 'introduced_gate_failure', 'aspirational_doc', 'missing_issue'):
                with self.subTest(reason=reason):
                    value = peer(finding(security_boundary=False, non_blocking=relief(),
                                         blocking_reasons=[reason]))
                    with self.assertRaisesRegex(module.InvalidRecord, self.RELAXES):
                        self.evaluate(module, value)
        self.each_copy(check)


class EvidenceFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.ctx = {'base': BASE, 'head': HEAD, 'patch_digest': None, 'previous': None,
                    'stages': {'mutation': 'optional', 'visual': 'not_applicable'},
                    'comparisons': {}, 'follow_ups': {}}
        self.rec = peer(schema_version=3, round=1, stages={
            'mutation': {'status': 'skipped', 'reason': 'no pinned runner', 'scope': 'paging',
                         'evidence': ['manifest:tools']},
            'visual': {'status': 'not_applicable', 'reason': 'pure library', 'scope': 'paging',
                       'evidence': ['diff:paging']}})
        self.change = finding(anchors=[{'path': 'src/paging.py', 'line': 2, 'quote': 'return 0'}])
        self.required = ['tests']

    def write(self, name, value):
        path = self.folder / name
        path.write_text(json.dumps(value))
        return str(path)

    def run_cli(self, code, message=None, *, context=True, script=PEER_SCRIPT, extra=()):
        args = [sys.executable, '-I', str(script), self.write('review.json', self.rec),
                '--expected-profile', self.rec['profile'], '--expected-base', BASE, '--expected-head', HEAD,
                '--changed-files', self.write('changed.json', ['src/paging.py']), '--policy-known',
                '--expected-requirements', self.write('requirements.json', EXPECTED_REQUIREMENTS)]
        args.extend(extra)
        if context:
            args.extend(['--review-context', self.write('context.json', self.ctx)])
        if self.rec.get('scope') == 'issue-bound':
            args.extend(['--expected-scope', 'issue-bound',
                         '--frozen-requirements', self.write('frozen.json', EXPECTED_REQUIREMENTS)])
        for check in self.required:
            args.extend(['--require-check', check])
        result = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(code, result.returncode, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(code != 2, data['valid'])
        if message:
            self.assertIn(message, ' '.join(data['errors'] + data.get('incomplete_reasons', [])))
        return data


class ReviewEvidenceTests(EvidenceFixture):
    def run_cli(self, *args, archive=True, **options):
        extra = ['--min-schema', str(self.rec['schema_version'])] if archive else []
        return super().run_cli(*args, extra=extra, **options)

    def note(self, kind='new_surface'):
        self.rec.update(scope='issue-bound', findings=[self.change])
        self.change.update(non_blocking=outside(), security_boundary=False)
        self.ctx['comparisons']['F1'] = {'kind': kind, 'input': 'page=2', 'before': 'unsupported',
                                         'after': '0', 'impact': 'extra mode', 'evidence': ['trace:offset']}

    def prior(self, family=None, number=2):
        self.ctx['previous'] = {'head': PRIOR, 'round': number, 'findings': {'F0': family}}
        self.rec.update(round=number + 1, rereview={'previous_head': PRIOR, 'prior_finding_ids': ['F0']})
        old = dict(self.change, id='F0', status='fixed-and-verified')
        if family:
            old.update({'class': family, 'instances': old['anchors']})
        self.rec['findings'].append(old)

    def test_current_in_both_packages_and_legacy_opt_in(self):
        for script in (PEER_SCRIPT, SCRIPT):
            self.assertEqual(1, self.run_cli(0, script=script)['round'])
            self.run_cli(2, 'review context', context=False, script=script)
        self.rec = peer()
        self.run_cli(2, 'minimum schema 5', context=False, archive=False)

    def test_stale_check_with_current_subject(self):
        self.rec['checks'][0]['head'] = PRIOR
        self.run_cli(2, 'stale check head')

    def test_context_must_match_patch_digest_even_at_the_same_head(self):
        self.run_cli(0)
        self.ctx['patch_digest'] = 'd' * 64
        self.run_cli(2, 'missing or stale review context')

    def test_schema_two_rejects_each_schema_three_field_without_context(self):
        self.rec = current()
        self.run_cli(0, context=False)
        for field in ('stages', 'round', 'design'):
            with self.subTest(field=field):
                self.rec = current(**{field: None})
                self.run_cli(2, 'review context requires schema 3', context=False)

    def test_executed_stages_must_name_the_tool(self):
        stage = self.rec['stages']['mutation']
        for status in ('passed', 'failed', 'partial'):
            with self.subTest(status=status):
                stage.update(status=status, tool='mutmut', reason='targeted run')
                self.run_cli(0)
                del stage['tool']
                self.run_cli(2, 'mutation stage tool')

    def test_unchanged_comparison_requires_matching_observations(self):
        self.note('unchanged')
        row = self.ctx['comparisons']['F1']
        row['after'] = row['before']
        self.run_cli(0)
        row['after'] = '0'
        self.run_cli(2, 'inconsistent unchanged comparison')

    def test_follow_up_must_be_an_issue_url_even_when_also_disclosed(self):
        self.change.update(status='deferred-with-rationale', security_boundary=False,
                           non_blocking=relief('follow_up'))
        self.rec['findings'].append(self.change)
        url = 'https://github.com/example/project/issues/23'
        for suffix, code in (('', 0), ('/../../pulls/9', 2)):
            with self.subTest(suffix=suffix):
                self.change['non_blocking']['issue'] = url + suffix
                self.ctx['follow_ups']['F1'] = url + suffix
                self.run_cli(code, 'author-disclosed issue URL' if code else None)

    def test_class_instances_must_identify_distinct_locations(self):
        self.note()
        first = self.change['anchors'][0]
        second = dict(first, line=3, quote='return 1')
        self.change.update({'class': 'paging.offset', 'instances': [first, second]})
        self.run_cli(0)
        self.change['instances'][1] = dict(first)
        self.run_cli(2, 'duplicate class instance')

    def test_base_finding_cannot_claim_a_removed_line(self):
        self.change['origin'] = 'base'
        self.rec['findings'].append(self.change)
        self.run_cli(0)
        self.change['removed'] = dict(self.change['anchors'][0], quote='return page * size')
        self.run_cli(2, 'removed line needs an active change finding')

    def test_mixed_known_and_unknown_criterion(self):
        self.note()
        self.change['non_blocking']['requirements'].append('R404')
        self.run_cli(2, 'each related requirement')

    def test_new_contract_claim_cannot_create_blocker(self):
        self.rec['requirements'].append(dict(self.rec['requirements'][0], id='R2', state='unmet'))
        self.rec['claimed_verdict'] = 'REQUEST_CHANGES'
        self.run_cli(2, 'unexpected acceptance criterion')

    def test_scope_exception_needs_independent_comparison(self):
        self.note()
        self.run_cli(0)
        row = self.ctx['comparisons']['F1']
        row.update(kind='regression', before='10', impact='page one repeated')
        self.run_cli(2, 'regression')
        self.change['non_blocking'] = relief()
        self.run_cli(2, 'regression')
        self.change.pop('non_blocking')
        self.rec.update(claimed_verdict='REQUEST_CHANGES')
        self.run_cli(1)
        self.change['non_blocking'] = outside()
        row.update(kind='unknown')
        self.rec.update(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        self.run_cli(1, 'unresolved comparison')
        self.ctx['comparisons'].clear()
        self.run_cli(2, 'comparison')

    def test_intent_and_documented_refusal_require_authority(self):
        self.note()
        row = self.ctx['comparisons']['F1']
        for kind in ('intended', 'documented_refusal'):
            row.update(kind=kind)
            self.run_cli(2, 'authority')
            row['authority'] = 'issue:321#refusal'
            self.run_cli(0)
            del row['authority']

    def test_aspirational_doc_outside_frozen_contract(self):
        self.note()
        self.change.update(defect=False, reachable=False, blocking_reasons=['aspirational_doc'])
        self.run_cli(0)
        self.change.pop('non_blocking')
        self.rec.update(claimed_verdict='REQUEST_CHANGES')
        self.run_cli(2, 'aspirational_doc')

    def test_previous_id_cannot_vanish_or_be_relabelled(self):
        self.prior('paging.offset')
        self.run_cli(0)
        self.ctx['previous']['head'] = BASE
        self.run_cli(2, 'previous head')
        self.ctx['previous']['head'] = PRIOR
        self.rec['findings'][0]['class'] = 'other.rule'
        self.run_cli(2, 'prior class')
        self.rec['findings'].clear()
        self.rec['rereview']['prior_finding_ids'].clear()
        self.run_cli(2, 'prior finding inventory')
        del self.rec['rereview']
        self.rec['round'] = 1
        self.run_cli(2, 'previous')

    def test_round_three_active_class_even_when_relaxed(self):
        self.note()
        self.prior('paging.offset')
        self.change.update({'class': 'paging.offset', 'instances': self.change['anchors'],
                            'present_at_previous_head': 'no'})
        self.run_cli(2, 'design')
        self.rec['design'] = {'paging.offset': {'ids': ['F0', 'F1'], 'cause': 'parallel parsing',
                                               'alternative': 'one parser', 'tradeoff': 'shared dependency'}}
        self.assertEqual(['paging.offset'], self.run_cli(0)['recurring_classes'])
        self.rec['design']['paging.offset']['ids'] = ['F1']
        self.run_cli(2, 'design')
        self.rec['round'] = 2
        self.run_cli(2, 'round')

    def test_different_families_and_closed_findings_do_not_trigger_design(self):
        self.note()
        self.prior('paging.offset')
        self.change.update({'class': 'paging.limit', 'instances': self.change['anchors'],
                            'present_at_previous_head': 'no'})
        self.assertEqual([], self.run_cli(0)['recurring_classes'])
        self.rec['design'] = {'paging.offset': {}}
        self.run_cli(2, 'design')

    def test_fix_and_follow_up_identity(self):
        self.prior(number=1)
        self.change.update(security_boundary=False, non_blocking=relief('fix_surface'),
                           present_at_previous_head='no')
        self.rec['findings'].append(self.change)
        self.change['non_blocking']['prior_id'] = 'F99'
        self.run_cli(2, 'prior_id')
        self.change['non_blocking']['prior_id'] = 'F0'
        self.run_cli(0)
        self.change.update(status='deferred-with-rationale', non_blocking=relief('follow_up'))
        url = 'https://github.com/example/project/issues/23'
        self.change['non_blocking']['issue'] = url
        self.run_cli(2, 'follow-up')
        self.ctx['follow_ups']['F1'] = url
        self.run_cli(0)
        self.change['non_blocking']['issue'] = 'later'
        self.ctx['follow_ups']['F1'] = 'later'
        self.run_cli(2, 'follow-up')

    def test_stages_require_explicit_scope_and_matching_gate(self):
        self.ctx['head'] = PRIOR
        self.run_cli(2, 'review context')
        self.ctx['head'] = HEAD
        for name in ('mutation', 'visual'):
            saved = self.rec['stages'].pop(name)
            self.run_cli(2, 'stages')
            self.rec['stages'][name] = saved
        self.rec['stages']['visual']['status'] = 'passed'
        self.run_cli(2, 'visual')
        self.ctx['stages']['visual'] = 'required'
        self.required.append('visual')
        self.rec['stages']['visual'].update(status='partial', tool='Playwright', reason='runner unavailable')
        self.rec.update(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        self.run_cli(1, 'missing required check')
        self.rec['checks'].append(dict(self.rec['checks'][0], id='visual'))
        self.run_cli(2, 'visual')
        self.rec['stages']['visual']['status'] = 'passed'
        self.rec.update(claimed_verdict='APPROVE', claimed_run_status='complete')
        self.run_cli(0)

    def test_omitted_regression_cannot_be_hidden_by_removing_relief(self):
        self.note('regression')
        self.rec['findings'].clear()
        self.run_cli(2, 'comparison without active finding')

    def test_round_cap_respects_churn_and_blockers_independently_of_design(self):
        self.prior()
        self.assertFalse(self.run_cli(0)['requires_reassessment'])
        self.ctx['another_cycle'] = True
        self.assertTrue(self.run_cli(0)['requires_reassessment'])
        self.ctx['another_cycle'] = False
        self.rec['findings'][0]['status'] = 'open'
        self.rec['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertTrue(self.run_cli(1)['requires_reassessment'])

    def test_current_stage_policy_cannot_be_silently_weakened(self):
        self.ctx['stages']['mutation'] = 'required'
        self.run_cli(2, 'mutation stage policy')
        self.required.append('mutation')
        self.rec.update(claimed_verdict='NEEDS_REVIEW', claimed_run_status='incomplete')
        self.run_cli(1, 'missing required check: mutation')
        self.rec['checks'].append(dict(self.rec['checks'][0], id='mutation', status='unavailable',
                                       cause='environment'))
        self.run_cli(1, 'unresolved check: mutation')

    def test_general_and_self_stages_and_unavailable_history(self):
        for profile in ('general', 'aura-self'):
            self.rec.update(profile=profile, round=None)
            self.ctx['previous'] = 'unknown'
            self.run_cli(0)
            self.rec['round'] = 1
            self.run_cli(2, 'round')


class PolicyTests(EvidenceFixture):
    def setUp(self):
        super().setUp()
        self.rec.update(schema_version=5, reviewer=reviewer())
        del self.rec['claimed_run_status']
        self.ctx.update(boundary_changed=False, test_changes=[])
        self.approval = dict(owner='maintainer', when='2026-12-16T18:00:00Z', head=HEAD, patch_digest=None)
        self.specialist = dict(model_family='gpt', head=HEAD, patch_digest=None)
        self.args = dict(expected_profile='aura-peer', expected_base=BASE, expected_head=HEAD,
                         changed_files=['src/paging.py'], policy_known=True, required_checks=['tests'],
                         expected_requirements=EXPECTED_REQUIREMENTS, review_context=self.ctx,
                         expected_skill_version='2.7.0', expected_skill_fingerprint='e' * 64,
                         expected_model_family='claude')

    def evaluate(self, **options):
        return PEER_MODULE.evaluate(self.rec, **(self.args | options))

    def delta(self):
        self.rec.update(round=2, rereview=delta_record()['rereview'])
        self.rec['coverage'].update(mode='delta', **DELTA)
        self.rec['rereview']['prior_finding_ids'] = ['F0']
        self.rec['findings'] = [finding(id='F0', status='fixed-and-verified')]
        self.ctx['previous'] = dict(head=PRIOR, round=1, findings={'F0': None}, comparison='valid')
        self.previous = dict(valid=True, subject=dict(base=BASE, head=PRIOR, patch_digest=None),
                             schema_version=5, round=1, blockers=['finding:F0'], last_full_round=1,
                             verdict='REQUEST_CHANGES', run_status=dict(reasons=[]),
                             history_recovery=dict(open=False, missing=[]))
        self.args['previous_result'] = self.previous
        self.args.update(expected_previous_head=PRIOR, expected_previous_model_family='claude', **DELTA)

    def test_recovery_result_carries_blocker_into_full_and_delta(self):
        self.rec.update(round=None, missing_history='Prior report lost', findings=[self.change])
        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = PRIOR
        self.ctx.update(previous='unknown', history_approval=dict(self.approval, head=PRIOR))
        incomplete = self.evaluate(expected_head=PRIOR, policy_known=False)
        self.assertIsNone(incomplete['last_full_round'])
        recovered = self.evaluate(expected_head=PRIOR)
        self.assertEqual('REQUEST_CHANGES', recovered['verdict'])
        self.assertEqual(['finding:F1'], recovered['blockers'])
        with self.subTest(case='complete recovery'):
            self.assertEqual((1, 1), (recovered['round'], recovered['last_full_round']))

        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = HEAD
        self.rec['findings'] = []
        self.ctx['history_approval'] = self.approval
        trusted = ['--expected-skill-version', '2.7.0', '--expected-skill-fingerprint', 'e' * 64,
                   '--expected-model-family', 'claude', '--previous-result', self.write('prior.json', recovered)]
        self.run_cli(2, 'unexpected previous result', extra=trusted)

        del self.ctx['history_approval'], self.rec['missing_history']
        self.ctx['previous'] = dict(head=PRIOR, round=1, findings={'F1': None}, comparison='valid')
        self.rec.update(round=2, rereview=delta_record(prior_finding_ids=['F1'])['rereview'])
        trusted.extend(['--expected-previous-head', PRIOR, '--expected-previous-model-family', 'claude'])
        self.run_cli(2, 'prior finding missing', extra=trusted)
        for mode in ('full', 'delta'):
            with self.subTest(mode=mode):
                if mode == 'delta':
                    self.rec['coverage'].update(mode=mode, **DELTA)
                    trusted.extend(['--baseline-head', PRIOR, '--delta-files',
                                    self.write('delta.json', DELTA['delta_files'])])
                self.rec['findings'] = [dict(self.change, defect=False)]
                result = self.run_cli(1, extra=trusted)
                self.assertFalse(result['ready'])
                self.assertEqual(['finding:F1'], result['blockers'])
                self.rec['findings'] = [dict(self.change, status='fixed-and-verified')]
                result = self.run_cli(0, extra=trusted)
                self.assertTrue(result['ready'])
                self.assertEqual(2 if mode == 'full' else 1, result['last_full_round'])

    def test_incomplete_recovery_requires_current_disclosure_and_approval(self):
        self.rec.update(round=None, missing_history='Prior report lost')
        self.ctx['previous'] = 'unknown'
        missing_owner = self.evaluate()
        del self.rec['missing_history']
        self.ctx['history_approval'] = self.approval
        missing_disclosure = self.evaluate()
        del self.ctx['history_approval']
        missing_both = self.evaluate()

        self.rec.update(round=2, rereview=dict(previous_head=HEAD, prior_finding_ids=[]))
        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = PRIOR
        self.ctx['previous'] = dict(head=HEAD, round=1, findings={})
        self.args.update(expected_head=PRIOR, expected_previous_head=HEAD)
        for prior in (missing_owner, missing_disclosure, missing_both):
            with self.subTest(causes=prior['run_status']['causes']):
                result = self.evaluate(previous_result=prior)
                self.assertFalse(result['ready'])
                self.assertEqual(['missing_history_disclosure', 'missing_owner_approval'],
                                 result['run_status']['causes'])
                self.assertIsNone(result['last_full_round'])

        self.rec.update(round=3, rereview=dict(previous_head=PRIOR, prior_finding_ids=[]))
        self.ctx.update(previous=dict(head=PRIOR, round=2, findings={}), history_approval=self.approval)
        self.args.update(expected_previous_head=PRIOR, previous_result=result)
        self.assertFalse(self.evaluate()['ready'])
        self.rec['missing_history'] = 'Prior report lost'
        self.assertEqual(['missing_owner_approval'], self.evaluate()['run_status']['causes'])
        self.ctx['history_approval'] = dict(self.approval, head=PRIOR)
        self.assertTrue(self.evaluate()['ready'])

    def test_lost_history_needs_full_scope(self):
        self.rec.update(round=None, scope='issue-bound', missing_history='Report lost')
        self.ctx.update(previous='unknown', history_approval=self.approval)
        result = self.evaluate(expected_scope='issue-bound', frozen_requirements=EXPECTED_REQUIREMENTS)
        self.assertFalse(result['ready'])

    def test_limited_recovery_carries_into_both_scopes(self):
        self.rec.update(round=None, scope='issue-bound', missing_history='Report lost')
        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = PRIOR
        self.ctx.update(previous='unknown', history_approval=dict(self.approval, head=PRIOR))
        limited = dict(expected_scope='issue-bound', frozen_requirements=EXPECTED_REQUIREMENTS)
        prior = self.evaluate(expected_head=PRIOR, **limited)
        self.assertFalse(prior['ready'])
        self.assertEqual(['unknown'], prior['run_status']['causes'])

        self.rec.update(round=2, rereview=delta_record()['rereview'])
        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = HEAD
        del self.rec['missing_history'], self.ctx['history_approval']
        self.ctx['previous'] = dict(head=PRIOR, round=1, findings={}, comparison='valid')
        self.args.update(previous_result=prior, expected_previous_head=PRIOR)
        for scope in ('issue-bound', 'full'):
            with self.subTest(scope=scope):
                self.rec['scope'] = scope
                result = self.evaluate(**(limited if scope == 'issue-bound' else {}))
                self.assertFalse(result['ready'])
                missing = ['disclosure', 'owner_approval']
                if scope == 'issue-bound':
                    missing.append('full_scope')
                self.assertEqual(dict(open=True, missing=missing), result.get('history_recovery'))

        self.assertEqual(dict(open=True, missing=['full_scope']), prior.get('history_recovery'))
        self.rec['missing_history'] = 'Report lost'
        self.ctx['history_approval'] = self.approval
        resolved = self.evaluate()
        self.assertTrue(resolved['ready'])
        self.assertEqual(dict(open=False, missing=[]), resolved['history_recovery'])
        self.rec['coverage'].update(mode='delta', **DELTA)
        delta = self.evaluate(expected_previous_model_family='claude', **DELTA)
        self.assertFalse(delta['ready'])
        self.assertEqual(dict(open=True, missing=['full_scope']), delta['history_recovery'])

    def test_interrupted_recovery_cannot_authorize_issue_bound_review(self):
        followup = copy.deepcopy(self.rec)
        self.rec.update(round=None, missing_history='Earlier report lost')
        self.rec['subject']['head'] = self.ctx['head'] = self.rec['checks'][0]['head'] = PRIOR
        self.ctx.update(previous='unknown', history_approval=dict(self.approval, head=PRIOR))
        complete = self.evaluate(expected_head=PRIOR)
        self.rec['stopped'] = dict(cause='quota', evidence=['quota exhausted'])
        stopped = self.evaluate(expected_head=PRIOR)
        self.rec['stopped'] = None
        scoped(self.rec)
        limited = self.evaluate(expected_head=PRIOR, changed_files=TWO_FILES)

        self.rec = followup
        self.rec.update(round=2, scope='issue-bound', rereview=delta_record()['rereview'])
        self.ctx.update(head=HEAD, previous=dict(head=PRIOR, round=1, findings={}))
        del self.ctx['history_approval']
        self.args.update(expected_previous_head=PRIOR, expected_scope='issue-bound',
                         frozen_requirements=EXPECTED_REQUIREMENTS)
        self.assertTrue(self.evaluate(previous_result=complete)['ready'])
        for cause, prior in (('quota', stopped), ('scope_limit', limited)):
            with self.subTest(cause=cause):
                self.assertEqual([cause], prior['run_status']['causes'])
                result = self.evaluate(previous_result=prior)
                self.assertFalse(result['ready'])
                self.assertTrue(result['history_recovery']['open'])
                self.assertEqual(dict(open=True, missing=['full_pass']), prior['history_recovery'])

    def test_bound_recovery_stays_open_until_a_complete_full_pass(self):
        self.rec['checks'][0].update(status='pending', cause='pending')
        self.assertFalse(self.evaluate()['history_recovery']['open'])
        self.rec.update(round=None, missing_history='Earlier report lost')
        self.ctx.update(previous='unknown', history_approval=self.approval)
        prior = self.evaluate()
        self.rec.update(round=2, rereview=dict(previous_head=HEAD, prior_finding_ids=[]))
        self.ctx['previous'] = dict(head=HEAD, round=1, findings={})
        self.args.update(expected_previous_head=HEAD, previous_result=prior)
        self.assertEqual(dict(open=True, missing=['full_pass']), self.evaluate()['history_recovery'])
        self.rec['checks'][0].update(status='passed')
        del self.rec['checks'][0]['cause']
        result = self.evaluate()
        self.assertTrue(result['ready'])
        self.assertEqual(dict(open=False, missing=[]), result['history_recovery'])

    def test_previous_recovery_state_required(self):
        self.delta()
        self.previous.pop('history_recovery', None)
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'history_recovery'):
            self.evaluate()
        for state in (None, {}, dict(open=True, missing=[]), dict(open=False, missing=['full_scope']),
                      dict(open=0, missing=[]), dict(open=True, missing='disclosure')):
            with self.subTest(state=state), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'history_recovery'):
                self.evaluate(previous_result=self.previous | dict(history_recovery=state))

    def test_invalid_delta_does_not_start_recovery(self):
        self.delta()
        self.ctx['previous']['comparison'] = 'invalid'
        invalid = self.evaluate()
        self.assertEqual('NEEDS_REVIEW', invalid['verdict'])
        self.assertEqual('history', invalid['run_status']['reasons'][0]['ref'])
        as_full_pass(self.rec)
        self.rec.update(round=3, rereview=dict(previous_head=HEAD, prior_finding_ids=['F0']))
        self.ctx['previous'] = dict(head=HEAD, round=2, findings={'F0': None})
        result = self.evaluate(expected_previous_head=HEAD, previous_result=invalid, baseline_head=None,
                               delta_files=None, expected_previous_model_family=None)
        self.assertTrue(result['ready'])
        self.assertEqual(dict(open=False, missing=[]), invalid.get('history_recovery'))

    def test_previous_result_cannot_lose_its_only_blocker(self):
        self.delta()
        self.previous.update(verdict='REQUEST_CHANGES', blockers=[])
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'previous result'):
            self.evaluate()

    def test_older_result_full_fallback(self):
        self.delta()
        self.previous.update(schema_version=3, verdict='REQUEST_CHANGES', self_disqualifying=['F0'], blockers=[])
        del self.previous['last_full_round']
        self.assertEqual('NEEDS_REVIEW', self.evaluate()['verdict'])
        as_full_pass(self.rec)
        self.assertTrue(self.evaluate(baseline_head=None, delta_files=None)['ready'])
        self.rec['findings'][0].update(status='open', defect=False)
        result = self.evaluate(baseline_head=None, delta_files=None)
        self.assertEqual(['finding:F0'], result['blockers'])

    def test_lost_history_approval(self):
        self.rec.update(round=None, missing_history='Previous report lost')
        self.ctx.update(previous='unknown', history_approval=self.approval)
        self.assertTrue(self.evaluate()['ready'])
        for disclosure in (' ', 'unknown'):
            self.rec['missing_history'] = disclosure
            self.assertIn('missing_history_disclosure', self.evaluate()['run_status']['causes'])

    def test_lost_history_requires_owner(self):
        self.rec.update(round=None, missing_history='Previous report lost', history_approval=self.approval)
        self.ctx['previous'] = 'unknown'
        for change in (None, dict(head=PRIOR), dict(owner=''), dict(owner='unknown'),
                       dict(when='yesterday'), dict(patch_digest='f' * 64)):
            with self.subTest(change=change):
                self.ctx['history_approval'] = None if change is None else self.approval | change
                result = self.evaluate()
                self.assertFalse(result['ready'])
                self.assertIn('missing_owner_approval', result['run_status']['causes'])

    def test_unknown_delta_invalid_even_with_approval(self):
        self.delta()
        self.ctx.update(previous='unknown', history_approval=self.approval)
        self.rec.update(round=None, missing_history='Lost')
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'previous review unavailable'):
            self.evaluate(previous_result=None)

    def test_resolution_for_current_revision(self):
        resolution = dict(head=HEAD, patch_digest=None, evidence=['review thread resolved'])
        for verdict in ('NEEDS_REVIEW', 'REQUEST_CHANGES'):
            self.rec.update(claimed_verdict=verdict, disagreement_resolution=resolution)
            for change in (None, dict(head=PRIOR), dict(patch_digest='f' * 64),
                           dict(evidence=[]), dict(evidence=['unknown']), {}):
                with self.subTest(verdict=verdict, change=change):
                    self.ctx['disagreement_resolution'] = None if change is None else resolution | change
                    result = self.evaluate()
                    self.assertEqual('APPROVE', result['verdict'])
                    self.assertEqual(change == {}, result['ready'])
                    self.assertEqual('resolved' if change == {} else 'unresolved', result.get('disagreement'))
        self.rec['findings'].append(self.change)
        self.rec.update(claimed_verdict='APPROVE')
        result = self.evaluate()
        self.assertFalse(result['ready'])
        self.assertEqual('REQUEST_CHANGES', result['verdict'])
        self.assertIsNone(result['disagreement'])

    def test_stricter_than_incomplete(self):
        self.ctx.update(boundary_changed=True)
        self.rec.update(claimed_verdict='REQUEST_CHANGES')
        result = self.evaluate()
        self.assertEqual('NEEDS_REVIEW', result['verdict'])
        self.assertEqual('unresolved', result.get('disagreement'))
        self.ctx['disagreement_resolution'] = dict(head=HEAD, patch_digest=None, evidence=['resolved'])
        result = self.evaluate()
        self.assertEqual('resolved', result['disagreement'])
        self.assertEqual('NEEDS_REVIEW', result['verdict'])
        self.assertFalse(result['ready'])

    def test_specialist_provenance(self):
        self.ctx['boundary_changed'] = True
        self.rec['checks'].append(dict(self.rec['checks'][0], id='security-diff', independent=True,
                                       patch_digest=None))
        for change in (None, dict(head=PRIOR), dict(patch_digest='d' * 64), dict(model_family='unknown'),
                       dict(model_family='claude'), {}):
            with self.subTest(change=change):
                self.ctx['specialist'] = None if change is None else self.specialist | change
                result = self.evaluate()
                self.assertEqual(change == {}, result['ready'])
                self.assertEqual([] if change == {} else ['missing_specialist'], result['run_status']['causes'])

    def test_superseded_blockers(self):
        self.delta()
        closure = dict(authority='owner', evidence=['approved retirement'])
        for ref in ('requirement:removed', 'check:old'):
            self.previous['blockers'] = [ref]
            self.ctx['superseded'] = {ref: closure}
            with self.subTest(ref=ref):
                self.assertTrue(self.evaluate()['ready'])
            for change in (dict(authority=''), dict(authority='unknown'), dict(evidence=[]),
                           dict(evidence=['unknown'])):
                self.ctx['superseded'][ref] = closure | change
                with self.subTest(ref=ref, change=change), self.assertRaisesRegex(PEER_MODULE.InvalidRecord,
                                                                                'superseded'):
                    self.evaluate()

    def test_supersession_cannot_waive_current_work(self):
        self.delta()
        for ref in ('finding:F0', 'check:tests', 'requirement:R1', 'missing-issue-reference'):
            self.previous['blockers'] = [ref]
            self.ctx['superseded'] = {ref: dict(authority='owner', evidence=['note'])}
            with self.subTest(ref=ref), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'superseded'):
                self.evaluate()

    def test_previous_result_required(self):
        self.delta()
        for change in (None, dict(valid=False), dict(round=2), dict(subject=dict(head=BASE, base=BASE))):
            with self.subTest(change=change), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'previous result'):
                self.evaluate(previous_result=None if change is None else self.previous | change)

    def test_cli_previous_result(self):
        trusted = ['--expected-skill-version', '2.7.0', '--expected-skill-fingerprint', 'e' * 64,
                   '--expected-model-family', 'claude']
        self.rec['findings'] = [dict(self.change, id='F0')]
        prior = self.run_cli(1, extra=trusted)
        self.delta()
        as_full_pass(self.rec)
        self.ctx['previous']['head'] = self.rec['rereview']['previous_head'] = HEAD
        trusted.extend(['--expected-previous-head', HEAD, '--previous-result', self.write('prior.json', prior)])
        self.assertTrue(self.run_cli(0, extra=trusted)['ready'])
        self.rec['findings'][0].update(status='open', defect=False)
        self.assertEqual(['finding:F0'], self.run_cli(1, extra=trusted)['blockers'])
        self.ctx['previous']['blockers'] = []
        self.run_cli(2, 'previous result', extra=trusted)

    def test_prior_output_binding(self):
        self.delta()
        self.rec['findings'][0].update(status='open', defect=False)
        for change in (dict(blockers=[]), dict(last_full_round=None)):
            with self.subTest(change=change), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'previous result'):
                self.evaluate(review_context=self.ctx | dict(previous=self.ctx['previous'] | change))

    def test_archive_four_disagreement(self):
        self.rec.update(schema_version=4, claimed_verdict='REQUEST_CHANGES')
        result = self.evaluate(min_schema=4)
        self.assertEqual('APPROVE', result['verdict'])
        self.assertFalse(result['ready'])
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'minimum schema 5'):
            self.evaluate()

    def test_unknown_resolution_kind(self):
        self.ctx['test_changes'] = [dict(id='T', justified=False, outcome='unknown', evidence=['trace'],
                                         resolution=dict(kind='waived', evidence=['note']))]
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'test resolution'):
            self.evaluate()

    def test_delta_without_full_round(self):
        self.delta()
        self.previous['last_full_round'] = None
        self.assertEqual('NEEDS_REVIEW', self.evaluate()['difference']['verdict'])

    def test_missing_prior_requirement(self):
        self.delta()
        self.previous['blockers'] = ['requirement:removed']
        self.assertEqual(['requirement:removed'], self.evaluate()['blockers'])

    def test_quota_outside_delta(self):
        self.delta()
        scoped(self.rec)
        gap = self.rec['verification_gaps'][0]
        gap['cause'] = 'quota'
        del gap['authority']
        self.assertEqual('NEEDS_REVIEW', self.evaluate(changed_files=TWO_FILES)['difference']['verdict'])

    def test_complete_delta_preserves_round(self):
        self.delta()
        self.assertEqual(1, self.evaluate()['last_full_round'])
        self.assertTrue(self.evaluate()['ready'])

    def test_other_skill(self):
        self.rec['skill'] = identity(name='code-review-expert2')
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'trusted skill'):
            self.evaluate()

    def test_missing_trusted_previous_head(self):
        self.delta()
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'trusted previous head'):
            self.evaluate(expected_previous_head=None)

    def test_missing_trusted_previous_family(self):
        self.delta()
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'trusted previous model family'):
            self.evaluate(expected_previous_model_family=None)

    def test_pending_specialist(self):
        self.ctx.update(boundary_changed=True, specialist=self.specialist)
        self.rec['checks'].append(dict(self.rec['checks'][0], id='security-diff', independent=True,
                                       patch_digest=None, status='pending', cause='quota'))
        self.assertEqual(['missing_specialist'], self.evaluate()['run_status']['causes'])

    def test_self_findings_carried(self):
        self.rec.update(profile='aura-self', findings=[dict(self.change, origin='base', defect=False)])
        self.assertEqual(['finding:F1'], self.evaluate(expected_profile='aura-self')['blockers'])

    def test_regression_with_resolution(self):
        self.rec['findings'].append(self.change)
        self.ctx['test_changes'] = [dict(id='T', justified=False, outcome='regression', finding='F1',
                                         evidence=['red'], resolution=dict(kind='equivalent_test', evidence=['new']))]
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'regression needs'):
            self.evaluate()

    def test_issue_bound_decisions(self):
        self.rec['scope'] = 'issue-bound'
        result = self.evaluate(expected_scope='issue-bound', frozen_requirements=EXPECTED_REQUIREMENTS)
        for name in ('difference', 'full_assurance'):
            self.assertEqual('issue-bound', result[name].get('scope'))

    def test_full_round_range(self):
        self.delta()
        for last in (0, 2, True):
            self.previous['last_full_round'] = last
            with self.subTest(last=last), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'last full round'):
                self.evaluate()

    def test_unknown_prior_blocker(self):
        self.delta()
        self.previous['blockers'] = ['other:F0']
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'unknown prior blocker'):
            self.evaluate()

    def test_fix_needs_comparison_even_in_full_scope(self):
        self.delta()
        self.change.update(security_boundary=False, present_at_previous_head='no',
                           non_blocking=dict(relief('fix_surface'), prior_id='F0'))
        self.rec['findings'].append(self.change)
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'missing comparison'):
            self.evaluate()
        row = dict(kind='new_surface', input='page 1', before='unsupported', after='offset 10',
                   impact='first ten skipped', evidence=['trace'])
        self.ctx['comparisons']['F1'] = row
        self.assertTrue(self.evaluate()['ready'])
        row.update(kind='regression', before='offset 0')
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'regression cannot be relaxed'):
            self.evaluate()
        del self.change['non_blocking']
        self.assertEqual(['finding:F1'], self.evaluate()['blockers'])

    def test_boundary_needs_current_independent_result(self):
        self.ctx.update(boundary_changed=True, specialist=self.specialist)
        check = dict(self.rec['checks'][0], id='security-diff', independent=True, patch_digest=None)
        for changes in (None, {'independent': False}, {'head': PRIOR}, {'patch_digest': 'a' * 64},
                        {'status': 'unavailable', 'cause': 'missing_specialist'}):
            with self.subTest(changes=changes):
                self.rec['checks'][1:] = [] if changes is None else [check | changes]
                result = self.evaluate()
                self.assertEqual('NEEDS_REVIEW', result['verdict'])
                self.assertEqual(['missing_specialist'], result['run_status']['causes'])
        self.rec['checks'][1:] = [check]
        self.assertTrue(self.evaluate()['ready'])
        self.rec['checks'].pop()
        self.ctx['boundary_changed'] = False
        self.assertTrue(self.evaluate()['ready'])

    def test_test_inventory_gaps_and_verified_resolutions(self):
        row = dict(id='T', justified=True, outcome='passed', evidence=['old assertion ran'])
        self.ctx['test_changes'] = [row]
        self.assertEqual('APPROVE', self.evaluate()['verdict'])
        for justified, outcome in ((False, 'passed'), (True, 'inconclusive'), (True, 'unknown')):
            with self.subTest(outcome=outcome):
                row.update(justified=justified, outcome=outcome)
                self.assertEqual('NEEDS_REVIEW', self.evaluate()['verdict'])
                for resolution in ('equivalent_test', 'changed_criterion'):
                    row['resolution'] = dict(kind=resolution, evidence=['verified:replacement'])
                    self.assertTrue(self.evaluate()['ready'])
                    row['resolution']['evidence'] = []
                    with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'resolution evidence'):
                        self.evaluate()
                    del row['resolution']

    def test_confirmed_regression_and_other_gaps_preserve_priority(self):
        self.ctx.update(boundary_changed=True, test_changes=[
            dict(id='T', justified=False, outcome='regression', finding='F1', evidence=['old assertion red']),
            dict(id='U', justified=False, outcome='inconclusive', evidence=['setup failed'])])
        self.rec['findings'].append(self.change)
        result = self.evaluate()
        self.assertEqual('REQUEST_CHANGES', result['verdict'])
        self.assertEqual(['missing_specialist', 'other'], result['run_status']['causes'])
        self.assertEqual('APPROVE', result['reviewer_verdict'])
        self.rec['findings'].clear()
        with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'regression needs'):
            self.evaluate()

    def test_bound_local_and_reviewer_disagreement(self):
        self.rec.update(profile='general', skill=identity(name='code-review-expert2'),
                        claimed_verdict='APPROVE')
        self.args.update(expected_profile='general')
        for key in ('expected_skill_version', 'expected_skill_fingerprint', 'expected_model_family'):
            with self.subTest(key=key), self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'identity'):
                self.evaluate(**{key: None})
        self.rec['claimed_verdict'] = 'REQUEST_CHANGES'
        result = self.evaluate()
        self.assertEqual('REQUEST_CHANGES', result['reviewer_verdict'])
        self.assertEqual('APPROVE', result['difference']['verdict'])
        self.assertFalse(result['ready'])
        for key in ('difference', 'full_assurance', 'ready', 'history_recovery'):
            self.rec[key] = 'APPROVE'
            with self.assertRaisesRegex(PEER_MODULE.InvalidRecord, 'computed'):
                self.evaluate()
            del self.rec[key]

    def test_delta_excludes_only_authorized_non_delta_coverage(self):
        self.delta()
        scoped(self.rec)
        self.args.update(changed_files=TWO_FILES)
        self.assertFalse(self.evaluate()['ready'])
        self.rec['claimed_verdict'] = 'APPROVE'
        result = self.evaluate()
        self.assertEqual('APPROVE', result['verdict'])
        self.assertTrue(result['ready'])
        self.assertEqual(1, result['last_full_round'])
        for name, base, verdict, files in (
                ('full_assurance', BASE, 'NEEDS_REVIEW', TWO_FILES),
                ('difference', PRIOR, 'APPROVE', DELTA['delta_files'])):
            self.assertEqual((base, HEAD, '2.7.0', 'full', sorted(files), verdict),
                             tuple(result[name][k] for k in ('base', 'head', 'version', 'scope', 'files', 'verdict')))
        self.rec['coverage']['delta_files'] = TWO_FILES
        self.assertFalse(self.evaluate(delta_files=TWO_FILES)['ready'])

    def test_delta_comparison_and_prior_blocker_closure(self):
        self.delta()
        for changes in ({'comparison': 'invalid'}, {'comparison': 'unknown'}):
            with self.subTest(changes=changes):
                history = self.ctx['previous'] | changes
                result = self.evaluate(review_context=self.ctx | {'previous': history})
                self.assertEqual('NEEDS_REVIEW', result['verdict'])
        self.previous['subject']['base'] = PRIOR
        self.assertEqual('NEEDS_REVIEW', self.evaluate()['verdict'])
        self.previous['subject']['base'] = BASE
        self.rec['findings'][0].update(status='open', defect=False)
        self.assertEqual('REQUEST_CHANGES', self.evaluate()['verdict'])
        self.rec['findings'][0].update(status='rejected-with-evidence')
        self.assertTrue(self.evaluate()['ready'])
        self.previous['blockers'] = ['check:lost']
        self.assertFalse(self.evaluate()['ready'])
        self.previous['blockers'] = ['check:tests', 'requirement:R1']
        self.assertTrue(self.evaluate()['ready'])

    def test_security_failure_still_blocks_without_independent_confirmation(self):
        self.ctx.update(boundary_changed=True, specialist=self.specialist)
        self.rec['checks'].append(dict(self.rec['checks'][0], id='security-diff', status='failed',
                                       attribution='introduced', independent=False, patch_digest=None))
        result = self.evaluate()
        self.assertEqual(['check:security-diff'], result['blockers'])
        self.assertEqual(['missing_specialist'], result['run_status']['causes'])
        self.rec['checks'][1]['independent'] = True
        self.assertEqual([], self.evaluate()['run_status']['causes'])

    def test_narrow_approval_cannot_relax_an_open_blocker(self):
        self.delta()
        scoped(self.rec)
        self.rec['claimed_verdict'] = 'APPROVE'
        self.args.update(changed_files=TWO_FILES)
        self.rec['findings'][0].update(status='open', non_blocking=relief(), security_boundary=False)
        result = self.evaluate()
        self.assertEqual([], result['non_blocking']['immaterial'])
        for name in ('difference', 'full_assurance'):
            self.assertEqual('REQUEST_CHANGES', result[name]['verdict'])
        self.assertFalse(result['ready'])
        self.rec['findings'][0].update(status='fixed-and-verified')
        self.assertTrue(self.evaluate()['ready'])
        self.rec['checks'][0].update(status='unavailable', cause='scope_limit', authority='brief')
        self.assertFalse(self.evaluate()['ready'])

    def test_local_cli_binds_patch_and_returns_difference_status(self):
        self.rec.update(profile='general', skill=identity(name='code-review-expert2'))
        digest = 'd' * 64
        self.rec['subject']['patch_digest'] = self.ctx['patch_digest'] = digest
        trusted = ['--expected-skill-version', '2.7.0', '--expected-skill-fingerprint', 'e' * 64,
                   '--expected-model-family', 'claude']
        self.assertFalse(self.run_cli(2, 'dirty-input digest', script=SCRIPT, extra=trusted)['ready'])
        trusted.extend(['--expected-patch-digest', digest])
        self.assertTrue(self.run_cli(0, script=SCRIPT, extra=trusted)['ready'])
        self.rec['claimed_verdict'] = 'REQUEST_CHANGES'
        self.assertFalse(self.run_cli(1, script=SCRIPT, extra=trusted)['ready'])
        self.ctx['disagreement_resolution'] = dict(head=HEAD, patch_digest=digest, evidence=['thread'])
        self.assertTrue(self.run_cli(0, script=SCRIPT, extra=trusted)['ready'])
        self.ctx['boundary_changed'] = True
        self.assertFalse(self.run_cli(1, script=SCRIPT, extra=trusted)['ready'])

    def test_first_pass_and_unknown_history(self):
        self.assertEqual(1, self.evaluate()['last_full_round'])
        self.assertTrue(self.evaluate()['ready'])
        self.ctx['previous'] = 'unknown'
        self.rec['round'] = None
        self.assertFalse(self.evaluate()['ready'])
        self.assertIsNone(PEER_MODULE.evaluate(dict(self.rec, schema_version=4), min_schema=4, **self.args)['round'])


if __name__ == '__main__':
    unittest.main()
