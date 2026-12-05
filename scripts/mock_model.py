import json


def make_mock(config, shell_tool, fixture):
    def reply(payload, turn):
        assert payload["model"] == config["model"], "model id"
        assert payload["max_completion_tokens"] <= config["max_completion_tokens"], "token ceiling"
        assert payload["stream_options"] == {"include_usage": True}, "usage setting"
        assert all(payload.get(key) == value for key, value in config["request_overrides"].items()), "thinking settings"
        tools = {tool["function"]["name"] for tool in payload["tools"]}
        assert tools == {"read", "edit", "write", shell_tool}, "tool allowlist"
        messages = payload["messages"]
        assert any(message["role"] == "user" and "发运对账交接包" in str(message["content"])
                   for message in messages), "user prompt"
        results = {message["tool_call_id"]: str(message["content"])
                   for message in messages if message["role"] == "tool"}

        match turn:
            case 1:
                calls = [("read", {"path": "inputs/review-note.md"})]
            case 2:
                assert "10:15:00Z" in results["call_1_0"], "read result"
                command = "Get-ChildItem -Name inputs" if shell_tool == "powershell" else "ls inputs"
                calls = [(shell_tool, {"command": command})]
            case 3:
                assert "dispatch.csv" in results["call_2_0"], "shell result"
                calls = [("write", {"path": f"out/{name}", "content": content})
                         for name, content in fixture.items()]
            case 4:
                assert {"call_3_0", "call_3_1"} <= results.keys(), "write results"
                calls = []
            case _:
                raise ValueError("unexpected mock turn")

        delta = {"role": "assistant"}
        if calls:
            delta["tool_calls"] = [
                {"index": index, "id": f"call_{turn}_{index}", "type": "function",
                 "function": {"name": name, "arguments": json.dumps(arguments)}}
                for index, (name, arguments) in enumerate(calls)
            ]
        else:
            delta["content"] = "模拟运行结束，已写入两项产物。"
        base = {"id": f"mock-{turn}", "object": "chat.completion.chunk", "created": 0,
                "model": config["model"]}
        responses = [
            {**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
            {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if calls else "stop"}]},
            {**base, "choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
        ]
        return [*(f"data: {json.dumps(response)}\n\n".encode() for response in responses), b"data: [DONE]\n\n"]

    return reply
