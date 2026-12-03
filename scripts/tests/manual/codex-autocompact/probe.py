"""Hermetic two-turn auto-compaction replay. Launch through run.sh."""

import http.server
import itertools
import json
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
assert os.environ.get('HOME') == '/fake-home' and (not os.listdir('/fake-home'))
assert not os.listdir('/workspace') and socket.if_nameindex() == [(1, 'lo')]
assert len(Path('/proc/net/route').read_text().splitlines()) == 1
assert set(os.listdir('/')) == {'usr', 'lib', 'lib64', 'bin', 'codex', 'probe.py', 'tmp', 'fake-home', 'workspace', 'proc', 'dev'}
assert set(os.environ) <= {'PATH', 'PWD', 'HOME', 'CODEX_HOME', 'FAKE_CODEX_KEY', 'TERM', 'LC_CTYPE'}
Path('/fake-home/codex').mkdir()
assert subprocess.check_output(['/codex', '--version'], text=True).strip() == 'codex-cli 0.173.0'
profile = sys.argv[1]
assert profile in ('low', 'high')
limit = 4096 if profile == 'low' else 50000
pointers = {'task': 'TASK-TRANSLATE-SUNRISE', 'worker': 'WORKER-FRENCH-42', 'ruling': 'RULING-KEEP-PLACE-NAME'}
first = 'Prepare a French translation of a sunrise description and keep pending work available.'
next_prompt = 'Do the pending translation. NEXT-USER-MESSAGE'
compactor = 'FIXTURE-COMPACT-INSTRUCTION. Summarize translation, outstanding task, worker and ruling pointers.'
summary = 'SUMMARY-HANDOFF. Pending French translation. ' + ', '.join(pointers.values())
long_output = ', '.join(pointers.values()) + '\nBULK-OLD-OUTPUT\n' + '\n'.join((f'{i}. At sunrise the lighthouse overlooks a still bay. The tide is turning.' for i in range(160)))
records = []
events = []
seq = itertools.count(100)

class Capture(http.server.BaseHTTPRequestHandler):

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    def do_POST(self):
        data = self.rfile.read(int(self.headers['Content-Length']))
        payload = json.loads(data)
        text = json.dumps(payload.get('input'), ensure_ascii=False)
        path = self.path.rsplit('/', 1)[-1]
        tags = {k: text.count(v) for k, v in {**pointers, 'summary': 'SUMMARY-HANDOFF', 'compactor': 'FIXTURE-COMPACT-INSTRUCTION', 'new': 'NEXT-USER-MESSAGE', 'bulk': 'BULK-OLD-OUTPUT'}.items()}
        stage = 'initial'
        if tags['compactor']:
            stage = 'compact'
        elif tags['new']:
            stage = 'next'
        input_items = payload['input']
        tools = payload.get('tools')
        assert isinstance(tools, list) and all(item.get('type') == 'message' for item in input_items)
        result = {
            'stage': stage, 'endpoint': path, 'bytes': len(data),
            'compact_input_json_bytes': len(json.dumps(input_items, ensure_ascii=False, separators=(',', ':')).encode()),
            'input_types': [item['type'] for item in input_items],
            'markers': tags, 'tools': len(tools),
        }
        records.append(result)
        if path != 'responses' or len(records) > 5:
            self.send_error(400)
            return
        out = {'compact': summary, 'next': 'Le phare surplombe la baie au lever du soleil.', 'initial': long_output}[stage]
        usage = {'initial': {'input_tokens': 5800, 'output_tokens': 2000}, 'compact': {'input_tokens': 2000, 'output_tokens': 100}, 'next': {'input_tokens': 400, 'output_tokens': 32}}[stage].copy()
        usage['total_tokens'] = usage['input_tokens'] + usage['output_tokens']
        usage['input_tokens_details'] = {'cached_tokens': 0}
        usage['output_tokens_details'] = {'reasoning_tokens': 0}
        result['reported_tokens'] = {k: v for k, v in usage.items() if isinstance(v, int)}
        idx = next(seq)
        rid = f'resp_fixture_{idx}'
        iid = f'msg_fixture_{idx}'
        block = {'type': 'output_text', 'text': out, 'annotations': []}
        item = {'type': 'message', 'id': iid, 'status': 'completed', 'role': 'assistant', 'content': [block]}
        base = {'id': rid, 'object': 'response', 'created_at': 1, 'model': 'gpt-5.3-codex', 'status': 'completed', 'output': [item], 'usage': usage}

        def ev(kind, **kwargs):
            return {'type': kind, **kwargs}
        indices = {'item_id': iid, 'output_index': 0, 'content_index': 0}
        wire = [
            ev('response.created', response={**base, 'status': 'in_progress', 'output': [], 'usage': None}),
            ev('response.output_item.added', output_index=0, item={**item, 'status': 'in_progress', 'content': []}),
            ev('response.content_part.added', **indices, part={**block, 'text': ''}),
            ev('response.output_text.delta', **indices, delta=out),
            ev('response.output_text.done', **indices, text=out),
            ev('response.content_part.done', **indices, part=block),
            ev('response.output_item.done', output_index=0, item=item),
            ev('response.completed', response=base),
        ]
        stream = b''.join((('event: ' + e['type'] + '\ndata: ' + json.dumps(e) + '\n\n').encode() for e in wire))
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Content-Length', str(len(stream)))
        self.end_headers()
        self.wfile.write(stream)
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Capture)
threading.Thread(target=server.serve_forever, daemon=True).start()

