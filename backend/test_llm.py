"""Run `python test_llm.py` for offline checks, or `python test_llm.py live` to call the real Gemini API."""
import sys
import llm_service as llm

def offline_tests():
    # 1. parsing
    assert llm.parse_json('{"a": 1}') == {"a": 1}
    assert llm.parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.parse_json('Sure! Here it is: {"a": 1} Hope that helps') == {"a": 1}
    for bad in ["no json here", "[1, 2]", '{"a": }']:
        try: llm.parse_json(bad); raise SystemExit(f"should fail: {bad}")
        except llm.LLMError: pass
    # 2. validation
    ok = llm.validate_reply({"decision": "COUNTER", "offer": {"price": 45000}, "message": "How about 45k?"})
    assert ok["decision"] == "counter" and ok["reasoning"] == ""
    for bad in [{"decision": "maybe", "message": "x"},
                {"decision": "counter", "offer": {}, "message": "x"},
                {"decision": "accept", "offer": {"p": 1}, "message": ""},
                {"decision": "accept", "offer": "bad", "message": "x"}]:
        try: llm.validate_reply(bad); raise SystemExit(f"should fail: {bad}")
        except llm.LLMError: pass
    # 3. retry on invalid reply, with a fake Gemini call
    answers = iter(["not json", '{"decision":"accept","offer":{"price":44000},"message":"Deal."}'])
    llm.call_gemini = lambda *a, **k: next(answers)
    assert llm.get_agent_reply("prompt")["decision"] == "accept"
    # 4. safe version never raises
    llm.call_gemini = lambda *a, **k: "still not json"
    assert "error" in llm.get_agent_reply_safe("prompt")
    print("Offline tests passed.")

def live_test():
    reply = llm.get_agent_reply(
        'You are a buyer negotiating laptop prices. The seller offers $58000. Your target is $40000, limit $50000. '
        'Reply as JSON with keys decision, offer (price), message, reasoning.',
        system_instruction="You are a negotiation agent. Reply with JSON only.")
    print(reply)
    from token_tracker import tracker
    print(tracker.report())

if __name__ == "__main__":
    live_test() if "live" in sys.argv else offline_tests()
