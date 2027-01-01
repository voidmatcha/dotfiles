"""Inspect one PreToolUse payload from stdin. pretool-guard.sh runs this.

Prints a deny decision, or nothing to allow. A crash exits non-zero and the
wrapper turns that into a deny.
"""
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
    payload = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace') or '{}')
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
            elif quote == "$'":
                # ANSI-C quoting: keep the escaped character itself, which is
                # enough to recover option words such as $'--force'.
                if char == "'":
                    quote = None
                elif char == '\\' and index + 1 < length:
                    index += 1
                    buffer.append(text[index])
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
            elif char == '$' and index + 1 < length and text[index + 1] in '"\'':
                index += 1
                quote = "$'" if text[index] == "'" else '"'
                in_word = True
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
            # Bounded like the other per-position checks: an unbounded scan made
            # thousands of repeated shell words quadratic.
            for option_index in range(index + 1, min(len(tokens) - 1, index + 1 + WINDOW)):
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

    # `.env.example` and variants such as `.env.example-e2e`.
    DOTENV_TEMPLATE = re.compile(r'\.env.*\.(?:example|sample|template|dist)(?:-\w+)?')

    def is_dotenv_token(token):
        # `<.env` feeds the file to the command; `.env*` still names it.
        # A redirect written without a space (`.env>out`) sticks to the name.
        token = re.split(r'[<>]', token.lstrip('<'), maxsplit=1)[0].rstrip('*?')
        # `HEAD:.env` (git show) names the file after the revision.
        name = token.rsplit('/', 1)[-1].rsplit(':', 1)[-1]
        if DOTENV_TEMPLATE.fullmatch(name):
            return False  # committed templates, not secrets
        return (name == '.env' or name.startswith(('.env.', '.env-', '.env_'))
                or name.endswith('.secrets.env'))

    read_commands = {
        'awk', 'base64', 'bat', 'cat', 'cp', 'cut', 'diff', 'grep', 'head',
        'jq', 'less', 'more', 'nl', 'node', 'od', 'perl', 'python', 'python3',
        'rg', 'rsync', 'ruby', 'scp', 'sed', 'sort', 'source', 'strings',
        'tac', 'tail', 'xxd',
    }

    WINDOW = 256
    SEARCH_COMMANDS = {'grep', 'rg'}
    COPY_COMMANDS = {'cp', 'rsync', 'scp'}
    # `--exclude .env` and `-g '!.env'` keep the file out; they do not read it.
    EXCLUDING_COMMANDS = {'diff', 'grep', 'rg', 'rsync'}
    GLOB_OPTIONS = {'-g', '--glob', '--iglob'}

    def is_exclusion(head, option, value):
        return head in EXCLUDING_COMMANDS and (
            option == '--exclude' or (option in GLOB_OPTIONS and value.startswith('!')))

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
    # The shell joins backslash-newline before it splits lines, so do the same;
    # otherwise a continuation line separates `--force` from its `git push`.
    command = re.sub(r'\\\r?\n', '', command)

    # Text written to a document is prose, so notes may quote a denied command.
    # Only plain `cat > x.md <<'E'` and `echo "..." >> x.md` qualify. Text the
    # shell would expand, and documents the command also runs, stay inspected.
    DOCUMENT = r'"?[^\s"\'<>|;&()`]+\.(?:md|markdown|rst|txt)"?'
    INERT_QUOTE = r'(?:"(?:[^"\\$`]|\\.|\$(?!\())*"|\'[^\']*\')'
    RUNS_DOCUMENT = re.compile(
        r'(?:\b(?:sh|bash|zsh|dash|ksh|source)|(?:^|[\s;&|])\.)'
        r'\s+(?:-\S+\s+)*(?:<\s*)?' + DOCUMENT)
    HEREDOC_DOCUMENT = re.compile(
        r'(?:^|(?<=[;&|\n]))[ \t]*cat[ \t]+'
        r'(?:>>?[ \t]*' + DOCUMENT + r'[ \t]*<<(?P<q1>[\'"]?)(?P<d1>\w+)(?P=q1)'
        r'|<<(?P<q2>[\'"]?)(?P<d2>\w+)(?P=q2)[ \t]*>>?[ \t]*' + DOCUMENT + r')'
        r'[^\n|<]*\n')
    ECHO_DOCUMENT = re.compile(
        r'(?P<lead>(?:^|(?<=[;&|\n]))[ \t]*(?:echo|printf))'
        r'(?:[ \t]+(?:' + INERT_QUOTE + r'|[^\s;&|<>"\'$`(){}]+))+'
        r'(?P<redirect>[ \t]*>>?[ \t]*' + DOCUMENT + r')(?=[ \t]*(?:$|[;&\n]))')

    def drop_document_text(text):
        # Left whole (and so inspected) when huge, to keep these scans cheap.
        if len(text) > 200_000 or RUNS_DOCUMENT.search(text):
            return text
        kept, position = [], 0
        while True:
            match = HEREDOC_DOCUMENT.search(text, position)
            if not match:
                break
            kept.append(text[position:match.end()])
            position = match.end()
            delimiter = re.escape(match['d1'] or match['d2'])
            end = re.compile(r'(?m)^' + delimiter + r'$').search(text, position)
            if not end:
                break
            expands = not (match['q1'] or match['q2'])
            document = text[position:end.start()]
            if expands and ('$(' in document or '`' in document):
                kept.append(document)
            position = end.start()
        return ECHO_DOCUMENT.sub(lambda m: m['lead'] + m['redirect'],
                                 ''.join(kept) + text[position:])

    command = drop_document_text(command)
    # A process search pattern only names a command. Blank it before splitting,
    # because `(a|b)` inside the quotes would be read as separate commands.
    command = re.sub(r'(?<![\w.-])(p(?:grep|kill)(?:[ \t]+-[\w-]+)*[ \t]+)' + INERT_QUOTE,
                     r"\1''", command)
    # `{}` is the find/xargs placeholder, not an empty group. Splitting there
    # turned `rm -rf "{}"` into a delete with an empty (root) target.
    command = command.replace('{}', 'PLACEHOLDER')

    # `${NAME}` is parameter expansion, not a `{ }` group: fold it before the
    # brace split tears `rm -rf ${HOME}/` apart. For ${NAME:-word} (and := :+)
    # the word may be what runs, so one variant folds to the word instead.
    def fold_expansions(text, use_word):
        def repl(match):
            if use_word and match.group(2) is not None:
                return match.group(2)
            return '$' + match.group(1)
        return re.sub(
            r'\$\{([A-Za-z_][A-Za-z0-9_]*)(?::?[-=+]([^{}]*)|[:#%/^,][^}]*)?\}',
            repl, text)

    # `$(...)` / backtick spans split the surrounding command at `(`/`)`, which
    # can leave `--force` in a segment without its `git push`. A variant with
    # each span replaced in place by a placeholder keeps the command whole; the
    # span itself is still inspected through the unflattened text.
    def flatten_substitutions(text):
        for _ in range(8):
            flattened = re.sub(r'\$\([^()]*\)|`[^`]*`', 'SUBSTITUTION', text)
            if flattened == text:
                break
            text = flattened
        return text

    # Brace expansion (`--for{c,}e`) produces words the raw text never shows;
    # the first alternative is enough to recover such an option.
    def first_brace_alternative(text):
        return re.sub(r'\{([^{},\s]*),[^{}\s]*\}', r'\1', text)

    # Backticks are the older spelling of `$( )`; keep one form to reason about.
    command = re.sub(r'`([^`]*)`', r'$(\1)', command)
    base_command = fold_expansions(command, use_word=False)
    flat_command = flatten_substitutions(base_command)
    fully_flattened = '$(' not in flat_command
    variants = []
    for variant in (base_command, fold_expansions(command, use_word=True),
                    flat_command,
                    first_brace_alternative(base_command)):
        if variant not in variants:
            variants.append(variant)
    command = base_command
    pending_segments = [segment for variant in variants for segment in command_segments(variant)]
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

        for token_index, raw_head in enumerate(tokens):
            # `/bin/rm` and `/usr/bin/git` are the same commands.
            head = raw_head.rsplit('/', 1)[-1]

            if raw_head == '<' and token_index + 1 < len(tokens) and is_dotenv_token(tokens[token_index + 1]):
                deny('Blocked risky Bash command: dotenv read')

            # `.` is `source` only in command position; elsewhere it is a path.
            is_dot_source = raw_head == '.' and (
                token_index == 0 or tokens[token_index - 1] in ('command', 'builtin'))
            if (head in read_commands or is_dot_source) and dotenv_after[token_index + 1]:
                operands, after_redirect = [], False
                previous = ''
                for token in tokens[token_index + 1:token_index + 1 + WINDOW]:
                    option, previous = previous, token
                    if is_exclusion(head, option, token):
                        continue
                    # `> .env` and `>> .env` write the file; they do not read it.
                    if token in ('>', '>>', '>|'):
                        after_redirect = True
                        continue
                    if after_redirect or token.startswith('>'):
                        after_redirect = False
                        continue
                    if not token.startswith('-') or token.startswith('<'):
                        operands.append(token)
                if head in SEARCH_COMMANDS:
                    operands = operands[1:]  # the first operand is the pattern
                elif head in COPY_COMMANDS:
                    operands = operands[:-1]  # the last operand is the destination
                if any(is_dotenv_token(token) for token in operands):
                    deny('Blocked risky Bash command: dotenv read')

            if head == 'git':
                subcommand, position = git_subcommand(tokens, token_index)
                rest = tokens[position + 1:position + 1 + WINDOW]
                # Options may sit before `reset` (`git -C dir reset`) or before
                # `--hard` (`git reset -q --hard`).
                if subcommand == 'reset' and '--hard' in rest:
                    deny('Blocked risky Bash command: git reset --hard')
                if subcommand in ('show', 'cat-file') and any(
                        ':' in token and is_dotenv_token(token) for token in rest):
                    deny('Blocked risky Bash command: dotenv read')
                if subcommand != 'push':
                    continue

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
                    # `--force-with-lease=b:$(git rev-parse ...) fork b:b` is cut at
                    # the `(` here. The flattened variant holds the whole push.
                    if (len(operands) < 2 and fully_flattened
                            and rest[-1].startswith('--force-with-lease=') and rest[-1].endswith('$')):
                        continue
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
                    home = os.path.expanduser('~').rstrip('/')
                    home_roots = {'', '~', '$HOME', home, os.path.dirname(home), '/Users', '/home'}
                    def is_root_target(target):
                        # `~/*` and `~/.*` both empty the directory itself.
                        base = re.sub(r'/\.?\*$', '', target)
                        base = base.rstrip('/')
                        while base.endswith('/.'):  # `~/.` is still the home directory
                            base = base[:-2].rstrip('/')
                        return base in home_roots or target.startswith('/*')
                    if any(is_root_target(target) for target in rm_targets(candidate)):
                        deny('Blocked risky Bash command: root rm -rf')

    deny_patterns = [
        ('git reset --hard', re.compile(r'\bgit\s+reset\s+--hard\b')),
        # `| env bash`, `| sudo bash`, `| env FOO=1 sh`, and other shells run the
        # download just the same as `| bash`.
        # Path and assignment parts never cross `|`, so each pipe is tried in
        # bounded time; `\S*` there backtracked super-linearly on many pipes.
        ('shell pipe from network', re.compile(
            r'\b(?:curl|wget)\b[^\n]*?\|\s*\(?\s*'
            r'(?:(?:[^\s|/]*/)*(?:sudo|env|command|exec|nohup)(?:\s+-{1,2}[^\s|]+(?:\s+[^-\s|][^\s|]*)?)*\s+)*'
            r'(?:[A-Za-z_][A-Za-z0-9_]*=[^\s|]*\s+)*'
            r'(?:[^\s|/]*/)*(?:sh|bash|zsh|dash|ksh)\b')),
        # A download handed to a shell through substitution instead of a pipe.
        ('shell substitution from network', re.compile(
            r'(?:\b(?:sh|bash|zsh|dash|ksh|eval|source)\b|(?:^|[\s;&|])\.)'
            r'(?:\s+-\S+)*\s+["\']?(?:<\(|\$\(|`)\s*(?:curl|wget)\b')),
    ]

    # Quoted arguments of search commands and git message subcommands are data
    # here too, so `git commit -m "never git reset --hard"` is not a reset.
    DATA_SEGMENT = re.compile(
        r'(?:^|(?<=[;&|\n(]))\s*(?:\S*/)?'
        r'(?:grep|egrep|fgrep|rg|ag|ack|git\s+(?:commit|grep|log|merge|notes|revert|shortlog|show|stash|tag))\b'
        r'(?:"(?:[^"\\]|\\.)*"|\'[^\']*\'|[^\n;&|"\'])*')

    def blank_data_quotes(text):
        return DATA_SEGMENT.sub(
            lambda match: re.sub(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'', '""', match.group(0)), text)

    for text in variants:
        text = blank_data_quotes(text)
        for reason, pattern in deny_patterns:
            if pattern.search(text):
                deny(f'Blocked risky Bash command: {reason}')
