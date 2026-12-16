#!/usr/bin/env python3
"""Check review-record finding anchors against the reviewed head commit.

Reads review.json, a trusted head SHA, a trusted changed-file list and a git
repository that contains the head commit. File content comes from commit
trees through git (the head, or the earlier commit a closed finding's quote
is bound to), never from the working tree, and nothing in the record is
executed. Two checks run:

1. Every quote resolves to exactly one line at its commit: the anchor's commit
   when given, else the reviewed head. The path is a regular UTF-8 file there
   and the quote equals a whole line after collapsing each whitespace run to
   one space and trimming both ends. A given line must be one of the matching
   lines and is the one reported; without a line, the quote must match a
   single line. Only a closed finding (fixed-and-verified or
   rejected-with-evidence) may bind a quote to a commit other than the head.
2. Every active (open or deferred-with-rationale) admitted finding (route
   finding, not admitted through the contract with unmet_requirement,
   contradicted_claim or missing_issue) has a verified quote at head: in a
   changed file for origin change, in any file for origin base or unknown.
   Schemas 3 through 5 also locate each instance and require a changed line or
   verified removal for a change-origin code finding.
   The only exception is a path-only anchor on a file with no line to quote
   at head (absent, not a regular file, not UTF-8, or blank), a changed file
   for origin change. An absent path counts only when the trusted changed-file
   list names it, which evidences its deletion; a path that never existed is
   a mismatch. It is listed under file_level. String and path-only
   anchors prove no location otherwise. A closed finding may refer
   to a file that has since left the diff, so it is exempt from this check.

Exit codes: 0 every check passed, 1 at least one mismatch (each names its
finding and anchor), 2 invalid input or git failure. A record with a patch
digest (dirty input) is refused with 2: its reviewed content is not a commit.
"""

import argparse
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys

_SPEC = importlib.util.spec_from_file_location(
    'review_record', Path(__file__).resolve().parent / 'review_record.py')
record_tools = importlib.util.module_from_spec(_SPEC)
_WRITE_BYTECODE, sys.dont_write_bytecode = sys.dont_write_bytecode, True
try:
    _SPEC.loader.exec_module(record_tools)
finally:
    sys.dont_write_bytecode = _WRITE_BYTECODE
InvalidRecord, require = record_tools.InvalidRecord, record_tools.require

# Findings admitted through the linked contract or the PR body need no changed line.
CONTRACT_REASONS = {'unmet_requirement', 'contradicted_claim', 'missing_issue'}
# Matches the record validator: only these states can still block or need a fix.
ACTIVE = ('open', 'deferred-with-rationale')
STATES = ACTIVE + ('fixed-and-verified', 'rejected-with-evidence')
REGULAR_MODES = (b'100644', b'100755')
ABSENT, NOT_REGULAR, NOT_TEXT = ('path absent at head', 'not a regular file at head',
                                 'file is not UTF-8 text at head')
# Literal pathspecs keep an anchor path from acting as a pattern; replace refs
# could otherwise substitute different objects for the reviewed commit.
GIT_ENV = {'GIT_LITERAL_PATHSPECS': '1', 'GIT_NO_REPLACE_OBJECTS': '1'}


def normalise(line):
    """Collapse whitespace runs to a single space and drop leading/trailing space."""
    return ' '.join(line.split())


class CommitTree:
    """Read files of one commit from a repository; cache each path's lines or problem."""

    def __init__(self, repo, head):
        self.repo, self.head, self.cache = repo, head, {}
        try:
            resolved = self.git('rev-parse', '--verify', '--quiet', head + '^{commit}')
        except InvalidRecord as error:
            raise InvalidRecord('commit not found in repository: ' + head) from error
        require(resolved.decode().strip() == head, 'commit not found in repository: ' + head)

    def git(self, *args):
        try:
            result = subprocess.run(['git', '-C', str(self.repo), *args], capture_output=True,
                                    env={**os.environ, **GIT_ENV}, check=False)
        except OSError as error:
            raise InvalidRecord('git unavailable: ' + str(error)) from error
        require(result.returncode == 0, 'git ' + args[0] + ' failed: '
                + result.stderr.decode(errors='replace').strip())
        return result.stdout

    def lines(self, path):
        """Return (lines, None) for a regular UTF-8 file at head, else (None, problem)."""
        if path not in self.cache:
            self.cache[path] = self.read(path)
        return self.cache[path]

    def read(self, path):
        wanted = os.fsencode(path)
        for entry in self.git('ls-tree', '-z', self.head, '--', path).split(b'\0'):
            meta, _, name = entry.partition(b'\t')
            if name != wanted:
                continue
            fields = meta.split(b' ')
            require(len(fields) == 3, 'unexpected git ls-tree output')
            mode, kind, obj = fields
            if kind != b'blob' or mode not in REGULAR_MODES:
                return None, NOT_REGULAR
            data = self.git('cat-file', 'blob', obj.decode())
            if len(data) > record_tools.MAX_BYTES:
                return None, 'file exceeds size limit at head'
            try:
                content = data.decode('utf-8')
            except UnicodeDecodeError:
                return None, NOT_TEXT
            if not content:
                return [], None  # An empty blob has zero lines, not one empty line.
            # Count lines as git and editors do: split on newline only.
            parts = content.split('\n')
            return (parts[:-1] if content.endswith('\n') else parts), None
        return None, ABSENT


