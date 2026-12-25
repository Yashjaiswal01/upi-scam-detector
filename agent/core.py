"""The agent loop: the model asks for tools, we run them, and it finishes with a checked verdict."""
import json
import os
import time

from . import prompts, tools

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
MAX_TURNS = 5


class AgentError(RuntimeError):
    """Something the user should be told about, without a traceback."""


class APIFailure(AgentError):
    """The API refused or stayed busy. This says nothing about the message."""


def make_client():
    if not os.environ.get("GEMINI_API_KEY"):
        raise AgentError("Set GEMINI_API_KEY first. See agent/README.md.")
    from google import genai
    return genai.Client()


def ask(client, retries=5, **request):
    """One API call. Waits and retries when rate limited or when the server has a problem."""
    for attempt in range(retries):
        try:
            return client.interactions.create(**request)
        except Exception as e:
            code = getattr(e, "status_code", None) or getattr(e, "code", None)
            if code is None:
                raise
            if code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise APIFailure(f"Gemini API error {code}: {e}") from e
            time.sleep(5 * 2 ** attempt)


def check_verdict(v, message):
    """Returns a list of problems. Quotes must really be in the message, which catches made-up evidence."""
    missing = [k for k in prompts.SUBMIT["parameters"]["required"] if k not in v]
    if missing:
        return [f"Missing fields: {', '.join(missing)}."]
    problems = []
    if v["verdict"] not in prompts.VERDICTS:
        problems.append(f"verdict must be one of {prompts.VERDICTS}.")
    if v["tactic"] not in prompts.TACTICS:
        problems.append(f"tactic must be one of {prompts.TACTICS}.")
    if not isinstance(v["evidence"], list) or not all(isinstance(q, str) for q in v["evidence"]):
        return problems + ["evidence must be a list of strings."]
    flat = " ".join(message.split()).lower()
    problems += [f"This quote is not in the message: {q!r}." for q in v["evidence"] if " ".join(q.split()).lower() not in flat]
    if v["verdict"] != "genuine" and not any(q.strip() for q in v["evidence"]):
        problems.append("Quote at least one part of the message as evidence.")
    return problems


def run_tool(name, args, message):
    if name == "check_link":
        return tools.check_link(str(args["url"]))
    if name == "score_with_classifier":
        found = tools.classify([message])[0]
        return {"score": round(found["score"], 2), "tactics": found["tactics"]}
    raise ValueError(f"Unknown tool: {name}")


def investigate(message, client, variant="agent", model=MODEL):
    setup = prompts.VARIANTS[variant]
    masked = tools.mask(message)
    examples = tools.similar_messages(message) if setup["examples"] else []
    history = [{"type": "user_input", "content": [{"type": "text", "text": prompts.user_prompt(masked, examples)}]}]
    trace, tokens, corrections = [], 0, 0

    for turn in range(MAX_TURNS):
        last = turn == MAX_TURNS - 1
        choice = {"allowed_tools": {"mode": "any", "tools": ["submit_verdict"]}} if last else "any"
        reply = ask(client, model=model, store=False, input=history,
                    system_instruction=prompts.SYSTEM + (prompts.TOOL_HELP if setup["tools"] else ""),
                    tools=setup["tools"] + [prompts.SUBMIT], generation_config={"tool_choice": choice})
        tokens += getattr(reply.usage, "total_tokens", None) or 0
        steps = reply.steps or []
        # The API keeps nothing (store=False), so the model's own steps go back exactly as they came.
        history += [s.model_dump(mode="json", by_alias=True, exclude_none=True) for s in steps]
        calls = [s for s in steps if s.type == "function_call"]
        if not calls:
            history.append({"type": "user_input", "content": [{"type": "text", "text": "Finish by calling submit_verdict."}]})
            continue

        for call in calls:
            args, failed = dict(call.arguments or {}), False
            if call.name == "submit_verdict":
                problems = check_verdict(args, masked)
                if not problems:
                    return {**args, "trace": trace, "turns": turn + 1, "tokens": tokens, "corrections": corrections}
                corrections += 1
                failed, result = True, {"error": " ".join(problems) + " Fix this and call submit_verdict again."}
            else:
                try:
                    result = run_tool(call.name, args, message)
                except Exception as e:  # the model can recover from a failed tool
                    failed, result = True, {"error": str(e)}
                trace.append({"tool": call.name, "arguments": args, "result": result})
            history.append({"type": "function_result", "name": call.name, "call_id": call.id, "is_error": failed,
                            "result": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]})
    raise AgentError(f"No valid verdict after {MAX_TURNS} turns.")
