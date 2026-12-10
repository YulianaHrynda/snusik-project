from ask_prozorro.agent import Agent, Answer, flatten, language_of


def test_language_of():
    assert language_of("Скільки тендерів reporting було у 2025 році?") == "Ukrainian"
    assert language_of("How many tenders in Lviv (Львів)?") == "English"


def test_flatten_drops_reasoning():
    assert flatten([{"type": "reasoning", "summary": []}, {"type": "text", "text": " ok "}]) == "ok"


def test_unsafe_sql_becomes_tool_error():
    agent = Agent(client=object(), warehouse_id="x")
    answer = Answer()
    call = {"function": {"name": "run_sql", "arguments": '{"query": "DROP TABLE tenders_ua"}'}}
    assert "error" in agent.call_tool(call, answer)
    assert answer.queries == []


def test_sample_tenders_become_sources():
    agent = Agent(client=object(), warehouse_id="x")
    agent.execute = lambda sql: (["supplier_name", "sample_tenders"], [["A", '["UA-2026-01-02-000003-a"]']])
    answer = Answer()
    agent.run_sql("SELECT * FROM wins_lviv", answer)
    assert answer.sources[0]["url"].endswith("UA-2026-01-02-000003-a")


def test_prompt_states_where_data_ends():
    agent = Agent(client=object(), warehouse_id="x")
    agent.execute = lambda sql: (["d"], [["2026-12-08"]])
    assert "The data ends on 2026-12-08" in agent.system_prompt()


def test_flatten_makes_tender_codes_copyable():
    assert flatten("UA‑2026‑01‑02‑000003‑a") == "UA-2026-01-02-000003-a"
