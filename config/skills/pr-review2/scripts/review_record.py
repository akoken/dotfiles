#!/usr/bin/env python3
"""Validate review evidence accounting; never execute commands or authenticate evidence."""

import argparse
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import sys

MAX_BYTES = 5 * 1024 * 1024
SHA = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})\Z')
DIGEST = re.compile(r'[0-9a-f]{64}\Z')
VERSION = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+\Z')
PACKAGE_PARTS = ('SKILL.md', 'references', 'scripts')
PRESENCE = ('yes', 'no', 'unknown')
SCHEMAS = (1, 2, 3, 4, 5)
VERDICTS = ('APPROVE', 'NEEDS_REVIEW', 'REQUEST_CHANGES')
UNKNOWN = 'unknown'
RUN_STATES = ('complete', 'incomplete')
# Why a run lacks full-PR assurance. scope_limit is the only deliberate, approved cause.
CAUSES = ('platform_refusal', 'quota', 'tool_failure', 'environment', 'missing_specialist',
          'pending', 'scope_limit', 'other', UNKNOWN)
UNKNOWN_SKILL = {'name': UNKNOWN, 'version': UNKNOWN, 'fingerprint': UNKNOWN}
UNKNOWN_REVIEWER = {'host': UNKNOWN, 'model_family': UNKNOWN}
# A lowercase vendor family label such as claude or gpt, not a model version or size.
MODEL_FAMILY = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*\Z')
# Labels that stand for a missing family rather than naming one. Two of them never match:
# a record carrying one reads as identity unknown, exactly like an absent reviewer.
PLACEHOLDER_FAMILIES = ('unknown', 'none', 'null', 'unset', 'unspecified', 'missing', 'na', 'n-a',
                        'tbd', 'other')
# How the baseline's reviewer identity compares with this run's. Missing data is unknown,
# never same. A delta may reuse the baseline only when the model family is known and the
# same; a differing or unknown skill identity then needs disclosure in record and report.
BASELINE_STATES = ('same', 'skill_differs', 'skill_unknown', 'model_family_differs',
                   'model_family_unknown')
DISCLOSED_DELTA = ('skill_differs', 'skill_unknown')
DELTA_STATES = ('same',) + DISCLOSED_DELTA
CONTROL = re.compile(r'[\x00-\x1f\x7f]')
ANCHOR_KEYS = {'path', 'line', 'quote', 'commit'}
LINE_BREAK = re.compile(r'[\n\r]')
# Why an aura-peer Minor that the introduced-defect branch would block does not block:
# no ordinary trigger or concrete consequence, a contrived bypass of a convenience guard,
# churn on a later round's fix surface, or an author-opened follow-up issue the PR discloses.
NON_BLOCKING_BASES = ('immaterial', 'guard_bypass', 'fix_surface', 'follow_up')
NON_BLOCKING_KEYS = {'basis', 'evidence'}
# Opt-in aura-peer review scope. Absent reads full, the default decision pipeline. Under
# issue-bound scope a verified finding outside the linked issue's frozen acceptance criteria,
# regressions against main and named security properties is a note (basis out_of_scope),
# which may also cover a Critical finding and a PR-body claim that exceeds the criteria.
SCOPES = ('full', 'issue-bound')
ISSUE_BOUND = 'issue-bound'
OUT_OF_SCOPE = 'out_of_scope'
OUT_OF_SCOPE_KEYS = NON_BLOCKING_KEYS | {'requirements'}
OUT_OF_SCOPE_REASONS = {'contradicted_claim'}


class InvalidRecord(ValueError):
    """An evidence artifact cannot support a decision."""


