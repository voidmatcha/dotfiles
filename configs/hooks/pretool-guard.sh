#!/bin/bash
set -euo pipefail

# Read hook payload from stdin with a 5s timeout. Claude Code has had reports
# of stdin not being closed (issues #240, #459) which would hang bash hooks
# forever. We use bash builtin `read -t` rather than coreutils `timeout(1)`
# because the latter isn't on stock macOS. On EOF (success path for hook
# input) `read -rd ''` exits non-zero but payload still contains the data;
# on timeout the exit code is >128 and payload is empty/partial.
payload=""
if ! IFS= read -rd '' -t 5 payload; then
  rc=$?
  if [ "$rc" -gt 128 ]; then
    echo "pretool-guard: stdin read timed out after 5s — allowing tool call" >&2
    exit 0
  fi
fi
if [ -z "$payload" ]; then
  echo "pretool-guard: empty stdin — allowing tool call" >&2
  exit 0
fi

# The payload reaches Python on fd 3 rather than argv, which is capped near
# 1 MB (ARG_MAX); an exec failure there used to end the hook with a non-zero
# status that did not block the call. Any inspection failure now denies.
# Bash 3.2 misparses a quoted heredoc inside $( ), so the heredoc lives in a
# function and only the call is substituted.
run_guard() {
  python3 - 3<<<"$payload" <<'PY'
import json
import os
import re
import sys

def deny(reason):
    print(json.dumps({
        'hookSpecificOutput': {
            'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny',
            'permissionDecisionReason': reason,
        }
    }, separators=(',', ':')))
    sys.exit(0)

try:
    with os.fdopen(3, encoding='utf-8', errors='replace') as payload_fd:
        payload = json.loads(payload_fd.read() or '{}')
except json.JSONDecodeError:
    deny('malformed hook input')

if not isinstance(payload, dict):
    deny('malformed hook input')

if payload.get('hook_event_name') != 'PreToolUse':
    sys.exit(0)

tool_name = payload.get('tool_name')
if tool_name != 'Bash':
    sys.exit(0)

tool_input = payload.get('tool_input') or {}
if not isinstance(tool_input, dict):
    deny(f'malformed {tool_name} tool input')

if tool_name == 'Bash':
    command = tool_input.get('command', '')
    if not isinstance(command, str):
        deny('malformed Bash command')

    # Treat grouping and command-substitution delimiters as command boundaries
    # too. This is deliberately conservative: the guard protects the command
    # string, not only syntax that a full shell parser can prove executable.
    def command_segments(value):
        return re.split(r'\s*(?:&&|\|\||;|\||&|\n|\(|\)|\{|\}|`)\s*', value)

    def split_words(text):
        """POSIX-shell word split (quotes, backslashes, # comments).

        Same rules as shlex.split(comments=True) for what the guard needs, but
        linear: shlex builds each token by string concatenation and took ~20 s
        on one 1.4 MB quoted argument, close to the hook timeout.
        """
        words, buffer, quote, in_word = [], [], None, False
        index, length = 0, len(text)
        while index < length:
            char = text[index]
            if quote == "'":
                if char == "'":
                    quote = None
                else:
                    buffer.append(char)
            elif quote == '"':
                if char == '"':
                    quote = None
                elif char == '\\' and index + 1 < length and text[index + 1] in '"\\$`\n':
                    index += 1
                    buffer.append(text[index])
                else:
                    buffer.append(char)
            elif char in ' \t\n':
                if in_word:
                    words.append(''.join(buffer))
                    buffer, in_word = [], False
            elif char == '#' and not in_word:
                break
            elif char in '"\'':
                quote, in_word = char, True
            elif char == '\\':
                if index + 1 < length:
                    index += 1
                    buffer.append(text[index])
                    in_word = True
            else:
                buffer.append(char)
                in_word = True
            index += 1
        if quote:
            raise ValueError('unterminated quote')
        if in_word:
            words.append(''.join(buffer))
        return words

    def segment_tokens(segment):
        # Never return nothing for a non-empty segment: the splitter rejecting it
        # (a trailing comment with a quote, a line continuation) used to skip
        # the whole segment. Honour comments, retry without a trailing
        # backslash, and finally fall back to plain words.
        for candidate in (segment, segment.rstrip().rstrip('\\')):
            try:
                return split_words(candidate)
            except ValueError:
                pass
        words = []
        for word in segment.split():
            if word.startswith('#'):
                break
            words.append(word.strip('\'"'))
        return words

    def embedded_shell_commands(tokens):
        shells = {'bash', 'dash', 'ksh', 'sh', 'zsh'}
        for index, token in enumerate(tokens):
            command = token.rsplit('/', 1)[-1]
            if command == 'eval' and index + 1 < len(tokens):
                yield ' '.join(tokens[index + 1:])
                continue
            if command not in shells:
                continue
            for option_index in range(index + 1, len(tokens) - 1):
                option = tokens[option_index]
                if (option == '-c' or
                        (option.startswith('-') and
                         not option.startswith('--') and
                         'c' in option[1:])):
                    yield tokens[option_index + 1]
                    break

    def rm_targets(tokens):
        targets = []
        parsing_options = True
        for token in tokens[1:]:
            if parsing_options and token == '--':
                parsing_options = False
                continue
            if parsing_options and token.startswith('-'):
                continue
            parsing_options = False
            targets.append(token)
        return targets

    def is_dotenv_token(token):
        token = token.rstrip('*?')  # `.env*` still names the file
        return token == '.env' or token.startswith('.env.') or '/.env' in token or token.endswith('.secrets.env')

    read_commands = {
        'awk', 'base64', 'bat', 'cat', 'cp', 'cut', 'diff', 'grep', 'head',
        'jq', 'less', 'more', 'nl', 'node', 'od', 'perl', 'python', 'python3',
        'rg', 'rsync', 'ruby', 'scp', 'sed', 'sort', 'strings', 'tac', 'tail',
        'xxd',
    }

    WINDOW = 256

    DATA_HEADS = {'ack', 'ag', 'egrep', 'fgrep', 'grep', 'rg'}

    # A quoted string is re-parsed only if it could hold a guarded command;
    # re-parsing a large plain-data argument doubled the cost for nothing.
    RESCAN_WORTHY = re.compile(
        r'\.env|\b(?:git|rm|curl|wget|eval|source|sh|bash|zsh|dash|ksh|'
        + '|'.join(sorted(read_commands)) + r')\b')
    GIT_MESSAGE_SUBCOMMANDS = {'commit', 'grep', 'log', 'merge', 'notes',
                               'revert', 'shortlog', 'show', 'stash', 'tag'}

    # git options that precede the subcommand; these take a separate value.
    GIT_VALUE_OPTIONS = {'-C', '-c', '--git-dir', '--work-tree', '--namespace',
                         '--exec-path', '--super-prefix', '--config-env'}

    def git_subcommand(tokens, index):
        position = index + 1
        steps = 0
        while position < len(tokens) and steps < 64:
            token = tokens[position]
            steps += 1
            if token in GIT_VALUE_OPTIONS:
                position += 2
            elif token.startswith('-') and len(token) > 1:
                position += 1
            else:
                return token, position
        return None, position

    # Only shell-in-shell expansion (`bash -c`, `eval`) is capped. Top-level
    # segments are bounded by the command's own length, and a long heredoc body
    # splits into many harmless segments, so counting those denied ordinary
    # multi-line scripts. The large segment cap is a fail-closed backstop.
    # `${NAME}` is plain parameter expansion, not a `{ }` group; fold it to
    # `$NAME` first so the brace split cannot tear `rm -rf ${HOME}/` apart.
    # Operator forms such as ${HOME:?} or ${HOME:-/} fold the same way.
    command = re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?:[:#%/^,][^}]*)?\}', r'$\1', command)
    pending_segments = command_segments(command)
    inspected_segments = 0
    embedded_expansions = 0
    rescanned_strings = set()
    while pending_segments:
        segment = pending_segments.pop(0)
        inspected_segments += 1
        if inspected_segments > 20000:
            deny('Blocked risky Bash command: command is too large to inspect')

        tokens = segment_tokens(segment)
        if not tokens:
            continue

        for embedded in embedded_shell_commands(tokens):
            embedded_expansions += 1
            if embedded_expansions > 64:
                deny('Blocked risky Bash command: nested shell command is too complex')
            pending_segments.extend(command_segments(embedded))

        # A quoted string can still reach a shell: `ssh host "cat .env"`,
        # `sh -c {} <<< "git push -f"`, or `bash -c "$(printf %s "…")"`, whose
        # `(`/`)` split leaves the payload as a plain argument. Inspect every
        # multi-word token as a command too, like heredoc bodies already are.
        # Each rescan strips one quoting layer, and the set stops repeats.
        # Search patterns and git messages are data, not commands, so a grep for
        # a denied phrase or a commit message quoting one stays allowed.
        head = tokens[0].rsplit('/', 1)[-1]
        quoted_args_are_data = head in DATA_HEADS or (
            head == 'git' and git_subcommand(tokens, 0)[0] in GIT_MESSAGE_SUBCOMMANDS)
        for token in ([] if quoted_args_are_data else tokens):
            if (any(ch.isspace() for ch in token) and token != segment.strip()
                    and token not in rescanned_strings
                    and RESCAN_WORTHY.search(token)):
                rescanned_strings.add(token)
                pending_segments.extend(command_segments(token))

        # Check every position rather than only tokens[0]: shell control words,
        # wrappers, and assignments can precede the guarded command. Work is
        # bounded per command word (WINDOW) so one huge argument list stays
        # linear instead of copying the tail at every position.
        dotenv_after = [False] * (len(tokens) + 1)
        for position in range(len(tokens) - 1, -1, -1):
            dotenv_after[position] = dotenv_after[position + 1] or is_dotenv_token(tokens[position])

        for token_index, head in enumerate(tokens):
            if head in read_commands and dotenv_after[token_index + 1]:
                deny('Blocked risky Bash command: dotenv read')

            if head == 'git':
                subcommand, position = git_subcommand(tokens, token_index)
                if subcommand != 'push':
                    continue
                rest = tokens[position + 1:position + 1 + WINDOW]

                # `-f` also arrives bundled, as in `git push -uf origin`.
                def is_short_force(token):
                    return (token.startswith('-') and not token.startswith('--')
                            and 'f' in token[1:])

                if any(token == '--force' or is_short_force(token)
                       or token.startswith('+') for token in rest):
                    deny('Blocked risky Bash command: force push')
                # --force-with-lease is allowed (it fails if the remote ref moved),
                # except toward protected branches.
                if any(token.startswith('--force-with-lease') for token in rest):
                    protected = {'main', 'master'}
                    def lease_target(token):
                        if token.startswith('--force-with-lease='):
                            return token.split('=', 1)[1].split(':', 1)[0].split('/')[-1]
                        return None
                    operands = [token for token in rest if not token.startswith('-')]
                    # With no refspec git pushes the current branch, which the hook
                    # cannot see. `git push --force-with-lease origin` on main read
                    # as an unprotected push because only `origin` was inspected.
                    if len(operands) < 2:
                        deny('Blocked risky Bash command: lease push without an '
                             'explicit refspec - name the branch')
                    for token in rest:
                        ref = token.split(':', 1)[-1].split('/')[-1] if not token.startswith('-') else lease_target(token)
                        if ref in protected:
                            deny('Blocked risky Bash command: force push to protected branch')

            if head == 'rm':
                candidate = tokens[token_index:token_index + WINDOW]
                options = [token for token in candidate[1:] if token.startswith('-') and token != '--']
                short_flags = ''.join(token[1:] for token in options if not token.startswith('--'))
                recursive = 'r' in short_flags or 'R' in short_flags or '--recursive' in options
                force = 'f' in short_flags or '--force' in options
                if recursive and force:
                    # Word splitting already removed quotes: "$HOME" arrives as $HOME.
                    home_roots = {'', '~', '$HOME'}
                    def is_root_target(target):
                        base = target[:-1] if target.endswith('/*') else target
                        return base.rstrip('/') in home_roots or target.startswith('/*')
                    if any(is_root_target(target) for target in rm_targets(candidate)):
                        deny('Blocked risky Bash command: root rm -rf')

    deny_patterns = [
        ('git reset --hard', re.compile(r'\bgit\s+reset\s+--hard\b')),
        # `| env bash`, `| sudo bash`, `| env FOO=1 sh`, and other shells run the
        # download just the same as `| bash`.
        ('shell pipe from network', re.compile(
            r'\b(?:curl|wget)\b[^\n]*?\|\s*\(?\s*'
            r'(?:(?:\S*/)?(?:sudo|env|command|exec|nohup)(?:\s+-{1,2}[^\s|]+(?:\s+[^-\s|][^\s|]*)?)*\s+)*'
            r'(?:[A-Za-z_][A-Za-z0-9_]*=\S*\s+)*'
            r'(?:\S*/)?(?:sh|bash|zsh|dash|ksh)\b')),
        # A download handed to a shell through substitution instead of a pipe.
        ('shell substitution from network', re.compile(
            r'(?:\b(?:sh|bash|zsh|dash|ksh|eval|source)\b|(?:^|[\s;&|])\.)'
            r'(?:\s+-\S+)*\s+["\']?(?:<\(|\$\(|`)\s*(?:curl|wget)\b')),
    ]

    for reason, pattern in deny_patterns:
        if pattern.search(command):
            deny(f'Blocked risky Bash command: {reason}')
PY
}

if ! guard_output="$(run_guard)"; then
  printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"pretool-guard could not inspect this command"}}'
  exit 0
fi
[ -z "$guard_output" ] || printf '%s\n' "$guard_output"