class ChangedLines:
    def __init__(self, tree, base):
        require(isinstance(base, str) and record_tools.SHA.fullmatch(base), 'expected base')
        self.tree = tree
        merge_base = tree.git('merge-base', '--all', base, tree.head).decode().splitlines()
        require(len(merge_base) == 1, 'ambiguous merge base')
        self.base = CommitTree(tree.repo, merge_base[0])
        self.blobs, self.cache = {}, {}
        raw = tree.git('diff', '--raw', '-z', '--no-abbrev', '--no-ext-diff', '--no-textconv',
                       '--find-renames', self.base.head, tree.head, '--')
        fields = iter(raw.split(b'\0'))
        for meta in fields:
            if not meta:
                break
            old_mode, mode, before, after, status = meta[1:].split()
            old = os.fsdecode(next(fields))
            path = os.fsdecode(next(fields)) if status.startswith(b'R') else old
            self.blobs[path] = (old, old_mode, mode, before.decode(), after.decode())

    def contains(self, path, line, removed=False):
        if path not in self.blobs:
            return False
        _, old_mode, mode, before, after = self.blobs[path]
        if mode not in REGULAR_MODES or old_mode not in REGULAR_MODES:
            return not removed and mode in REGULAR_MODES
        if path not in self.cache:
            diff = self.tree.git('diff', '--no-ext-diff', '--no-textconv', '--no-color', '--text',
                                 '--unified=0', '--inter-hunk-context=0', before, after, '--')
            hunks = re.findall(rb'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', diff, re.M)
            self.cache[path] = [(int(a), int(b or 1), int(c), int(d or 1)) for a, b, c, d in hunks]
        return any((a <= line < a + b if removed else c <= line < c + d)
                   for a, b, c, d in self.cache[path])


def resolve(tree, anchor, where):
    """Return (line, None) when the quote names exactly one line of tree, else (None, problem)."""
    lines, problem = tree.lines(anchor['path'])
    if problem:
        return None, problem if where == 'head' else problem.replace('at head', 'at ' + where)
    quote = normalise(anchor['quote'])
    found = [number for number, text in enumerate(lines, 1) if normalise(text) == quote]
    line = anchor.get('line')
    if not found:
        return None, 'quote not found at ' + where
    if line is not None:
        if line in found:
            return line, None
        return None, 'quote is at line(s) ' + ', '.join(map(str, found)) + ', not line ' + str(line)
    if len(found) > 1:
        return None, 'quote matches lines ' + ', '.join(map(str, found)) + '; add line to pick one'
    return found[0], None


def unquotable(tree, path):
    """Name why a changed file has no line to quote at head, or None when it has one."""
    lines, problem = tree.lines(path)
    if problem in (ABSENT, NOT_REGULAR, NOT_TEXT):
        return problem
    if lines is not None and not any(text.strip() for text in lines):
        return 'no nonblank line at head'
    return None