cfg=f'''model="gpt-5.3-codex"
model_provider="fixture"
approval_policy="never"
sandbox_mode="read-only"
web_search="disabled"
check_for_update_on_startup=false
compact_prompt={json.dumps(compactor)}
model_auto_compact_token_limit={limit}
model_auto_compact_token_limit_scope="total"
[history]
persistence="none"
[tools.update_plan]
enabled=false
[tools.experimental_request_user_input]
enabled=false
[features]
'''+''.join(f'{f}=false\n' for f in '''shell_tool unified_exec view_image apps plugins multi_agent multi_agent_v2 goals
image_generation sleep_tool recommended_plugins tool_suggest code_mode code_mode_only
context_management current_time_reminder deferred_executor memories request_permissions_tool
standalone_web_search token_budget skill_search incremental_tools incremental_tools_legacy
incremental_tools_legacy_gcp default_mode_request_user_input'''.split())+f'''
[model_providers.fixture]
name="Synthetic offline fixture"
base_url="http://127.0.0.1:{server.server_port}/v1"
wire_api="responses"
env_key="FAKE_CODEX_KEY"
request_max_retries=0
stream_max_retries=0
supports_websockets=false
'''
Path('/fake-home/codex/config.toml').write_text(cfg)
client = subprocess.Popen(['/codex', '--strict-config', 'app-server', '--stdio'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)

def observe(message):
    method = message.get('method')
    params = message.get('params', {})
    if method in ('item/started', 'item/completed'):
        events.append([method, params['item'].get('type')])
    elif method == 'turn/completed':
        events.append([method, params['turn']['status']])
    elif method == 'thread/tokenUsage/updated':
        usage = params['tokenUsage']
        events.append([method, usage['last']['totalTokens'], usage['total']['totalTokens'], usage['modelContextWindow']])
    elif method == 'error':
        events.append([method])


def rpc(request_id, method, params):
    request = {'id': request_id, 'method': method, 'params': params}
    client.stdin.write(json.dumps(request) + '\n')
    client.stdin.flush()
    for line in client.stdout:
        response = json.loads(line)
        if response.get('id') == request_id:
            return response['result']
        observe(response)
    raise RuntimeError(f'Missing response for {method}')


def send_turn(request_id, thread_id, prompt):
    start = rpc(request_id, 'turn/start', {
        'threadId': thread_id, 'environments': [], 'runtimeWorkspaceRoots': [],
        'input': [{'type': 'text', 'text': prompt}],
    })
    for line in client.stdout:
        message = json.loads(line)
        observe(message)
        if message.get('method') == 'turn/completed' and message['params']['turn']['id'] == start['turn']['id']:
            return
    raise RuntimeError('Missing turn completion')


try:
    rpc(1, 'initialize', {'clientInfo': {'name': 'synthetic_probe', 'version': '1'}, 'capabilities': {'experimentalApi': True}})
    client.stdin.write('{"method":"initialized"}\n')
    client.stdin.flush()
    thread = rpc(2, 'thread/start', {'ephemeral': True, 'cwd': '/workspace', 'environments': [], 'runtimeWorkspaceRoots': [], 'dynamicTools': [], 'selectedCapabilityRoots': [], 'baseInstructions': 'Translation fixture.'})
    thread_id = thread['thread']['id']
    send_turn(3, thread_id, first)
    send_turn(4, thread_id, next_prompt)
finally:
    client.terminate()
    client.wait(timeout=3)
    server.shutdown()
# Assert client behavior from independent wire captures and thread notifications.
expected_stages = ['initial', 'compact', 'next'] if profile == 'low' else ['initial', 'next']
assert [record['stage'] for record in records] == expected_stages
assert all((record['tools'] == 0 and record['endpoint'] == 'responses' for record in records))
assert events.count(['turn/completed', 'completed']) == 2
assert not any((event[0] == 'error' for event in events))
expected_compactions = int(profile == 'low')
assert events.count(['item/started', 'contextCompaction']) == expected_compactions
assert events.count(['item/completed', 'contextCompaction']) == expected_compactions
assert all((count == 0 for count in records[0]['markers'].values()))
assert records[-1]['markers'] == {'task': 1, 'worker': 1, 'ruling': 1, 'summary': expected_compactions, 'compactor': 0, 'new': 1, 'bulk': int(profile == 'high')}
if profile == 'low':
    assert records[1]['markers'] == {'task': 1, 'worker': 1, 'ruling': 1, 'summary': 0, 'compactor': 1, 'new': 0, 'bulk': 1}
    assert events.index(['turn/completed', 'completed']) < events.index(['item/started', 'contextCompaction'])
    next_user_index = max((i for i, event in enumerate(events) if event == ['item/started', 'userMessage']))
    assert events.index(['item/completed', 'contextCompaction']) < next_user_index
    assert records[-1]['bytes'] < records[1]['bytes']
print(json.dumps({'profile': profile, 'limit': limit, 'requests': records, 'events': events}, separators=(',', ':')))
