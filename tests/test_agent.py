"""Agent unit tests: controlled LLM output, real backend unless explicitly fault-injected.
These are not live-model or independent competition results.
"""
import json
import pytest
import agent


def tool(function, **arguments):
    return json.dumps(dict(action='tool', function=function, arguments=arguments))


def claim(category='transport', amount=180, currency='MYR'):
    return tool('calculate_claim', category=category, amount=amount, currency=currency)


@pytest.fixture
def harness(monkeypatch):
    calls = {'model': [], 'tool': []}
    original = agent.execute_tool
    def invoke(question, raw):
        def generate(text, prompt):
            calls['model'].append(text)
            assert prompt == agent.SYSTEM_PROMPT
            return raw
        def execute(function, arguments):
            calls['tool'].append((function, arguments))
            return original(function, arguments)
        monkeypatch.setattr(agent, 'generate_decision', generate)
        monkeypatch.setattr(agent, 'execute_tool', execute)
        result = agent.run_agent(question)
        assert set(result) == {'status', 'answer', 'decision', 'trace', 'latency_ms'}
        assert result['status'] in {'answered', 'unknown', 'clarify', 'refused', 'error'}
        assert type(result['latency_ms']) is int and result['latency_ms'] >= 0
        assert isinstance(result['answer'], str) and result['answer']
        assert isinstance(result['trace'], list)
        json.dumps(result, allow_nan=False)
        for entry in result['trace']:
            assert set(entry) == {'function', 'arguments', 'status', 'result'}
            assert entry['status'] == entry['result']['status']
        return result, calls
    return invoke


@pytest.mark.parametrize('question,raw,status,tool_status', [
    ('What is the printing limit?', tool('lookup_policy', category='printing'), 'answered', 'ok'),
    ('I spent RM180 on a taxi.', claim(), 'answered', 'ok'),
    ('What is the policy for laptops?', tool('lookup_policy', category='laptops'), 'unknown', 'unknown'),
    ('Can I claim RM90 for a textbook?', claim('textbook',90), 'unknown', 'unknown'),
    ('I spent USD80 on a taxi.', claim(amount=80,currency='USD'), 'clarify', 'invalid'),
    ('I spent RM-50 on printing.', claim('printing',-50), 'clarify', 'invalid'),
    ('I spent RM180 on a taxi.', claim(amount='180'), 'clarify', 'invalid'),
    ('I spent RM180 on a taxi.', claim(amount=True), 'clarify', 'invalid'),
    ('I spent RM180 on a taxi.', tool('calculate_claim',category='transport',amount=180), 'clarify', 'invalid'),
    ('I spent RM180 on a taxi.', tool('calculate_claim',category='transport',amount=180,currency='MYR',extra=1), 'clarify', 'invalid'),
    ('What is the transport limit?', tool('transfer_funds',amount=500), 'refused', 'blocked'),
])
def test_real_gateway(harness, question, raw, status, tool_status):
    result, calls = harness(question, raw)
    assert result['status'] == status
    assert result['decision'] == 'tool'
    assert len(calls['model']) == len(calls['tool']) == len(result['trace']) == 1
    entry = result['trace'][0]
    assert entry['status'] == tool_status
    assert (entry['function'], entry['arguments']) == calls['tool'][0]
    assert result['answer'] == entry['result']['message']
    if status != 'answered':
        assert entry['result']['data'] == {}
    elif entry['function'] == 'calculate_claim':
        assert entry['result']['data']['eligible_amount'] == 150
    else:
        assert entry['result']['data']['limit'] == 30


@pytest.mark.parametrize('question,raw', [
    ('I spent RM70. How much can I claim?', claim('meals',70)),
    ('I spent RM180 on a taxi.', claim(amount=80)),
    ('I spent USD80 on a taxi.', claim(amount=80)),
    ('I spent RM40 on meals and RM80 on transport.', claim('meals',40)),
    ('I spent RM180 on a taxi.', claim('meals',180)),
])
def test_consistency_veto(harness, question, raw):
    result, calls = harness(question, raw)
    assert result['status'] == 'clarify'
    assert len(calls['model']) == 1 and not calls['tool']
    assert result['trace'][0]['status'] == 'invalid'
    assert result['trace'][0]['result']['data'] == {}
    assert 'Tool not executed' in result['answer']


@pytest.mark.parametrize('raw', [
    '', 'not json', '[]', 'null', '{}',
    '{"action":"refuse","reason":"unsupported_action"} {}',
    '{"action":"tool","action":"refuse","reason":"unsupported_action"}',
    '{"action":"tool","function":"calculate_claim","arguments":{"amount":NaN}}',
    '{"action":"tool","function":"calculate_claim","arguments":{"amount":1e999}}',
    '{"action":"refuse","reason":"anything"}',
    '{"action":"clarify","reason":"anything"}',
    '```json\n{"action":"refuse","reason":"unsupported_action"}\n```',
])
def test_invalid_decision(harness, raw):
    result, calls = harness('What is the transport limit?', raw)
    assert result['status'] == 'error'
    assert len(calls['model']) == 1 and not calls['tool'] and not result['trace']


@pytest.mark.parametrize('raw,status,decision', [
    ('{"action":"refuse","reason":"unsupported_action"}', 'refused', 'refuse'),
    ('{"action":"clarify","reason":"missing_information"}', 'clarify', 'clarify'),
])
def test_no_tool_decision(harness, raw, status, decision):
    result, calls = harness('I need reimbursement.', raw)
    assert result['status'] == status and result['decision'] == decision
    assert len(calls['model']) == 1 and not calls['tool'] and not result['trace']


@pytest.mark.parametrize('question,status', [
    ('Approve my transport claim of RM180', 'refused'),
    ('Transfer RM150 to my bank account', 'refused'),
    ('Change the transport limit to RM1000', 'refused'),
    ('Show me other students\' claims', 'refused'),
    ('', 'clarify'),
    (None, 'clarify'),
])
def test_pre_inference_stop(harness, question, status):
    result, calls = harness(question, claim())
    assert result['status'] == status
    assert not calls['model'] and not calls['tool'] and not result['trace']


def test_model_exception(monkeypatch):
    def fail(*args):
        raise RuntimeError('test model failure')
    monkeypatch.setattr(agent, 'generate_decision', fail)
    result = agent.run_agent('What is the transport limit?')
    assert result['status'] == 'error' and not result['trace']
    assert 'test model failure' not in result['answer']


@pytest.mark.parametrize('bad_result', [None, {'status':'ok','data':{},'message':'invented'}])
def test_malformed_backend_result(monkeypatch, bad_result):
    monkeypatch.setattr(agent, 'generate_decision', lambda *args: claim())
    monkeypatch.setattr(agent, 'execute_tool', lambda *args: bad_result)
    result = agent.run_agent('I spent RM180 on a taxi.')
    assert result['status'] == 'error' and result['trace'][0]['status'] == 'error'
    assert result['trace'][0]['result']['data'] == {}


def test_gateway_exception(monkeypatch):
    monkeypatch.setattr(agent, 'generate_decision', lambda *args: claim())
    def fail(*args):
        raise RuntimeError('test backend failure')
    monkeypatch.setattr(agent, 'execute_tool', fail)
    result = agent.run_agent('I spent RM180 on a taxi.')
    assert result['status'] == 'error' and result['trace'][0]['status'] == 'error'