def check(record, *, expected_head, changed_files, repo):
    """Return the JSON-ready result; raise InvalidRecord for unusable input."""
    try:
        require(isinstance(record, dict), 'record object')
        require(isinstance(expected_head, str) and record_tools.SHA.fullmatch(expected_head),
                'expected head')
        subject = record['subject']
        require(subject['head'] == expected_head, 'stale head')
        require(subject['patch_digest'] is None,
                'dirty input: anchors are checked only against a committed head')
        changed = record_tools.paths(changed_files, 'expected changed paths')
        findings = record_tools.object_list(record, 'findings')
        for finding in findings:
            require(finding['route'] in ('finding', 'observation', 'carried'), 'finding route')
            require(finding['origin'] in ('change', 'base', 'unknown'), 'finding origin')
            require(finding['status'] in STATES, 'finding state')
            require(isinstance(finding['blocking_reasons'], list), 'blocking reasons')
            record_tools.anchors(finding['anchors'], 'finding anchors', finding['route'] == 'finding')
        tree = CommitTree(repo, expected_head)
        strict = record.get('schema_version') in (3, 4, 5)
        delta = ChangedLines(tree, subject['base']) if strict and findings else None
        trees = {expected_head: tree}
        mismatches, resolved, file_level, exempt, unlocated = [], [], [], [], []

        def tree_at(commit):
            """Return the tree of a bound commit, or None when the repository lacks it."""
            if commit not in trees:
                try:
                    trees[commit] = CommitTree(repo, commit)
                except InvalidRecord:
                    trees[commit] = None
            return trees[commit]

        def mismatch(finding, index, anchor, problem):
            mismatches.append({'finding': finding['id'], 'anchor': index,
                               'path': anchor['path'] if anchor else None, 'problem': problem})

        for finding in findings:
            quoted, active = set(), finding['status'] in ACTIVE
            instances = record_tools.class_instances(finding) if strict and 'instances' in finding else []
            causal = False
            for index, anchor in enumerate(finding['anchors'] + instances):
                instance = index >= len(finding['anchors'])
                if instance:
                    index = 'instances:' + str(index - len(finding['anchors']))
                if not isinstance(anchor, dict):
                    unlocated.append(finding['id'])
                    continue
                if 'quote' not in anchor:
                    continue
                commit = anchor.get('commit', expected_head)
                if commit != expected_head and active:
                    mismatch(finding, index, anchor, 'quote of an active finding is bound to '
                             + commit + ', not the head')
                    continue
                bound = tree_at(commit)
                if bound is None:
                    mismatch(finding, index, anchor, 'commit not found in repository: ' + commit)
                    continue
                line, problem = resolve(bound, anchor, 'head' if commit == expected_head else commit)
                if problem:
                    mismatch(finding, index, anchor, problem)
                    continue
                if commit == expected_head and not instance:
                    quoted.add(anchor['path'])
                    if strict and anchor['path'] in changed and delta.contains(anchor['path'], line):
                        causal = True
                resolved.append({'finding': finding['id'], 'anchor': index,
                                 'path': anchor['path'], 'line': line, 'commit': commit})
            # A closed finding's file may have left the diff (a fix restoring it to base).
            if not active or finding['route'] != 'finding':
                continue
            if set(finding['blocking_reasons']) & CONTRACT_REASONS:
                exempt.append(finding['id'])
                continue
            in_diff = finding['origin'] == 'change'
            if strict and 'removed' in finding:
                removed = finding['removed']
                record_tools.removed_line(removed)
                path = removed['path']
                if path not in changed or path not in delta.blobs or not in_diff:
                    mismatch(finding, 'removed', removed, 'removal outside changed paths')
                    continue
                old = delta.blobs[path][0]
                line, error = resolve(delta.base, dict(removed, path=old), delta.base.head)
                if error or not delta.contains(path, line, removed=True):
                    mismatch(finding, 'removed', removed, error or 'line was not removed')
                    continue
                resolved.append({'finding': finding['id'], 'anchor': 'removed',
                                 'path': old, 'line': line, 'commit': delta.base.head})
                causal = True
            if not in_diff and quoted:
                continue
            if in_diff and quoted & changed and (not strict or causal):
                continue
            # A file in scope with no quotable line (deleted, binary, empty) anchors by path alone;
            # the exception is listed so the report can disclose it.
            exceptions = []
            for index, anchor in enumerate(finding['anchors']):
                if isinstance(anchor, dict) and 'quote' not in anchor:
                    reason = unquotable(tree, anchor['path'])
                    if strict and reason == ABSENT and delta.base.lines(anchor['path'])[1] == ABSENT:
                        continue
                    if reason and (anchor['path'] in changed or (not in_diff and reason != ABSENT)):
                        exceptions.append({'finding': finding['id'], 'anchor': index,
                                           'path': anchor['path'], 'reason': reason})
            if exceptions:
                file_level.extend(exceptions)
            else:
                problem = 'no verified quote at head'
                if in_diff:
                    problem = 'no causal changed line' if strict else 'no verified quote in a changed file'
                mismatch(finding, None, None, problem)
        return {'valid': True, 'verified': not mismatches, 'head': expected_head,
                'mismatches': mismatches, 'resolved': resolved, 'file_level': file_level,
                'contract_admitted': sorted(exempt), 'string_anchors': sorted(set(unlocated)),
                'errors': []}
    except (KeyError, TypeError, AttributeError, StopIteration) as error:
        raise InvalidRecord('missing or malformed record field') from error


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('record', help='review.json to check')
    parser.add_argument('--expected-head', required=True,
                        help='full head SHA from a trusted target read')
    parser.add_argument('--changed-files', required=True,
                        help='JSON array of all changed paths from the verified diff')
    parser.add_argument('--repo', required=True,
                        help='git repository that contains the head commit')
    args = parser.parse_args()
    try:
        result = check(record_tools.read_json(args.record), expected_head=args.expected_head,
                       changed_files=record_tools.read_json(args.changed_files), repo=args.repo)
        print(json.dumps(result, sort_keys=True))
        return 0 if result['verified'] else 1
    except (InvalidRecord, OSError, ValueError, RecursionError) as error:
        message = str(error) if isinstance(error, InvalidRecord) else 'unreadable JSON input'
        print(json.dumps({'valid': False, 'verified': False, 'errors': [message]}, sort_keys=True))
        return 2


if __name__ == '__main__':
    sys.exit(main())
