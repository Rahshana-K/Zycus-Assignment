"""LLM-as-judge wrapper: turns a rubric + input + output into a 0-1 score
plus a short reasoning string. Thin wrapper over llm_client + judge_prompts
so run_eval.py doesn't need to know about prompt formatting.
"""
import logging

from llm_client import LLMClient
import judge_prompts as jp

logger = logging.getLogger(__name__)


def judge_task1(rubric: str, ticket_input: dict, system_output: dict) -> tuple:
    logger.debug("Building Task 1 judge prompt")
    client = LLMClient()
    user_prompt = jp.build_user_prompt(rubric, ticket_input, system_output)
    result = client.chat_json(jp.TASK1_JUDGE_SYSTEM, user_prompt)
    return float(result.get("score", 0.0)), str(result.get("reasoning", ""))


def judge_task2(rubric: str, source_input: dict, system_output: dict) -> tuple:
    logger.debug("Building Task 2 judge prompt")
    client = LLMClient()
    user_prompt = jp.build_user_prompt(rubric, source_input, system_output)
    result = client.chat_json(jp.TASK2_JUDGE_SYSTEM, user_prompt)
    return float(result.get("score", 0.0)), str(result.get("reasoning", ""))