def require(condition, message):
    if not condition:
        raise InvalidRecord(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def references(value, label, required=True):
    require(isinstance(value, list) and all(text(item) for item in value), label)
    require(not required or bool(value), label)


def anchors(value, label, required=True):
    """Check anchor shape only: a nonempty string or a {path, quote, line, commit} object."""
    require(isinstance(value, list) and (not required or bool(value)), label)
    for item in value:
        if not isinstance(item, dict):
            require(text(item), label)
            continue
        require('path' in item and set(item) <= ANCHOR_KEYS, label + ': anchor keys')
        paths([item['path']], label + ': anchor path')
        # A line number alone cannot be checked against the head; it only picks among quote matches.
        require('line' not in item or ('quote' in item and type(item['line']) is int
                                       and item['line'] >= 1), label + ': anchor line')
        # A quote is one line of the reviewed head, so it cannot contain a line break.
        require('quote' not in item or (text(item['quote']) and not LINE_BREAK.search(item['quote'])),
                label + ': anchor quote')
        # commit binds a quote to the revision it was verified at, such as an earlier round's head.
        require('commit' not in item or ('quote' in item and isinstance(item['commit'], str)
                                         and SHA.fullmatch(item['commit'])), label + ': anchor commit')


def object_list(record, key):
    items = record[key]
    require(isinstance(items, list) and all(isinstance(item, dict) for item in items), key)
    identifiers = [item['id'] for item in items]
    require(all(text(item) for item in identifiers) and len(set(identifiers)) == len(items), key)
    return items


def paths(value, label):
    require(isinstance(value, list) and all(text(item) for item in value), label)
    require(len(value) == len(set(value)), label)
    for item in value:
        path = PurePosixPath(item)
        require(not path.is_absolute() and '..' not in path.parts and '\\' not in item
                and path.as_posix() == item and item != '.', label)
    return set(value)


def boolean(value, label):
    require(type(value) is bool, label)
    return value


def validate_timing(timing):
    """Validate observational timing without deriving a verdict from speed."""
    require(isinstance(timing, dict), 'timing object')
    fields = ('elapsed_seconds', 'active_review_seconds', 'verification_seconds', 'ci_wait_seconds')
    for field in fields:
        require(field in timing, 'missing timing field: ' + field)
        value = timing[field]
        require(value is None or (type(value) in (int, float) and value >= 0
                and (type(value) is int or math.isfinite(value))), 'timing seconds: ' + field)
    references(timing['evidence'], 'timing evidence')
    elapsed = timing['elapsed_seconds']
    for field in fields[1:]:
        value = timing[field]
        require(elapsed is None or value is None or value <= elapsed,
                'timing category exceeds elapsed: ' + field)


def skill_fingerprint(directory):
    """Hash a skill package: sorted '<sha256>  <path>' lines of SKILL.md, references/, scripts/."""
    require(isinstance(directory, (str, Path)) and str(directory).strip(), 'skill directory')
    root = Path(directory)
    require((root / 'SKILL.md').is_file(), 'skill directory lacks SKILL.md')
    files = []
    for part in PACKAGE_PARTS:
        top = root / part
        require(not top.is_symlink(), 'symlink in skill package: ' + part)
        candidates = [top] if top.is_file() else sorted(top.rglob('*')) if top.is_dir() else []
        for path in candidates:
            relative = path.relative_to(root)
            if '__pycache__' in relative.parts or path.name == '.DS_Store':
                continue
            require(not path.is_symlink(), 'symlink in skill package: ' + relative.as_posix())
            # One record per line: a separator inside a path could forge or hide records.
            require(not CONTROL.search(relative.as_posix()),
                    'control character in skill package path: ' + repr(relative.as_posix()))
            if path.is_file():
                files.append(relative.as_posix())
    lines = b''.join(hashlib.sha256((root / name).read_bytes()).hexdigest().encode() + b'  '
                     + os.fsencode(name) + b'\n' for name in sorted(files, key=os.fsencode))
    return hashlib.sha256(lines).hexdigest()


def validate_skill(skill, expected_version, expected_fingerprint, label='skill'):
    """Check a self-reported skill identity; absent identity reads unknown."""
    if skill is None:
        require(expected_version is None and expected_fingerprint is None,
                label + ' identity absent; expected identity cannot be confirmed')
        return None
    require(isinstance(skill, dict) and text(skill['name']), label + ' name')
    require(isinstance(skill['version'], str) and VERSION.fullmatch(skill['version']),
            label + ' version')
    require(isinstance(skill['fingerprint'], str) and DIGEST.fullmatch(skill['fingerprint']),
            label + ' fingerprint')
    require(expected_version is None or skill['version'] == expected_version,
            label + ' version differs from expected')
    require(expected_fingerprint is None or skill['fingerprint'] == expected_fingerprint,
            label + ' fingerprint differs from expected')
    return {key: skill[key] for key in ('name', 'version', 'fingerprint')}


def validate_reviewer(reviewer, expected_family, label):
    """Check a self-reported reviewer host and model family; absent identity reads unknown."""
    if reviewer is None:
        require(expected_family is None,
                label + ' identity absent; expected model family cannot be confirmed')
        return None
    require(isinstance(reviewer, dict) and text(reviewer['host']), label + ' host')
    require(isinstance(reviewer['model_family'], str)
            and MODEL_FAMILY.fullmatch(reviewer['model_family']), label + ' model family')
    if reviewer['model_family'] in PLACEHOLDER_FAMILIES:
        return validate_reviewer(None, expected_family, label)
    require(expected_family is None or reviewer['model_family'] == expected_family,
            label + ' model family differs from expected')
    return {key: reviewer[key] for key in ('host', 'model_family')}


def baseline_identity(skill, reviewer, previous_skill, previous_reviewer):
    """Compare the previous review's reviewer identity with this run's; unknown is never same."""
    if reviewer is None or previous_reviewer is None:
        return 'model_family_unknown'
    if reviewer['model_family'] != previous_reviewer['model_family']:
        return 'model_family_differs'
    if skill is None or previous_skill is None:
        return 'skill_unknown'
    return 'same' if skill['fingerprint'] == previous_skill['fingerprint'] else 'skill_differs'


def run_status(reasons, current, claimed, stopped):
    """Compute run completeness from the explained incompleteness sources, never from a claim."""
    state = 'incomplete' if reasons else 'complete'
    if not reasons or all(item['cause'] == 'scope_limit' for item in reasons):
        approved = 'complete'
    else:
        # A legacy record cannot show which gaps an approved scope excluded.
        approved = 'incomplete' if current else UNKNOWN
    return {'state': state, 'claimed': claimed if claimed is not None else UNKNOWN,
            'approved_scope_status': approved,
            'causes': sorted({item['cause'] for item in reasons}),
            'authorities': sorted({item['authority'] for item in reasons if item['authority']}),
            'stopped': stopped, 'reasons': sorted(reasons, key=lambda item: item['ref'])}


def invalid_run_status(error):
    """An unusable record never reads as a complete run."""
    reason = {'ref': 'record', 'cause': UNKNOWN, 'authority': None, 'gap': None,
              'evidence': ['validator: ' + error]}
    return run_status([reason], False, None, UNKNOWN)


def removed_line(item):
    anchors([item], 'removed anchor')
    require(isinstance(item, dict) and set(item) == {'path', 'quote', 'line'}, 'removed line')


def class_instances(finding):
    items = finding['instances']
    anchors(items, 'finding class instances')
    require(all(isinstance(item, dict) and 'line' in item for item in items),
            'each class instance needs a path, quote and line')
    keys = {(item['path'], item['line'], item.get('commit')) for item in items}
    require(len(keys) == len(items), 'duplicate class instance')
    return items


def validate_context(record, context, prior_ids):
    require(isinstance(context, dict) and all(context[key] == record['subject'][key]
            for key in ('base', 'head', 'patch_digest')), 'missing or stale review context')
    for key in ('comparisons', 'follow_ups'):
        require(isinstance(context.get(key), dict), 'review context ' + key)
    previous = context['previous']
    rereview = record.get('rereview')
    number = record['round']
    require(number is None or type(number) is int, 'review round')
    if previous is None or previous == 'unknown':
        require(rereview is None, 'previous review unavailable')
        require(number == (1 if previous is None else None), 'review round')
        return {}
    require(isinstance(previous, dict) and rereview is not None
            and previous['head'] == rereview['previous_head'], 'previous head differs from review context')
    require(type(previous['round']) is int and previous['round'] >= 1
            and number == previous['round'] + 1, 'review round differs from history')
    prior = previous['findings']
    require(isinstance(prior, dict) and set(prior) == prior_ids
            and all(value is None or text(value) for value in prior.values()), 'prior finding inventory')
    for item in record['findings']:
        family = prior.get(item['id'])
        require(not family or item.get('class') == family, 'prior class changed or omitted')
    return prior


def validate_stages(record, context, checks, required):
    plan, stages = context['stages'], record['stages']
    require(isinstance(plan, dict) and isinstance(stages, dict)
            and set(stages) == set(plan) == {'mutation', 'visual'}, 'review stages')
    indexed = {check['id']: check for check in checks}
    for name, mode in plan.items():
        require(mode in ('required', 'optional', 'not_applicable')
                and (mode == 'required') == (name in required), name + ' stage policy')
        stage = stages[name]
        require(isinstance(stage, dict) and text(stage.get('scope')) and text(stage.get('reason')),
                name + ' scope and reason')
        references(stage['evidence'], name + ' evidence')
        status = stage['status']
        require(status in ('passed', 'failed', 'partial', 'skipped', 'not_applicable')
                and (mode == 'not_applicable') == (status == 'not_applicable'), name + ' stage status')
        if status in ('passed', 'failed', 'partial'):
            require(text(stage.get('tool')), name + ' stage tool')
        check = indexed.get(name)
        if check is None:
            require(mode != 'required' or status in ('skipped', 'partial'), name + ' missing gate')
        else:
            outcome = check['status']
            require(check['required'] == (mode == 'required') and
                    (status == outcome if outcome in ('passed', 'failed') else status in ('partial', 'skipped')),
                    name + ' stage differs from check')


def validate_design(record, prior):
    active = {}
    if (record['round'] or 0) >= 3:
        for item in record['findings']:
            if (item['route'] == 'finding' and item.get('class')
                    and item['status'] in ('open', 'deferred-with-rationale')):
                active.setdefault(item['class'], set()).add(item['id'])
    recurring = {name: ids | {key for key, value in prior.items() if value == name}
                 for name, ids in active.items() if name in prior.values()}
    proposals = record.get('design', {})
    require(isinstance(proposals, dict) and set(proposals) == set(recurring), 'recurring class design')
    for family, ids in recurring.items():
        entry = proposals[family]
        require(isinstance(entry, dict) and all(text(entry.get(k)) for k in ('cause', 'alternative', 'tradeoff')),
                'design cause, alternative and tradeoff')
        references(entry['ids'], 'design finding ids')
        require(set(entry['ids']) == ids and len(entry['ids']) == len(ids), 'design finding ids')
    return sorted(recurring)


def validate_comparison(context, identifier):
    row = context['comparisons'].get(identifier)
    require(isinstance(row, dict) and all(text(row.get(key)) for key in ('input', 'before', 'after', 'impact')),
            'missing comparison for ' + identifier)
    references(row['evidence'], 'comparison evidence')
    kind = row['kind']
    require(kind in ('unchanged', 'new_surface', 'intended', 'documented_refusal', 'unknown', 'regression'),
            'unknown comparison kind: ' + identifier)
    if kind == 'unchanged':
        require(row['before'] == row['after'], 'inconsistent unchanged comparison')
    if kind in ('intended', 'documented_refusal'):
        require(text(row.get('authority')), 'comparison needs authority')
    return row


def validate_relief(finding, context, prior_ids):
    relief = finding['non_blocking']
    basis = relief['basis']
    if basis == 'fix_surface':
        require(text(relief.get('prior_id')) and relief['prior_id'] in prior_ids,
                'fix_surface needs a known prior_id')
    if basis == 'follow_up':
        issue = relief.get('issue')
        require(text(issue) and re.fullmatch(r'https://github\.com/[\w.-]+/[\w.-]+/issues/[1-9][0-9]*', issue)
                and context['follow_ups'].get(finding['id']) == issue,
                'follow-up needs the author-disclosed issue URL')


def check_test_changes(context, blockers, incomplete):
    for row in object_list(context, 'test_changes'):
        references(row['evidence'], 'test change evidence')
        justified = boolean(row['justified'], 'test change justification')
        outcome = row['outcome']
        require(outcome in ('passed', 'intended', 'regression', 'inconclusive', UNKNOWN),
                'old assertion outcome')
        if outcome == 'regression':
            require(text(row.get('finding')) and 'finding:' + row['finding'] in blockers
                    and 'resolution' not in row, 'test regression needs a blocking finding')
        elif 'resolution' in row:
            resolution = row['resolution']
            require(resolution['kind'] in ('equivalent_test', 'changed_criterion'), 'test resolution')
            references(resolution['evidence'], 'test resolution evidence')
        elif not justified or outcome in ('inconclusive', UNKNOWN):
            incomplete('unresolved test change: ' + row['id'], 'tests:' + row['id'],
                       'other', None, row['evidence'])


def matches_revision(item, subject):
    return (isinstance(item, dict) and item.get('head') == subject['head']
            and 'patch_digest' in item and item['patch_digest'] == subject['patch_digest'])


def known_text(value):
    return text(value) and value.strip().lower() != UNKNOWN


def has_evidence(item):
    evidence = item.get('evidence')
    return isinstance(evidence, list) and bool(evidence) and all(known_text(ref) for ref in evidence)


def owner_approved(item, subject):
    if not (matches_revision(item, subject) and known_text(item.get('owner')) and text(item.get('when'))):
        return False
    try:
        return datetime.fromisoformat(item['when'].replace('Z', '+00:00')).tzinfo is not None
    except ValueError:
        return False


def bind_previous(previous, result):
    require(isinstance(result, dict) and result.get('valid') is True
            and result['subject']['head'] == previous['head']
            and type(result['round']) is int and result['round'] == previous['round']
            and result['schema_version'] in (3, 4, 5), 'missing or stale previous result')
    blockers = result['blockers']
    references(blockers, 'previous blockers', required=False)
    if result['schema_version'] == 3:
        blockers = sorted(set(blockers) | {'finding:' + key for key in result['self_disqualifying']})
        last = None
    else:
        last = result['last_full_round']
    require(result['verdict'] in VERDICTS and (result['verdict'] == 'REQUEST_CHANGES') == bool(blockers),
            'previous result verdict differs from blockers')
    fields = dict(blockers=blockers, last_full_round=last, base=result['subject']['base'])
    require(all(key not in previous or previous[key] == value for key, value in fields.items()),
            'history differs from previous result')
    recovery = False
    if result['schema_version'] == 5:
        state = result.get('history_recovery')
        require(isinstance(state, dict), 'missing previous history_recovery')
        missing = state.get('missing')
        references(missing, 'previous history_recovery missing', required=False)
        require(state.get('open') is bool(missing) and (not missing or last is None),
                'inconsistent previous history_recovery')
        recovery = state['open']
    return previous | fields, recovery


def check_recovery(record, context, incomplete):
    missing = []
    if not known_text(record.get('missing_history')):
        missing.append('disclosure')
        incomplete('missing history disclosure', 'history', 'missing_history_disclosure', None,
                   ['disclose the missing review history'])
    if not owner_approved(context.get('history_approval'), record['subject']):
        missing.append('owner_approval')
        incomplete('missing owner approval for this revision', 'history', 'missing_owner_approval', None,
                   ['record owner, timestamp, head and patch digest'])
    limited = record.get('scope', 'full') != 'full'
    if limited or record['coverage']['mode'] != 'full':
        missing.append('full_scope')
        if limited:
            incomplete('full scope required after lost history', 'history', UNKNOWN, None, ['limited scope'])
    return missing


def check_history(record, context, previous_result, blockers, passed_checks, criteria, incomplete,
                  checks, requirements):
    """Carry tool blockers across reclassification until their own evidence closes them."""
    previous = context['previous']
    current = record['schema_version'] == 5
    superseded = context.get('superseded', {}) if current else {}
    require(isinstance(superseded, dict), 'superseded blockers')
    if current and not isinstance(previous, dict):
        require(previous_result is None and not superseded, 'unexpected previous result or superseded blocker')
    if previous is None:
        return None, None
    if previous == UNKNOWN:
        if current:
            return None, check_recovery(record, context, incomplete)
        incomplete('unknown review history', 'history', UNKNOWN, None, ['prior review unavailable'])
        return None, None
    missing = None
    if current:
        previous, recovery = bind_previous(previous, previous_result)
        if recovery:
            missing = check_recovery(record, context, incomplete)
    last = previous['last_full_round']
    require(last is None or type(last) is int and 1 <= last <= previous['round'], 'last full round')
    if record['coverage']['mode'] == 'delta':
        require(previous['comparison'] in ('valid', 'invalid', UNKNOWN), 'delta comparison')
        if (last is None or previous['base'] != record['subject']['base']
                or previous['comparison'] != 'valid'):
            incomplete('invalid delta comparison', 'history', UNKNOWN, None,
                       ['full baseline, unchanged base and valid comparison required'])
    findings = {item['id']: item['status'] for item in record['findings']}
    references(previous['blockers'], 'previous blockers', required=False)
    require(superseded.keys() <= set(previous['blockers']), 'superseded unknown blocker')
    for ref in previous['blockers']:
        kind, _, key = ref.partition(':')
        if ref in superseded:
            entry = superseded[ref]
            require(text(key) and ((kind == 'check' and key not in checks)
                    or (kind == 'requirement' and key not in requirements))
                    and isinstance(entry, dict) and known_text(entry.get('authority')) and has_evidence(entry),
                    'invalid superseded blocker')
            continue
        if kind == 'finding':
            require(key in previous['findings'], 'prior blocker outside finding inventory')
            closed = findings[key] in ('fixed-and-verified', 'rejected-with-evidence')
        elif kind == 'check' and text(key):
            closed = key in passed_checks
        elif kind == 'requirement' and text(key):
            closed = criteria.get(key) == 'met'
        else:
            require(ref == 'missing-issue-reference', 'unknown prior blocker')
            closed = record['contract']['state'] == 'resolved'
        if not closed:
            blockers.add(ref)
    return last, missing


def decisions(record, result, last, delta, context):
    """Only excluded files outside a verified delta can be absent from difference coverage."""
    coverage = record['coverage']
    is_delta = coverage['mode'] == 'delta'
    status = result['run_status']
    full = result['verdict']
    if not is_delta and status['state'] == 'complete':
        last = result['round']
    files = {item['path'] for item in coverage['files']}
    subject = result['subject']
    common = dict(subject, version=result['skill']['version'], scope=record.get('scope', 'full'))
    result['full_assurance'] = dict(common, files=sorted(files), verdict=full)
    difference = full
    if is_delta and full == 'NEEDS_REVIEW' and status['causes'] == ['scope_limit']:
        allowed = set()
        for item in coverage['files']:
            if item['state'] == 'unreviewed' and item['path'] not in delta:
                allowed.update(('file:' + item['path'], 'gap:' + item['gap']))
        if all(reason['ref'] in allowed for reason in status['reasons']):
            difference = 'APPROVE'
    result['difference'] = dict(common, base=coverage['baseline_head'] if is_delta else subject['base'],
                                files=sorted(delta if is_delta else files), verdict=difference)
    reviewer = record['claimed_verdict']
    result.update(last_full_round=last, reviewer_verdict=reviewer, verdict=difference)
    if record['schema_version'] == 5:
        disagreement = None
        if VERDICTS.index(reviewer) > VERDICTS.index(difference):
            resolution = context.get('disagreement_resolution')
            resolved = matches_revision(resolution, subject) and has_evidence(resolution)
            disagreement = 'resolved' if resolved else 'unresolved'
        result.update(disagreement=disagreement, ready=difference == 'APPROVE' and disagreement != 'unresolved')


def evaluate(record, *, expected_profile, expected_base, expected_head, changed_files, required_checks=(),
             policy_known=False, expected_requirements=None, expected_patch_digest=None, baseline_head=None,
             delta_files=None, expected_skill_version=None, expected_skill_fingerprint=None,
             expected_previous_head=None, expected_model_family=None,
             expected_previous_skill_version=None, expected_previous_skill_fingerprint=None,
             expected_previous_model_family=None, expected_scope=None, frozen_requirements=None,
             min_schema=None, review_context=None, previous_result=None):
    """Return canonical verdict, run status and reasons, or reject malformed/inconsistent evidence."""
    try:
        require(isinstance(record, dict) and type(record['schema_version']) is int
                and record['schema_version'] in SCHEMAS, 'unsupported schema')
        # Schema 1 is the legacy shape: it carries no causes, so each reads as unknown.
        current = record['schema_version'] >= 2
        strict = record['schema_version'] >= 3
        bound = record['schema_version'] >= 4
        require(previous_result is None or record['schema_version'] == 5, 'previous result requires schema 5')
        require(strict or (review_context is None and not {'stages', 'round', 'design'} & record.keys()),
                'review context requires schema 3')
        if 'timing' in record:
            validate_timing(record['timing'])
        for value, pattern, label in (
                (expected_skill_version, VERSION, 'expected skill version'),
                (expected_skill_fingerprint, DIGEST, 'expected skill fingerprint'),
                (expected_model_family, MODEL_FAMILY, 'expected model family'),
                (expected_previous_skill_version, VERSION, 'expected previous skill version'),
                (expected_previous_skill_fingerprint, DIGEST, 'expected previous skill fingerprint'),
                (expected_previous_model_family, MODEL_FAMILY, 'expected previous model family')):
            require(value is None or (isinstance(value, str) and pattern.fullmatch(value)
                                      and value not in PLACEHOLDER_FAMILIES), label)
        require(expected_previous_head is None or (isinstance(expected_previous_head, str)
                and SHA.fullmatch(expected_previous_head)), 'expected previous head')
        skill = validate_skill(record.get('skill'), expected_skill_version, expected_skill_fingerprint)
        require(not current or skill is not None, 'schema 2 record needs skill identity')
        require(current or 'reviewer' not in record, 'schema 2 field in schema 1 record: reviewer')
        reviewer = validate_reviewer(record.get('reviewer'), expected_model_family, 'reviewer')
        profile = record['profile']
        require(expected_profile in ('general', 'aura-peer', 'aura-self')
                and profile == expected_profile, 'profile differs from trusted review mode')
        floor = SCHEMAS[-1] if min_schema is None else min_schema
        require(type(floor) is int and floor in SCHEMAS, 'minimum schema')
        require(record['schema_version'] >= floor, 'schema %d is below the minimum schema %d'
                % (record['schema_version'], floor))
        require(isinstance(expected_base, str) and SHA.fullmatch(expected_base)
                and isinstance(expected_head, str) and SHA.fullmatch(expected_head), 'expected revisions')
        if bound:
            computed = {'difference', 'full_assurance', 'ready', 'last_full_round'}
            if record['schema_version'] == 5:
                computed.add('history_recovery')
            require(not computed & record.keys(), 'computed decisions cannot be supplied')
            require(None not in (expected_skill_version, expected_skill_fingerprint, expected_model_family)
                    and skill['name'] == ('code-review-expert2' if profile == 'general' else 'pr-review2'),
                    'trusted skill and reviewer identity required')
        subject = record['subject']
        require(subject['base'] == expected_base and subject['head'] == expected_head,
                'stale base/head')
        require(expected_patch_digest is None or (isinstance(expected_patch_digest, str)
                and DIGEST.fullmatch(expected_patch_digest)), 'expected patch digest')
        require(subject['patch_digest'] == expected_patch_digest, 'stale dirty-input digest')
        require(expected_scope is None or (isinstance(expected_scope, str) and expected_scope in SCOPES),
                'expected scope')
        require(current or 'scope' not in record, 'schema 2 field in schema 1 record: scope')
        scope = record.get('scope', 'full')
        require(isinstance(scope, str) and scope in SCOPES, 'review scope')
        require(scope == (expected_scope or 'full'), 'review scope differs from trusted invocation')
        issue_bound = scope == ISSUE_BOUND
        require(not issue_bound or profile == 'aura-peer', 'issue-bound scope applies only to the aura-peer profile')
        blockers, gaps, explanations = set(), set(), []

        def schema2_field(holder, keys, label, needed):
            """Schema 2 fields appear exactly where needed; schema 1 never carries them."""
            present = any(key in holder for key in keys)
            require(not present or current, 'schema 2 field in schema 1 record: ' + label)
            require(not present or needed, 'field not applicable: ' + label)
            require(present or not (current and needed), 'missing ' + '/'.join(keys) + ': ' + label)
            return present

        def cause(holder, label, needed):
            if not schema2_field(holder, ('cause', 'authority'), label, needed):
                return UNKNOWN, None
            require('cause' in holder, 'authority without cause: ' + label)
            value, authority = holder['cause'], holder.get('authority')
            require(isinstance(value, str) and value in CAUSES, 'cause class: ' + label)
            require((value == 'scope_limit') == (authority is not None),
                    'authority is required with scope_limit and only there: ' + label)
            require(authority is None or text(authority), 'authority: ' + label)
            return value, authority

        def incomplete(reason, ref, value, authority, evidence, gap=None):
            gaps.add(reason)
            explanations.append({'ref': ref, 'cause': value, 'authority': authority,
                                 'evidence': list(evidence), 'gap': gap})

        explained = {}
        for gap in object_list(record, 'verification_gaps'):
            references(gap['evidence'], 'gap evidence')
            value, authority = cause(gap, 'gap ' + gap['id'], True)
            if boolean(gap['material'], 'gap material'):
                explained[gap['id']] = (value, authority, gap['evidence'])
                incomplete('material gap: ' + gap['id'], 'gap:' + gap['id'],
                           value, authority, gap['evidence'], gap['id'])

        def linked(holder, reason, ref, needed, evidence=(), key='gap'):
            """Attribute an incompleteness source to the material gap that explains it."""
            if not schema2_field(holder, (key,), ref, needed):
                if needed:
                    incomplete(reason, ref, UNKNOWN, None, evidence)
                return
            gap = holder[key]
            require(isinstance(gap, str) and gap in explained,
                    'gap link must name a material verification gap: ' + ref)
            incomplete(reason, ref, explained[gap][0], explained[gap][1], explained[gap][2], gap)

        if not boolean(policy_known, 'policy_known'):
            incomplete('required-check policy unresolved', 'policy', UNKNOWN, None,
                       ['validator: --policy-known not supplied'])
        contract = record['contract']
        require(contract['state'] in ('resolved', 'none', 'missing_reference', 'unavailable'), 'contract')
        references(contract['evidence'], 'contract evidence', contract['state'] != 'none')
        unresolved = False
        if profile == 'aura-peer' and contract['state'] in ('none', 'missing_reference'):
            blockers.add('missing-issue-reference')
        elif contract['state'] in ('unavailable', 'missing_reference') or (
                profile == 'aura-self' and contract['state'] != 'resolved'):
            unresolved = True
        linked(contract, 'contract unresolved', 'contract', unresolved, contract['evidence'])
        # Absent and an explicitly supplied empty inventory differ: only absence skips a match.
        expected_supplied = expected_requirements is not None
        if expected_requirements is None:
            if contract['state'] == 'resolved':
                incomplete('acceptance criteria inventory unresolved', 'requirements', UNKNOWN, None,
                           ['validator: --expected-requirements not supplied'])
            expected_requirements = {}
        require(isinstance(expected_requirements, dict)
                and all(text(key) and text(value) for key, value in expected_requirements.items()),
                'expected acceptance criteria must map IDs to criterion text')
        # Issue-bound scope is judged against the first completed round's inventory, so every
        # issue-bound record, round one included, needs it; round one passes its own inventory.
        require(not issue_bound or frozen_requirements is not None,
                'issue-bound scope needs the frozen first-round inventory (--frozen-requirements)')
        if frozen_requirements is not None:
            require(issue_bound, 'frozen requirements apply only to issue-bound scope')
            # An empty map is a verified-empty inventory, for example a contract verified to
            # have no explicit criteria or a missing issue reference that still blocks.
            require(isinstance(frozen_requirements, dict)
                    and all(text(key) and text(value) for key, value in frozen_requirements.items()),
                    'frozen requirements must map IDs to criterion text')
            require(not expected_supplied or expected_requirements == frozen_requirements,
                    'expected acceptance criteria differ from the frozen first-round inventory')

        coverage = record['coverage']
        require(coverage['mode'] in ('full', 'delta'), 'coverage mode')
        files = coverage['files']
        require(isinstance(files, list) and all(isinstance(item, dict) for item in files), 'coverage files')
        current_paths = paths([item['path'] for item in files], 'coverage paths')
        if not current_paths:
            incomplete('no changed files', 'changed-files', UNKNOWN, None,
                       ['validator: changed-file set is empty'])
        require(current_paths == paths(changed_files, 'expected changed paths'), 'changed-file mismatch')
        for key, link in (('dimensions_complete', 'dimensions_gap'), ('context_complete', 'context_gap')):
            linked(coverage, key, 'coverage:' + key, not boolean(coverage[key], key), key=link)
        delta = paths(coverage['delta_files'], 'record delta paths')
        if coverage['mode'] == 'delta':
            require(isinstance(baseline_head, str) and SHA.fullmatch(baseline_head)
                    and coverage['baseline_head'] == baseline_head, 'delta baseline identity')
            require(delta_files is not None and delta == paths(delta_files, 'expected delta paths'),
                    'delta path mismatch')
            require(delta <= current_paths, 'delta includes reverted/removed paths; perform a full review')
        else:
            require(not delta and coverage['baseline_head'] is None
                    and baseline_head is None and not delta_files, 'unexpected full-pass baseline')
        for item in files:
            state = item['state']
            require(state in ('reviewed', 'baseline', 'unreviewed'), 'coverage state')
            references(item['evidence'], 'coverage evidence', state != 'unreviewed')
            require(state != 'baseline' or (coverage['mode'] == 'delta' and item['path'] not in delta),
                    'delta change hidden by baseline')
            linked(item, 'unreviewed file', 'file:' + item['path'], state == 'unreviewed', item['evidence'])

        rereview, prior_ids = record.get('rereview'), set()
        if rereview is None:
            require(expected_previous_head is None, 'previous reviewed head expected but not recorded')
            require(expected_previous_skill_version is None and expected_previous_skill_fingerprint is None
                    and expected_previous_model_family is None,
                    'previous reviewer identity expected but not recorded')
            require(coverage['mode'] != 'delta', 'delta re-review must record the previously reviewed head')
        else:
            require(isinstance(rereview, dict) and isinstance(rereview['previous_head'], str)
                    and SHA.fullmatch(rereview['previous_head']), 'previous reviewed head')
            require(expected_previous_head is None or rereview['previous_head'] == expected_previous_head,
                    'previous reviewed head differs from expected')
            require(coverage['mode'] != 'delta' or rereview['previous_head'] == coverage['baseline_head'],
                    'previous reviewed head differs from delta baseline')
            prior = rereview['prior_finding_ids']
            require(isinstance(prior, list) and all(text(item) for item in prior)
                    and len(set(prior)) == len(prior), 'prior finding ids')
            prior_ids = set(prior)
            recorded = {item.get('id') for item in record['findings'] if isinstance(item, dict)}
            require(prior_ids <= recorded, 'prior finding missing from findings; record its current state')
            for key in ('previous_skill', 'previous_reviewer', 'baseline_identity'):
                require(current or key not in rereview, 'schema 2 field in schema 1 record: rereview.' + key)
            previous_skill = validate_skill(rereview.get('previous_skill'), expected_previous_skill_version,
                                            expected_previous_skill_fingerprint, 'previous skill')
            previous_reviewer = validate_reviewer(rereview.get('previous_reviewer'),
                                                  expected_previous_model_family, 'previous reviewer')
            identity = baseline_identity(skill, reviewer, previous_skill, previous_reviewer)
            is_delta = coverage['mode'] == 'delta'
            require(not is_delta or identity != 'model_family_differs',
                    'delta baseline came from a different reviewer model family; perform a full review')
            require(not is_delta or identity != 'model_family_unknown',
                    'delta baseline reviewer model family is unknown; perform a full review')
            claimed_identity = rereview.get('baseline_identity')
            require(claimed_identity is not None or not is_delta,
                    'delta re-review must state rereview.baseline_identity')
            require(claimed_identity is None or claimed_identity in BASELINE_STATES,
                    'baseline identity state')
            require(claimed_identity is None or claimed_identity == identity,
                    'claimed baseline identity inconsistent with recorded identities')
        prior = validate_context(record, review_context, prior_ids) if strict else {}
        if bound and rereview is not None:
            require(expected_previous_head is not None, 'trusted previous head required')
            require(coverage['mode'] != 'delta' or expected_previous_model_family is not None,
                    'trusted previous model family required for delta')
        presence = {value: [] for value in PRESENCE}

        required = list(required_checks)
        require(all(text(item) for item in required) and len(set(required)) == len(required),
                'required check identities')
        required = set(required)
        checks = object_list(record, 'checks')
        specialist = bound and boolean(review_context['boundary_changed'], 'boundary change')
        if specialist:
            required.add('security-diff')
        passed_checks = set()
        check_ids = {item['id'] for item in checks}
        for item in sorted(required - check_ids):
            missing = 'missing_specialist' if specialist and item == 'security-diff' else UNKNOWN
            incomplete('missing required check: ' + item, 'check:' + item, missing, None,
                       ['validator: required check absent from record'])
        for check in checks:
            is_required = boolean(check['required'], 'check required')
            require(check['id'] not in required or is_required, 'required check downgraded')
            require(check['status'] in ('passed', 'failed', 'pending', 'unavailable', 'skipped'), 'check status')
            require(check['attribution'] in ('introduced', 'pre_existing', 'unknown', 'not_applicable'),
                    'check attribution')
            references(check['evidence'], 'check evidence')
            introduced = check['status'] == 'failed' and check['attribution'] == 'introduced'
            if specialist and check['id'] == 'security-diff':
                matches = matches_revision(check, subject)
                independent = check.get('independent') is True
                if record['schema_version'] == 5:
                    source = review_context.get('specialist')
                    family = source.get('model_family') if isinstance(source, dict) else None
                    independent = (independent and matches_revision(source, subject) and text(family)
                                   and MODEL_FAMILY.fullmatch(family) and family not in PLACEHOLDER_FAMILIES
                                   and family != expected_model_family)
                if not matches or not independent or check['status'] not in ('passed', 'failed'):
                    incomplete('independent specialist result unavailable', 'check:security-diff',
                               'missing_specialist', None, check['evidence'])
                    if not (matches and introduced):
                        continue
            require(check['head'] == expected_head, 'stale check head')
            if check['status'] == 'passed':
                passed_checks.add(check['id'])
            open_gate = is_required and check['status'] != 'passed' and not introduced
            value, authority = cause(check, 'check ' + check['id'], open_gate)
            if is_required and introduced:
                blockers.add('check:' + check['id'])
            elif open_gate:
                incomplete('unresolved check: ' + check['id'], 'check:' + check['id'],
                           value, authority, check['evidence'])

        if strict:
            validate_stages(record, review_context, checks, required)
        criteria = object_list(record, 'requirements')
        criterion_states = {criterion['id']: criterion['state'] for criterion in criteria}
        if strict and expected_supplied:
            require(criterion_states.keys() <= expected_requirements.keys(), 'unexpected acceptance criterion')
        if frozen_requirements is not None:
            require({criterion['id']: criterion['text'] for criterion in criteria} == frozen_requirements,
                    'requirement IDs or text differ from the frozen first-round inventory')
        bases = NON_BLOCKING_BASES + ((OUT_OF_SCOPE,) if issue_bound else ())
        self_findings, relaxed = set(), {basis: [] for basis in bases}
        unresolved_boundaries, unresolved_origins, residuals, maintainer_decisions = [], [], [], {}
        reasons = {'introduced_defect', 'unmet_requirement', 'contradicted_claim', 'introduced_gate_failure'}
        if profile != 'general':
            reasons |= {'aspirational_doc', 'missing_issue'}
        for finding in object_list(record, 'findings'):
            require(finding['severity'] in ('Critical', 'Minor', 'Style'), 'finding severity')
            require(finding['route'] in ('finding', 'observation', 'carried'), 'finding route')
            require(finding['status'] in ('open', 'fixed-and-verified', 'rejected-with-evidence',
                                          'deferred-with-rationale'), 'finding state')
            require(boolean(finding['verified'], 'finding verified'), 'unverified finding')
            require(finding['origin'] in ('change', 'base', 'unknown'), 'finding origin')
            references(finding['evidence'], 'finding/state evidence')
            if rereview is not None and finding['id'] not in prior_ids:
                require(finding.get('present_at_previous_head') in PRESENCE,
                        'new re-review finding needs present_at_previous_head yes/no/unknown')
                presence[finding['present_at_previous_head']].append(finding['id'])
            else:
                require('present_at_previous_head' not in finding,
                        'present_at_previous_head applies only to new re-review findings')
            anchors(finding['anchors'], 'finding anchors', finding['route'] == 'finding')
            if 'class' in finding or 'instances' in finding:
                require(text(finding.get('class')), 'finding class')
                if strict:
                    class_instances(finding)
                else:
                    references(finding.get('instances'), 'finding class instances')
            declared = finding['blocking_reasons']
            require(isinstance(declared, list) and all(isinstance(item, str) for item in declared)
                    and len(set(declared)) == len(declared) and set(declared) <= reasons, 'blocking reasons')
            is_defect = boolean(finding['defect'], 'defect')
            is_reachable = boolean(finding['reachable'], 'reachable')
            introduced_defect = is_defect and is_reachable and finding['origin'] == 'change'
            require('introduced_defect' not in declared or introduced_defect,
                    'unsupported introduced-defect claim')
            active = finding['status'] in ('open', 'deferred-with-rationale')
            if 'removed' in finding:
                require(strict and active and finding['route'] == 'finding' and finding['origin'] == 'change'
                        and not set(declared) & {'unmet_requirement', 'contradicted_claim', 'missing_issue'},
                        'removed line needs an active change finding')
                removed_line(finding['removed'])
            if 'security_boundary' in finding:
                require(current, 'schema 2 field in schema 1 record: security_boundary')
                require(profile == 'aura-peer', 'security_boundary applies only to the aura-peer profile')
                boolean(finding['security_boundary'], 'security_boundary')
            non_blocking = 'non_blocking' in finding
            relaxed_reasons = set()
            if (strict and issue_bound and 'met' in criterion_states.values() and active
                    and set(declared) == {'aspirational_doc'} and not introduced_defect):
                require(non_blocking, 'aspirational_doc alone is a note in issue-bound scope')
            if non_blocking:
                # Only the aura-peer pipeline relaxes branch 1; self mode stays strict.
                require(current, 'schema 2 field in schema 1 record: non_blocking')
                require(profile == 'aura-peer', 'non_blocking applies only to the aura-peer profile')
                relief = finding['non_blocking']
                require(isinstance(relief, dict) and isinstance(relief.get('basis'), str), 'non_blocking')
                basis = relief['basis']
                require(basis in NON_BLOCKING_BASES + (OUT_OF_SCOPE,), 'non_blocking basis')
                keys = OUT_OF_SCOPE_KEYS if basis == OUT_OF_SCOPE else NON_BLOCKING_KEYS
                if strict:
                    validate_relief(finding, review_context, prior_ids)
                    keys = keys | {'fix_surface': {'prior_id'}, 'follow_up': {'issue'}}.get(basis, set())
                require(set(relief) == keys, 'non_blocking')
                references(relief['evidence'], 'non_blocking evidence')
                if basis == OUT_OF_SCOPE:
                    require(issue_bound, 'out_of_scope applies only under issue-bound scope')
                    require(finding['severity'] in ('Critical', 'Minor'),
                            'out_of_scope applies only to a Critical or Minor finding')
                    allowed = OUT_OF_SCOPE_REASONS | ({'aspirational_doc'} if strict else set())
                    require(finding['route'] == 'finding' and set(declared) <= allowed
                            and (introduced_defect or bool(declared)),
                            'out_of_scope relaxes only the introduced-defect branch or a claim beyond the criteria')
                    # A note sits beside a criterion that holds; a failed one is branch 2.
                    related = relief['requirements']
                    require(isinstance(related, list) and related and all(text(item) for item in related)
                            and len(set(related)) == len(related), 'out_of_scope requirements')
                    require(all(criterion_states.get(item) == 'met' for item in related),
                            'out_of_scope needs each related requirement to be a met requirement')
                    relaxed_reasons = set(declared)
                else:
                    require(finding['severity'] == 'Minor', 'non_blocking applies only to a Minor finding')
                    require(finding['route'] == 'finding' and introduced_defect and not declared,
                            'non_blocking relaxes only the introduced-defect branch of a finding')
                # A security or trust-boundary defect is never relaxed, so relief must deny one.
                require(finding.get('security_boundary') is False,
                        'non_blocking needs security_boundary false; a security or trust-boundary '
                        'defect is never relaxed')
                # Fix-surface churn needs an earlier finding whose fix the new one sits on.
                require(basis != 'fix_surface' or (rereview is not None and bool(prior_ids)
                                                   and finding['id'] not in prior_ids),
                        'fix_surface applies only to a new finding on a re-review with prior findings')
                require(basis != 'follow_up' or finding['status'] != 'open',
                        'follow_up needs the finding moved out of open')
                if active:
                    relaxed[basis].append(finding['id'])
            boundary_gap = 'boundary_gap' in finding
            if boundary_gap:
                # A proven defect whose boundary status is unknown is neither a proven blocker
                # nor relaxable: it rests on a material gap, so the review stays incomplete.
                require(current, 'schema 2 field in schema 1 record: boundary_gap')
                require(profile == 'aura-peer', 'boundary_gap applies only to the aura-peer profile')
                require(finding['severity'] == 'Minor', 'boundary_gap applies only to a Minor finding')
                require(active, 'boundary_gap applies only to an active finding')
                require(finding['route'] == 'finding' and introduced_defect and not declared,
                        'boundary_gap applies only to a change-introduced defect with no other blocking reason')
                require('security_boundary' not in finding and not non_blocking,
                        'boundary_gap excludes security_boundary and non_blocking')
                linked(finding, 'unresolved boundary: ' + finding['id'], 'finding:' + finding['id'],
                       True, finding['evidence'], key='boundary_gap')
                unresolved_boundaries.append(finding['id'])
            unresolved_origin = active and is_defect and is_reachable and finding['origin'] == UNKNOWN
            linked(finding, 'unresolved origin: ' + finding['id'], 'finding:' + finding['id'],
                   unresolved_origin, finding['evidence'], key='origin_gap')
            if unresolved_origin:
                unresolved_origins.append(finding['id'])
            residual = (active and finding['route'] == 'finding' and finding['origin'] == 'base'
                        and finding['severity'] in ('Critical', 'Minor'))
            if residual:
                residuals.append(finding['id'])
            decision_needed = residual and profile == 'aura-peer' and finding['severity'] == 'Critical'
            if schema2_field(finding, ('maintainer_decision',), 'finding:' + finding['id'], decision_needed):
                require(text(finding['maintainer_decision']), 'maintainer decision item: finding:' + finding['id'])
                maintainer_decisions[finding['id']] = finding['maintainer_decision']
            elif decision_needed:
                incomplete('residual without maintainer decision: ' + finding['id'], 'finding:' + finding['id'],
                           UNKNOWN, None, finding['evidence'])
            is_blocker = active and ((introduced_defect and not non_blocking and not boundary_gap)
                                     or bool(set(declared) - relaxed_reasons))
            require(not is_blocker or finding['route'] == 'finding', 'blocker hidden in routed observation')
            if is_blocker:
                blockers.add('finding:' + finding['id'])
            if active and finding['route'] == 'finding' and finding['severity'] in ('Critical', 'Minor'):
                self_findings.add(finding['id'])

        if strict:
            active_ids = {item['id'] for item in record['findings'] if item['route'] == 'finding'
                          and item['status'] in ('open', 'deferred-with-rationale')}
            comparisons = review_context['comparisons']
            require(comparisons.keys() <= active_ids, 'comparison without active finding')
            if bound:
                require(set(relaxed['fix_surface']) <= comparisons.keys(), 'missing comparison for fix_surface')
            if issue_bound and frozen_requirements:
                for ids in relaxed.values():
                    require(set(ids) <= comparisons.keys(), 'missing comparison for relaxed finding')
            for identifier in comparisons:
                comparison = validate_comparison(review_context, identifier)
                if comparison['kind'] == 'unknown':
                    incomplete('unresolved comparison: ' + identifier, 'comparison:' + identifier,
                               UNKNOWN, None, comparison['evidence'])
                if comparison['kind'] == 'regression':
                    require('finding:' + identifier in blockers, 'regression cannot be relaxed: ' + identifier)

        author_recorded = set()
        recorded_ids = {criterion['id'] for criterion in criteria}
        for criterion_id in sorted(expected_requirements.keys() - recorded_ids):
            incomplete('missing acceptance criterion: ' + criterion_id, 'requirement:' + criterion_id,
                       UNKNOWN, None, ['validator: expected acceptance criterion absent from record'])
        for criterion in criteria:
            require(text(criterion['text']), 'requirement text')
            criterion_id = criterion['id']
            require(criterion_id not in expected_requirements
                    or criterion['text'] == expected_requirements[criterion_id],
                    'acceptance criterion text differs from expected: ' + criterion_id)
            require(criterion['state'] in ('met', 'unmet', 'partial', 'unverified'), 'requirement state')
            references(criterion['implementation'], 'requirement implementation', criterion['state'] == 'met')
            references(criterion['verification'], 'requirement verification', criterion['state'] == 'met')
            basis = criterion.get('verification_basis')
            require(basis is None or basis in ('reviewer', 'ci', 'static', 'author-recorded'),
                    'requirement verification basis')
            if basis == 'author-recorded':
                require(criterion['state'] == 'met', 'author-recorded basis requires a met criterion')
                author_recorded.add(criterion['id'])
            if criterion['state'] in ('unmet', 'partial'):
                blockers.add('requirement:' + criterion['id'])
            linked(criterion, 'unverified requirement: ' + criterion['id'], 'requirement:' + criterion['id'],
                   criterion['state'] == 'unverified', criterion['verification'])

        if bound:
            if profile == 'aura-self':
                blockers.update('finding:' + key for key in self_findings)
            check_test_changes(review_context, blockers, incomplete)
            last, missing_recovery = check_history(
                record, review_context, previous_result, blockers, passed_checks, criterion_states,
                incomplete, required | check_ids, expected_requirements.keys() | recorded_ids)
            for basis, ids in relaxed.items():
                relaxed[basis] = [key for key in ids if 'finding:' + key not in blockers]

        stopped, claimed = UNKNOWN, record.get('claimed_run_status')
        if current or 'stopped' in record:
            require(current, 'schema 2 field in schema 1 record: stopped')
            require('stopped' in record, 'missing stopped')
            stopped = record['stopped']
            if stopped is not None:
                require(isinstance(stopped, dict), 'stopped')
                references(stopped['evidence'], 'stopped evidence')
                value, _ = cause(stopped, 'stopped', True)
                require(value != 'scope_limit', 'an approved scope limit is not a stopped run')
                stopped = {'cause': value, 'evidence': list(stopped['evidence'])}
                incomplete('run stopped', 'stopped', value, None, stopped['evidence'])
        # Presence, not value: an explicit null is still a schema 2 field.
        require(current or 'claimed_run_status' not in record,
                'schema 2 field in schema 1 record: claimed_run_status')
        require(claimed in RUN_STATES or not current or (bound and 'claimed_run_status' not in record),
                'claimed run status')
        status = run_status(explanations, current, claimed, stopped)
        require(claimed is None or claimed == status['state'],
                'claimed run status inconsistent with evidence')

        verdict = ('REQUEST_CHANGES' if blockers or (profile == 'aura-self' and self_findings)
                   else 'NEEDS_REVIEW' if gaps else 'APPROVE')
        if bound:
            require(record['claimed_verdict'] in VERDICTS,
                    'reviewer verdict')
        else:
            require(record['claimed_verdict'] == verdict, 'claimed verdict inconsistent with evidence')
        result = {'valid': True, 'verdict': verdict, 'blockers': sorted(blockers),
                  'self_disqualifying': sorted(self_findings) if profile == 'aura-self' else [],
                  'incomplete_reasons': sorted(gaps), 'errors': [],
                  'non_blocking': {basis: sorted(ids) for basis, ids in relaxed.items()},
                  'unresolved_boundaries': sorted(unresolved_boundaries),
                  'unresolved_origins': sorted(unresolved_origins), 'residuals': sorted(residuals),
                  'maintainer_decisions': maintainer_decisions,
                  'author_recorded_requirements': sorted(author_recorded),
                  'run_status': status, 'schema_version': record['schema_version'],
                  'subject': {key: subject[key] for key in ('base', 'head', 'patch_digest')}}
        if strict:
            recovery = record['schema_version'] == 5 and review_context['previous'] == UNKNOWN
            result['round'] = 1 if recovery else record['round']
            result['recurring_classes'] = validate_design(record, prior)
            result['stages'] = record['stages']
            another_cycle = boolean(review_context.get('another_cycle', False), 'another_cycle')
            result['requires_reassessment'] = ((record['round'] or 0) >= 3
                                               and (verdict == 'REQUEST_CHANGES' or another_cycle))
        if 'timing' in record:
            result['timing'] = record['timing']
        if 'scope' in record:
            result['scope'] = scope
        if issue_bound:
            result['requirements_frozen'] = frozen_requirements is not None
        result['skill'] = dict(skill or UNKNOWN_SKILL)
        result['skill_identity'] = (UNKNOWN if skill is None else 'verified'
                                    if expected_skill_version and expected_skill_fingerprint
                                    else 'self_reported')
        result['reviewer'] = dict(reviewer or UNKNOWN_REVIEWER)
        result['reviewer_identity'] = (UNKNOWN if reviewer is None else 'verified'
                                       if expected_model_family else 'self_reported')
        if rereview is not None:
            result['previous_head'] = rereview['previous_head']
            result['previous_head_verified'] = (expected_previous_head is not None
                                                or coverage['mode'] == 'delta')
            result['baseline_identity'] = {
                'state': identity, 'delta_allowed': identity in DELTA_STATES,
                'disclosure_required': coverage['mode'] == 'delta' and identity in DISCLOSED_DELTA,
                'previous_skill': dict(previous_skill or UNKNOWN_SKILL),
                'previous_reviewer': dict(previous_reviewer or UNKNOWN_REVIEWER),
                'verified': None not in (expected_skill_fingerprint, expected_model_family,
                                         expected_previous_skill_fingerprint,
                                         expected_previous_model_family)}
            result['new_findings_present_at_previous_head'] = {
                key: sorted(value) for key, value in presence.items()}
        result['ready'] = False
        if bound:
            if record['schema_version'] == 5:
                if missing_recovery is None:
                    missing_recovery = []
                elif not missing_recovery and status['state'] != 'complete':
                    missing_recovery = ['full_pass']
                result['history_recovery'] = dict(open=bool(missing_recovery), missing=missing_recovery)
            decisions(record, result, last, delta, review_context)
        return result
    except (KeyError, TypeError, AttributeError) as error:
        raise InvalidRecord('missing or malformed record field') from error


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def reject_constant(_):
    raise InvalidRecord('non-finite JSON value')


def read_json(path):
    with Path(path).open('rb') as stream:
        data = stream.read(MAX_BYTES + 1)
    require(len(data) <= MAX_BYTES, 'JSON input exceeds size limit')
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record', nargs='?')
    parser.add_argument('--skill-fingerprint', metavar='SKILL_DIR',
                        help='print the package fingerprint of a skill directory and exit')
    parser.add_argument('--expected-profile', choices=('general', 'aura-peer', 'aura-self'))
    parser.add_argument('--expected-base')
    parser.add_argument('--expected-head')
    parser.add_argument('--expected-patch-digest')
    parser.add_argument('--changed-files')
    parser.add_argument('--baseline-head')
    parser.add_argument('--delta-files')
    parser.add_argument('--require-check', action='append', default=[])
    parser.add_argument('--expected-requirements', help='JSON object mapping acceptance criterion IDs to text')
    parser.add_argument('--expected-scope', choices=SCOPES,
                        help='review scope from the trusted invocation; absent means full')
    parser.add_argument('--frozen-requirements',
                        help='issue-bound scope: the first completed round\'s expected-requirements.json')
    parser.add_argument('--review-context', help='independent history, stage plan and scope evidence')
    parser.add_argument('--previous-result', help='pinned validator JSON output of the previous round')
    parser.add_argument('--policy-known', action='store_true')
    parser.add_argument('--min-schema', type=int, choices=SCHEMAS,
                        help='lowest accepted schema_version; default 5, lower only for archived records')
    parser.add_argument('--expected-skill-version')
    parser.add_argument('--expected-skill-fingerprint')
    parser.add_argument('--expected-previous-head')
    parser.add_argument('--expected-model-family')
    parser.add_argument('--expected-previous-skill-version')
    parser.add_argument('--expected-previous-skill-fingerprint')
    parser.add_argument('--expected-previous-model-family')
    args = parser.parse_args()
    if args.skill_fingerprint is not None:
        if args.record is not None:
            parser.error('--skill-fingerprint takes no review record')
        try:
            print(skill_fingerprint(args.skill_fingerprint))
            return 0
        except (InvalidRecord, OSError) as error:
            print('skill fingerprint failed: ' + str(error), file=sys.stderr)
            return 2
    missing = [name for name in ('record', 'expected_profile', 'expected_base', 'expected_head',
                                 'changed_files') if getattr(args, name) is None]
    if missing:
        parser.error('missing required arguments: ' + ', '.join(missing))
    try:
        expected_requirements = None
        if args.expected_requirements is not None:
            expected_requirements = read_json(args.expected_requirements)
            require(expected_requirements is not None, 'expected acceptance criteria must map IDs to criterion text')
        frozen_requirements = None
        if args.frozen_requirements is not None:
            frozen_requirements = read_json(args.frozen_requirements)
            require(frozen_requirements is not None, 'frozen requirements must map IDs to criterion text')
        result = evaluate(read_json(args.record), expected_profile=args.expected_profile,
                          expected_base=args.expected_base,
                          expected_head=args.expected_head, changed_files=read_json(args.changed_files),
                          required_checks=args.require_check, policy_known=args.policy_known,
                          expected_requirements=expected_requirements,
                          expected_patch_digest=args.expected_patch_digest, baseline_head=args.baseline_head,
                          delta_files=read_json(args.delta_files) if args.delta_files else None,
                          expected_skill_version=args.expected_skill_version,
                          expected_skill_fingerprint=args.expected_skill_fingerprint,
                          expected_previous_head=args.expected_previous_head,
                          expected_model_family=args.expected_model_family,
                          expected_previous_skill_version=args.expected_previous_skill_version,
                          expected_previous_skill_fingerprint=args.expected_previous_skill_fingerprint,
                          expected_previous_model_family=args.expected_previous_model_family,
                          expected_scope=args.expected_scope, frozen_requirements=frozen_requirements,
                          min_schema=args.min_schema,
                          previous_result=read_json(args.previous_result) if args.previous_result else None,
                          review_context=read_json(args.review_context) if args.review_context else None)
        print(json.dumps(result, sort_keys=True))
        if result['schema_version'] == 5:
            return 0 if result['ready'] else 1
        return 0 if result['verdict'] == 'APPROVE' else 1
    except (InvalidRecord, OSError, ValueError, RecursionError) as error:
        message = str(error) if isinstance(error, InvalidRecord) else 'unreadable JSON input'
        print(json.dumps({'valid': False, 'ready': False, 'verdict': 'NEEDS_REVIEW', 'errors': [message],
                          'run_status': invalid_run_status(message)}, sort_keys=True))
        return 2


if __name__ == '__main__':
    sys.exit(main())
