# Rock–Paper–Scissors–Plus AI Referee (Google ADK)

## Overview
This project implements a minimal AI referee chatbot for the game **Rock–Paper–Scissors–Plus**, built using **Google ADK**.  
The chatbot enforces all game rules, tracks state across turns, and provides clear round-by-round feedback in a conversational (CLI/chat-style) interface.

The solution is intentionally simple and focuses on:
- Correctness of logic
- Explicit state modeling
- Clean separation between agent orchestration and game logic
- Proper usage of ADK tools

---

## Game Rules
- The game runs for **3 rounds total**
- Valid moves: `rock`, `paper`, `scissors`, `bomb`
- **Bomb beats all moves**, but each player may use it **only once**
- `bomb` vs `bomb` results in a draw
- **Invalid input wastes the round**
- After 3 rounds, the game ends automatically

---

## State Model
Game state is stored in `ctx.session.state` and persists across turns.

### State Fields
- `phase`: `"start" | "playing" | "over"`
- `round`: current round number (1–3)
- `user_score`: integer score of the user
- `bot_score`: integer score of the bot
- `user_bomb`: whether the user has used the bomb
- `bot_bomb`: whether the bot has used the bomb

No database, file storage, or external APIs are used.

---

## Agent and Tool Design

### Agent (`RPSPlusReferee`)
The agent is responsible for:
- Interpreting user input
- Orchestrating ADK tool calls
- Managing the game flow
- Generating user-facing responses

The agent **does not directly implement game logic or mutate state**.

---

### ADK Tools
Explicit ADK tools are used to separate concerns clearly:

1. **`validate_move`**
   - Extracts and validates the user’s move
   - Enforces the “bomb can be used only once” rule
   - Handles invalid inputs (invalid input wastes the round)

2. **`resolve_round`**
   - Selects the bot’s move
   - Determines the round winner and explanation
   - Computes score and bomb-usage deltas

3. **`update_game_state`**
   - Applies all state mutations
   - Advances the round counter
   - Automatically ends the game after 3 rounds

This ensures clean separation between:
- Intent understanding
- Game logic
- State mutation

---

## Game Flow
1. Agent initializes missing state fields
2. Rules are explained in **≤ 5 lines**
3. User submits a move
4. Tools validate the move and resolve the round
5. State is updated using `state_delta`
6. Agent displays:
   - Round number
   - Moves played
   - Winner and explanation
   - Current score
7. After round 3, the game ends automatically and shows the final result

---

## Tradeoffs
- The bot’s strategy is intentionally simple (random with constraints) to keep the logic deterministic and easy to reason about.
- Natural-language understanding is minimal, focusing on rule enforcement rather than conversational depth.

---

## Future Improvements
With more time, the system could be extended with:
- Smarter bot strategies
- Multi-agent design (referee + strategist)
- Richer natural-language intent handling
- Replay or audit log of completed games

---
### Prerequisites
- Python installed
- Google ADK installed and available in the environment

## Install Google ADK 
pip install google-adk

## How to Run
adk run .

### Folder Structure
```text
project_folder/
├── agent.py
└── README.md
