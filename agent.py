from __future__ import annotations

import random
import re
from typing import AsyncGenerator, Dict, Optional

from google.adk.agents.base_agent import BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

RPS_BEATS = {"rock": "scissors", "scissors": "paper", "paper": "rock"}
MOVE_RE = re.compile(r"\b(rock|paper|scissors|bomb)\b", re.IGNORECASE)


def _content_text(c: Optional[types.Content]) -> str:
    if not c or not getattr(c, "parts", None):
        return ""
    return " ".join(getattr(p, "text", "") for p in c.parts if getattr(p, "text", None)).strip()


# --- tools ---
def validate_move(user_text: str, user_bomb_used: bool) -> Dict:
    m = MOVE_RE.search((user_text or "").strip())
    if not m:
        return {"valid": False, "move": None, "message": "No valid move found."}

    move = m.group(1).lower()
    if move == "bomb" and user_bomb_used:
        return {"valid": False, "move": None, "message": "Bomb already used."}

    return {"valid": True, "move": move, "message": "OK"}


def resolve_round(user_move: str, bot_bomb_used: bool) -> Dict:
    # Random bot strategy with a small chance to use bomb (only once).
    if (not bot_bomb_used) and random.random() < 0.15:
        bot_move = "bomb"
    else:
        bot_move = random.choice(["rock", "paper", "scissors"])

    if user_move == "bomb" and bot_move == "bomb":
        winner, reason = "Draw", "bomb vs bomb"
    elif user_move == "bomb":
        winner, reason = "User", "bomb beats everything"
    elif bot_move == "bomb":
        winner, reason = "Bot", "bomb beats everything"
    elif user_move == bot_move:
        winner, reason = "Draw", "same move"
    elif RPS_BEATS[user_move] == bot_move:
        winner, reason = "User", f"{user_move} beats {bot_move}"
    else:
        winner, reason = "Bot", f"{bot_move} beats {user_move}"

    return {
        "bot_move": bot_move,
        "winner": winner,
        "reason": reason,
        "delta": {
            "user_score_add": 1 if winner == "User" else 0,
            "bot_score_add": 1 if winner == "Bot" else 0,
            "user_bomb_used_now": user_move == "bomb",
            "bot_bomb_used_now": bot_move == "bomb",
        },
    }


def update_game_state(state: Dict, *, wasted_round: bool, round_result: Optional[Dict]) -> Dict:
    current_round = int(state["round"])
    delta: Dict = {}

    if not wasted_round:
        d = round_result["delta"]  # type: ignore[index]
        if d["user_score_add"]:
            delta["user_score"] = int(state["user_score"]) + d["user_score_add"]
        if d["bot_score_add"]:
            delta["bot_score"] = int(state["bot_score"]) + d["bot_score_add"]
        if d["user_bomb_used_now"]:
            delta["user_bomb"] = True
        if d["bot_bomb_used_now"]:
            delta["bot_bomb"] = True

    # Every turn consumes a round (including invalid input)
    next_round = current_round + 1
    delta["round"] = next_round

    # End automatically after 3 rounds total
    if next_round > 3:
        delta["phase"] = "over"

    return delta


class RPSPlusReferee(BaseAgent):
    name: str = "rps_plus_referee"
    description: str = "Rock–Paper–Scissors–Plus referee"

    def _say(self, text: str) -> Event:
        return Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=text)]),
        )

    def _init_state_delta(self, state: Dict) -> Dict:
        defaults = {
            "phase": "start",
            "round": 1,
            "user_score": 0,
            "bot_score": 0,
            "user_bomb": False,
            "bot_bomb": False,
        }
        return {k: v for k, v in defaults.items() if k not in state}

    def _final_text(self, state: Dict) -> str:
        footer = "\n\nType `restart` to play again. (To quit, use Ctrl+C.)"
        if state["user_score"] > state["bot_score"]:
            return "\n\nFinal Result: User wins ✅" + footer
        if state["bot_score"] > state["user_score"]:
            return "\n\nFinal Result: Bot wins ✅" + footer
        return "\n\nFinal Result: Draw 🤝" + footer

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        state = ctx.session.state

        init_delta = self._init_state_delta(state)
        if init_delta:
            yield Event(author=self.name, actions=EventActions(state_delta=init_delta))
            state.update(init_delta)

        user_text = _content_text(ctx.user_content)
        text_lower = user_text.lower().strip()

        # Start -> show rules and enter playing phase
        if state["phase"] == "start":
            yield Event(author=self.name, actions=EventActions(state_delta={"phase": "playing"}))
            state["phase"] = "playing"

            # Rules in <= 5 lines (title + 4 lines)
            rules = (
                "Rock–Paper–Scissors–Plus\n"
                "1) 3 rounds total.\n"
                "2) Moves: rock/paper/scissors/bomb (bomb once each).\n"
                "3) Bomb beats all; bomb vs bomb = draw.\n"
                "4) Invalid input wastes the round.\n"
                "Send your move for Round 1."
            )
            yield self._say(rules)
            return

        # Game over state
        if state["phase"] == "over":
            if text_lower == "restart":
                reset = {
                    "phase": "start",
                    "round": 1,
                    "user_score": 0,
                    "bot_score": 0,
                    "user_bomb": False,
                    "bot_bomb": False,
                }
                yield Event(author=self.name, actions=EventActions(state_delta=reset))
                state.update(reset)
                yield self._say("Game reset. Send any message to see rules and start again.")
                return

            yield self._say("Game already finished. Type `restart` to play again. (To quit, use Ctrl+C.)")
            return

        # Playing
        current_round = int(state["round"])

        v = validate_move(user_text, bool(state["user_bomb"]))
        if not v["valid"]:
            # Invalid input wastes the round
            delta = update_game_state(state, wasted_round=True, round_result=None)
            yield Event(author=self.name, actions=EventActions(state_delta=delta))
            state.update(delta)

            msg = (
                f"Round {current_round}:\n"
                f"- You: invalid\n"
                f"- Bot: (not played)\n"
                f"- Winner: none (round wasted)\n"
                f"- Reason: {v['message']}\n"
                f"Score: You {state['user_score']} - {state['bot_score']} Bot"
            )
            msg += self._final_text(state) if state["phase"] == "over" else "\n\nEnter your move for the next round."
            yield self._say(msg)
            return

        user_move = v["move"]
        rr = resolve_round(user_move, bool(state["bot_bomb"]))

        delta = update_game_state(state, wasted_round=False, round_result=rr)
        yield Event(author=self.name, actions=EventActions(state_delta=delta))
        state.update(delta)

        msg = (
            f"Round {current_round}:\n"
            f"- You: {user_move}\n"
            f"- Bot: {rr['bot_move']}\n"
            f"- Winner: {rr['winner']} ({rr['reason']})\n"
            f"Score: You {state['user_score']} - {state['bot_score']} Bot"
        )
        msg += self._final_text(state) if state["phase"] == "over" else "\n\nEnter your move for the next round."
        yield self._say(msg)


root_agent = RPSPlusReferee()
