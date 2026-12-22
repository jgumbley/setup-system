import json
import subprocess
import sys


def read(*args):
    return subprocess.check_output(args, text=True).strip()


def descendants(pid, rows):
    children = [row for row in rows if row[1] == pid]
    return children + [child for row in children for child in descendants(row[0], rows)]


action = sys.argv[1]
rows = [line.split(None, 2) for line in read('ps', '-eo', 'pid=,ppid=,comm=').splitlines()]
processes = [(int(pid), int(parent), name) for pid, parent, name in rows]
if action == 'close-view':
    windows = [line.split('\t') for line in read('tmux', 'list-windows', '-a', '-F', '#{window_id}\t#{window_name}').splitlines()]
    matches = [identity for identity, name in windows if name == 'holly-setup']
    if len(matches) != 1:
        raise RuntimeError(f'Expected one holly-setup window, found {len(matches)}')
    target = matches[0]
else:
    target = 'comfyui-setup'
scope = [] if action == 'close-view' else ['-s']
panes = read('tmux', 'list-panes', *scope, '-t', target, '-F', '#{pane_id}\t#{pane_pid}\t#{pane_current_command}\t#{pane_dead}')
report = []
for line in panes.splitlines():
    pane, pid, command, dead = line.split('\t')
    children = descendants(int(pid), processes)
    entry = {'pane': pane, 'pid': int(pid), 'command': command, 'dead': dead == '1',
             'children': [{'pid': child, 'command': name} for child, parent, name in children]}
    report.append(entry)
print(json.dumps({'target': target, 'panes': report}, indent=2), flush=True)
if action in ('close', 'close-view'):
    for pane in report:
        if not pane['dead'] and (pane['command'] not in ('bash', 'fish', 'sh', 'zsh') or pane['children']):
            raise RuntimeError(f'Refusing to close active pane {pane["pane"]}')
    subprocess.run(['tmux', 'kill-window' if action == 'close-view' else 'kill-session', '-t', target], check=True)
    print('Closed idle setup terminal; service and saved files retained.')
elif action != 'inspect':
    raise ValueError(action)
