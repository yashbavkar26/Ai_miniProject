"""
Farming Game Backend Module
---------------------------
This module contains the core logic, state management, and AI definitions
for the Smart Farming Game. It defines crops, tracks environmental factors,
validates user actions, and provides AI recommendations based on minimax.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import random
from typing import Callable, Dict, List, Optional, Tuple


def clamp(value: int, lower: int = 0, upper: int = 100) -> int:
    """Helper method to constrain a metric (e.g., soil, water) within a min and max range."""
    return max(lower, min(upper, value))


@dataclass(frozen=True)
class Crop:
    """Represents a type of crop with its economic and environmental attributes."""
    name: str
    cost: int
    profit: int
    soil_impact: int
    water_usage: int


@dataclass
class GameState:
    """Holds the state of the farming environment and grid across turns."""
    soil: int = 70
    water: int = 70
    money: int = 100
    season: str = "Spring"
    turn_index: int = 0
    grid: List[List[Optional[str]]] = field(default_factory=list)


class FarmGame:
    """
    Core game controller orchestrating the farming logic.
    Manages grid limits, environmental constraints, actions, and the game loop.
    """
    GRID_SIZE = 4
    INITIAL_MONEY = 100
    ACTION_WATER_LIMIT = 60
    ACTION_FERTILIZER_LIMIT = 60
    ACTION_HARVEST_LIMIT = 45

    def __init__(self, seed: Optional[int] = None) -> None:
        # Initialize RNG, crops catalog, and core rules/mechanisms
        self.rng = random.Random(seed)
        self.crops = self._build_crop_catalog()
        self.pending_selections: List[str] = []
        
        # Hardcoded constraints representing crops that cannot be adjacent
        self.incompatible_pairs = {
            frozenset({"Rice", "Wheat"}),
            frozenset({"Sugarcane", "Cotton"}),
            frozenset({"Pulses", "Soybean"}),
            frozenset({"Maize", "Barley"}),
            frozenset({"Groundnut", "Vegetables"}),
        }
        self.seasons = ["Spring", "Summer", "Monsoon", "Drought"]
        
        # Environmental difficulty multipliers
        self.season_yield_multiplier = {
            "Spring": 1.0,
            "Summer": 0.95,
            "Monsoon": 1.15,
            "Drought": 0.65,
        }
        self.season_failure_probability = {
            "Spring": 0.05,
            "Summer": 0.08,
            "Monsoon": 0.04,
            "Drought": 0.28,
        }
        
        # Baseline start state
        self.state = GameState(grid=[[None for _ in range(self.GRID_SIZE)] for _ in range(self.GRID_SIZE)])

    @staticmethod
    def _build_crop_catalog() -> Dict[str, Crop]:
        crop_data = [
            Crop("Rice", 20, 55, -10, 18),
            Crop("Wheat", 18, 45, -6, 10),
            Crop("Pulses", 15, 40, 5, 6),
            Crop("Sugarcane", 35, 80, -12, 22),
            Crop("Maize", 18, 44, -5, 9),
            Crop("Cotton", 28, 70, -9, 15),
            Crop("Barley", 16, 38, -4, 8),
            Crop("Soybean", 17, 42, 4, 7),
            Crop("Groundnut", 20, 50, 3, 10),
            Crop("Vegetables", 14, 36, -2, 8),
        ]
        return {crop.name: crop for crop in crop_data}

    def reset(self) -> GameState:
        """Resets the game state back to the initial conditions."""
        # Re-initialize the grid to empty and clear selections
        self.state = GameState(grid=[[None for _ in range(self.GRID_SIZE)] for _ in range(self.GRID_SIZE)])
        self.pending_selections.clear()
        return self.state

    def record_crop_selection(self, crop_name: str, selected: bool) -> List[str]:
        """Adds or removes a crop from the pending selection queue."""
        if crop_name not in self.crops:
            raise ValueError(f"Unknown crop: {crop_name}")

        if selected:
            # Add to pending if it's not already there
            if crop_name not in self.pending_selections:
                self.pending_selections.append(crop_name)
        else:
            # Remove from pending if unselected
            if crop_name in self.pending_selections:
                self.pending_selections.remove(crop_name)

        return list(self.pending_selections)

    def consume_selected_crops(self) -> List[str]:
        """Returns the pending selections and clears the current list."""
        selected = list(self.pending_selections)
        self.pending_selections.clear()
        return selected

    def _grid_crop_name(self, row: int, col: int) -> Optional[str]:
        """Utility method to get the crop name at a specific grid position."""
        return self.state.grid[row][col]

    def plant_crop(self, row: int, col: int, crop_name: str, logger: Callable[[str], None] = print) -> Dict[str, object]:
        """
        Attempts to plant a specified crop in the grid.
        Applies costs and handles incompatibilities (where adjacent crops can kill each other).
        """
        # Validate grid and crop
        if crop_name not in self.crops:
            raise ValueError(f"Unknown crop: {crop_name}")
        if not (0 <= row < self.GRID_SIZE and 0 <= col < self.GRID_SIZE):
            raise ValueError("Grid position out of range")
        if self.state.grid[row][col] is not None:
            raise ValueError("Grid cell already occupied")

        crop = self.crops[crop_name]
        
        # Check adjacent cells for incompatible crops to enforce companion planting rules
        incompatible_neighbor = None
        incompatible_pos = None
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = row + dr, col + dc
            if 0 <= nr < self.GRID_SIZE and 0 <= nc < self.GRID_SIZE:
                neighbor_crop = self.state.grid[nr][nc]
                if neighbor_crop is not None:
                    # If this pair is forbidden, trigger the incompatible rule
                    if frozenset({crop_name, neighbor_crop}) in self.incompatible_pairs:
                        incompatible_neighbor = neighbor_crop
                        incompatible_pos = (nr, nc)
                        break

        # Deduct monetary cost and adjust environmental stats
        self.state.money -= crop.cost
        self.state.soil = clamp(self.state.soil + crop.soil_impact)
        self.state.water = clamp(self.state.water - crop.water_usage)
        self.state.grid[row][col] = crop.name

        logger(f"Planted {crop_name} at ({row}, {col})")

        if incompatible_neighbor and incompatible_pos:
            # Handle incompatible crops randomly picking one to survive
            if random.choice([True, False]):
                # New crop dies
                died_crop = crop_name
                self.state.grid[row][col] = None
                died_pos = (row, col)
                new_crop_survived = False
            else:
                # Neighbor crop dies
                died_crop = incompatible_neighbor
                nr, nc = incompatible_pos
                self.state.grid[nr][nc] = None
                died_pos = (nr, nc)
                new_crop_survived = True

            logger(f"DISASTER! {crop_name} was planted next to incompatible {incompatible_neighbor}!")
            logger(f"{died_crop} at {died_pos} died instantly as a result!")
            logger(f"Updated state: {self._format_state()}")
            return {
                "action": "plant",
                "crop": crop_name,
                "row": row,
                "col": col,
                "state": deepcopy(self.state),
                "disaster": True,
                "new_crop_survived": new_crop_survived,
                "died_pos": died_pos
            }

        logger(f"Updated state: {self._format_state()}")

        return {
            "action": "plant",
            "crop": crop_name,
            "row": row,
            "col": col,
            "state": deepcopy(self.state),
        }

    def perform_crop_action(
        self,
        row: int,
        col: int,
        action_name: str,
        elapsed_seconds: int,
        logger: Callable[[str], None] = print,
    ) -> Dict[str, object]:
        """
        Executes a timed action (water, fertilize, harvest) on a crop planted at row, col.
        Penalties or failures are calculated based on elapsed time limits.
        """
        if not (0 <= row < self.GRID_SIZE and 0 <= col < self.GRID_SIZE):
            raise ValueError("Grid position out of range")

        crop_name = self.state.grid[row][col]
        if crop_name is None:
            raise ValueError("No crop planted in the selected cell")

        crop = self.crops[crop_name]

        # Early check for dead crop condition on harvest timeout
        if action_name == "harvest" and elapsed_seconds > self.ACTION_HARVEST_LIMIT:
            return self.crop_dies(row, col, action_name, elapsed_seconds, logger)

        success, message = self._apply_timed_action_penalty(self.state, crop, action_name, elapsed_seconds)
        logger(message)

        # Clear the grid cell if harvest was successful
        if action_name == "harvest" and success:
            self.state.grid[row][col] = None
            logger(f"Crop harvested and cleared from ({row}, {col})")

        if not success and action_name in {"water", "fertilizer"}:
            logger(f"Crop stress increased for {crop_name}")

        return {
            "action": action_name,
            "crop": crop_name,
            "success": success,
            "message": message,
            "state": deepcopy(self.state),
        }

    def crop_dies(
        self,
        row: int,
        col: int,
        reason: str,
        elapsed_seconds: int,
        logger: Callable[[str], None] = print,
    ) -> Dict[str, object]:
        """Kills the crop, removes it from grid, and applies severe environmental/economic penalties to the game."""
        if not (0 <= row < self.GRID_SIZE and 0 <= col < self.GRID_SIZE):
            raise ValueError("Grid position out of range")

        crop_name = self.state.grid[row][col]
        if crop_name is None:
            return {"action": "death", "crop": None, "message": "No crop to kill", "state": deepcopy(self.state)}

        crop = self.crops[crop_name]
        self.state.grid[row][col] = None
        # Severe penalty for crop death
        self.state.money -= max(5, crop.cost // 2)
        self.state.soil = clamp(self.state.soil - 6)
        self.state.water = clamp(self.state.water - 6)

        message = f"Crop died: {crop_name} after missing {reason} at {elapsed_seconds}s"
        logger(message)
        logger(f"Updated state: {self._format_state()}")

        return {
            "action": "death",
            "crop": crop_name,
            "message": message,
            "state": deepcopy(self.state),
        }

    def advance_season(self, logger: Callable[[str], None] = print) -> Dict[str, object]:
        """Advances the turn index and season logic. Applies any season-specific random events."""
        self.state.turn_index += 1
        
        # Advance to the next season directly without repeating the same one
        current_idx = self.seasons.index(self.state.season)
        self.state.season = self.seasons[(current_idx + 1) % len(self.seasons)]
        
        event = self._apply_random_event(self.state)
        logger(f"Season advanced to {self.state.season}")
        logger(f"Event: {event}")
        logger(f"Updated state: {self._format_state()}")
        return {
            "season": self.state.season,
            "event": event,
            "state": deepcopy(self.state),
        }

    def current_season(self) -> str:
        """Determines the active season."""
        return self.state.season

    def classify_environment(self) -> str:
        """Categorizes the environment condition purely based on water levels."""
        if self.state.water < 30:
            return "Dry"
        if self.state.water > 70:
            return "Wet"
        return "Normal"

    def evaluate_state(self, state: Optional[GameState] = None) -> float:
        """Calculates a numeric weighting metric for GameState, heavily emphasizing soil and water."""
        active = state or self.state
        return (active.soil * 0.4) + (active.water * 0.3) + (active.money * 0.3)

    def _copy_state(self, state: GameState) -> GameState:
        """Quick internal copy method to clone GameState effectively."""
        return deepcopy(state)

    def _apply_crop_to_state(self, state: GameState, crop: Crop) -> None:
        """Applies a given crop's resources cost/impacts directly to a specific GameState copy."""
        state.money -= crop.cost
        state.soil = clamp(state.soil + crop.soil_impact)
        state.water = clamp(state.water - crop.water_usage)

    def _simulate_environment_event(self, state: GameState, event_name: str) -> GameState:
        """Handles the effect of external environment scenarios directly modifying the GameState clone."""
        next_state = self._copy_state(state)
        if event_name == "Rain":
            next_state.water = clamp(next_state.water + 20)
        elif event_name == "Drought":
            next_state.water = clamp(next_state.water - 25)
        return next_state

    def _minimax(self, state: GameState, depth: int, maximizing: bool, alpha: float, beta: float) -> float:
        if depth <= 0 or state.money <= 0 or state.soil <= 20 or state.water <= 0:
            return self.evaluate_state(state)

        if maximizing:
            best_score = float("-inf")
            for crop in self.crops.values():
                next_state = self._copy_state(state)
                self._apply_crop_to_state(next_state, crop)
                score = self._minimax(next_state, depth - 1, False, alpha, beta)
                best_score = max(best_score, score)
                alpha = max(alpha, best_score)
                if beta <= alpha:
                    break
            return best_score

        best_score = float("inf")
        for event_name in ("Rain", "Drought", "Normal"):
            next_state = self._simulate_environment_event(state, event_name)
            score = self._minimax(next_state, depth - 1, True, alpha, beta)
            best_score = min(best_score, score)
            beta = min(beta, best_score)
            if beta <= alpha:
                break
        return best_score

    def recommend_crop(self, depth: int = 3) -> Tuple[str, float]:
        search_depth = max(2, min(3, depth))
        best_crop = None
        best_score = float("-inf")
        season = self.current_season()

        for crop in self.crops.values():
            simulated = self._copy_state(self.state)
            simulated.season = season
            self._apply_crop_to_state(simulated, crop)
            score = self._minimax(simulated, search_depth - 1, False, float("-inf"), float("inf"))
            if score > best_score:
                best_score = score
                best_crop = crop.name

        return best_crop or "Rice", best_score

    def _random_event_for_state(self, state: GameState) -> str:
        environment = "Dry" if state.water < 30 else "Wet" if state.water > 70 else "Normal"
        season = state.season

        weights = {
            "Rain": 0.30,
            "Drought": 0.20,
            "Normal": 0.50,
        }
        if environment == "Dry":
            weights = {"Rain": 0.10, "Drought": 0.50, "Normal": 0.40}
        elif environment == "Wet":
            weights = {"Rain": 0.50, "Drought": 0.10, "Normal": 0.40}

        if season == "Drought":
            weights["Drought"] += 0.15
            weights["Rain"] = max(0.05, weights["Rain"] - 0.10)
            weights["Normal"] = max(0.10, weights["Normal"] - 0.05)

        choices = list(weights.keys())
        probabilities = list(weights.values())
        total = sum(probabilities)
        probabilities = [value / total for value in probabilities]
        return self.rng.choices(choices, probabilities, k=1)[0]

    def _apply_random_event(self, state: GameState) -> str:
        event = self._random_event_for_state(state)
        if event == "Rain":
            state.water = clamp(state.water + 20)
        elif event == "Drought":
            state.water = clamp(state.water - 25)
        return event

    def _apply_timed_action_penalty(self, state: GameState, crop: Crop, action_name: str, elapsed_seconds: int) -> Tuple[bool, str]:
        if action_name == "water":
            if elapsed_seconds > self.ACTION_WATER_LIMIT:
                state.soil = clamp(state.soil - 5)
                state.water = clamp(state.water - 5)
                return False, f"Watering missed at {elapsed_seconds}s"
            state.water = clamp(state.water + 8)
            return True, f"Watering completed in {elapsed_seconds}s"

        if action_name == "fertilizer":
            if elapsed_seconds > self.ACTION_FERTILIZER_LIMIT:
                state.soil = clamp(state.soil - 8)
                state.money -= 5
                return False, f"Fertilizer missed at {elapsed_seconds}s"
            state.soil = clamp(state.soil + 6)
            return True, f"Fertilizer applied in {elapsed_seconds}s"

        if elapsed_seconds > self.ACTION_HARVEST_LIMIT:
            state.money -= crop.cost // 2
            return False, f"Harvest missed at {elapsed_seconds}s"

        season_bonus = self.season_yield_multiplier[state.season]
        failure_chance = self.season_failure_probability[state.season]
        if self.rng.random() < failure_chance:
            state.money -= crop.cost
            state.soil = clamp(state.soil - 4)
            return False, f"Harvest failed in {state.season}"

        payout = int(crop.profit * season_bonus)
        state.money += payout
        return True, f"Harvest succeeded for +{payout}"

    def apply_timer_expiry(self, action_name: str, elapsed_seconds: int) -> str:
        if action_name == "water":
            self.state.soil = clamp(self.state.soil - 5)
            self.state.water = clamp(self.state.water - 5)
            return f"Watering timer expired at {elapsed_seconds}s"

        if action_name == "fertilizer":
            self.state.soil = clamp(self.state.soil - 8)
            self.state.money -= 5
            return f"Fertilizer timer expired at {elapsed_seconds}s"

        self.state.money -= 10
        self.state.soil = clamp(self.state.soil - 2)
        return f"Harvest timer expired at {elapsed_seconds}s"

    def render_minimax_tree(self, depth: int = 2, branch_limit: int = 3) -> str:
        search_depth = max(1, min(3, depth))
        branch_cap = max(1, min(5, branch_limit))
        lines = ["Minimax tree:"]

        def walk(state: GameState, remaining_depth: int, maximizing: bool, indent: int) -> float:
            prefix = "  " * indent
            if remaining_depth <= 0 or state.money <= 0 or state.soil <= 20 or state.water <= 0:
                score = self.evaluate_state(state)
                lines.append(f"{prefix}Leaf score={score:.2f} soil={state.soil} water={state.water} money={state.money}")
                return score

            if maximizing:
                lines.append(f"{prefix}Max node depth={remaining_depth}")
                best_score = float("-inf")
                for crop in list(self.crops.values())[:branch_cap]:
                    next_state = self._copy_state(state)
                    self._apply_crop_to_state(next_state, crop)
                    score = walk(next_state, remaining_depth - 1, False, indent + 1)
                    lines.append(f"{prefix}  Crop {crop.name} -> {score:.2f}")
                    best_score = max(best_score, score)
                lines.append(f"{prefix}Best max score={best_score:.2f}")
                return best_score

            lines.append(f"{prefix}Min node depth={remaining_depth}")
            best_score = float("inf")
            for event_name in ("Rain", "Drought", "Normal"):
                next_state = self._simulate_environment_event(state, event_name)
                score = walk(next_state, remaining_depth - 1, True, indent + 1)
                lines.append(f"{prefix}  Event {event_name} -> {score:.2f}")
                best_score = min(best_score, score)
            lines.append(f"{prefix}Best min score={best_score:.2f}")
            return best_score

        walk(self._copy_state(self.state), search_depth, True, 0)
        return "\n".join(lines)

    def _resolve_incompatibilities(self) -> Optional[str]:
        planted: List[Tuple[Tuple[int, int], str]] = []
        for row_index, row in enumerate(self.state.grid):
            for col_index, crop_name in enumerate(row):
                if crop_name:
                    planted.append(((row_index, col_index), crop_name))

        for index, (_, crop_name_a) in enumerate(planted):
            for _, crop_name_b in planted[index + 1 :]:
                if frozenset({crop_name_a, crop_name_b}) in self.incompatible_pairs:
                    failed_crop = self.rng.choice([crop_name_a, crop_name_b])
                    for row_index, row in enumerate(self.state.grid):
                        for col_index, cell_crop in enumerate(row):
                            if cell_crop == failed_crop:
                                self.state.grid[row_index][col_index] = None
                                self.state.money -= self.crops[failed_crop].cost + 10
                                self.state.soil = clamp(self.state.soil - 5)
                                self.state.water = clamp(self.state.water - 5)
                                return f"Compatibility conflict: {failed_crop} failed"
        return None

    def _format_state(self) -> str:
        return f"soil={self.state.soil}, water={self.state.water}, money={self.state.money}, season={self.state.season}"

    def play_turn(
        self,
        row: int,
        col: int,
        crop_name: str,
        water_delay: int = 0,
        fertilizer_delay: int = 0,
        harvest_delay: int = 0,
        logger: Callable[[str], None] = print,
    ) -> Dict[str, object]:
        if crop_name not in self.crops:
            raise ValueError(f"Unknown crop: {crop_name}")
        if not (0 <= row < self.GRID_SIZE and 0 <= col < self.GRID_SIZE):
            raise ValueError("Grid position out of range")

        self.state.season = self.current_season()
        suggested_crop, ai_score = self.recommend_crop(depth=3)
        logger(f"AI suggestion: {suggested_crop} (score={ai_score:.2f})")
        logger(f"Player choice: {crop_name} at ({row}, {col})")

        crop = self.crops[crop_name]
        self.state.money -= crop.cost
        self.state.soil = clamp(self.state.soil + crop.soil_impact)
        self.state.water = clamp(self.state.water - crop.water_usage)
        self.state.grid[row][col] = crop.name

        water_ok, water_message = self._apply_timed_action_penalty(self.state, crop, "water", water_delay)
        fertilizer_ok, fertilizer_message = self._apply_timed_action_penalty(self.state, crop, "fertilizer", fertilizer_delay)
        harvest_ok, harvest_message = self._apply_timed_action_penalty(self.state, crop, "harvest", harvest_delay)

        logger(f"Time action: {water_message}")
        logger(f"Time action: {fertilizer_message}")
        logger(f"Time action: {harvest_message}")

        event = self._apply_random_event(self.state)
        logger(f"Event: {event}")

        conflict_message = self._resolve_incompatibilities()
        if conflict_message:
            logger(f"Event: {conflict_message}")

        self.state.soil = clamp(self.state.soil)
        self.state.water = clamp(self.state.water)
        self.state.turn_index += 1
        logger(f"Updated state: {self._format_state()}")

        return {
            "ai_suggestion": suggested_crop,
            "ai_score": ai_score,
            "player_choice": crop_name,
            "water_ok": water_ok,
            "fertilizer_ok": fertilizer_ok,
            "harvest_ok": harvest_ok,
            "event": event,
            "conflict": conflict_message,
            "state": deepcopy(self.state),
        }

    def has_won(self) -> bool:
        all_seasons_complete = self.state.turn_index >= self.GRID_SIZE * self.GRID_SIZE
        return all_seasons_complete and self.state.money > self.INITIAL_MONEY

    def has_lost(self) -> bool:
        return self.state.money <= 0 or self.state.soil <= 20 or self.state.water <= 0

    def game_result(self) -> str:
        if self.has_lost():
            return "lose"
        if self.has_won():
            return "win"
        return "ongoing"


def run_demo(seed: int = 7) -> FarmGame:
    game = FarmGame(seed=seed)
    demo_choices = [
        "Rice",
        "Wheat",
        "Pulses",
        "Sugarcane",
        "Maize",
        "Cotton",
        "Barley",
        "Soybean",
        "Groundnut",
        "Vegetables",
        "Rice",
        "Pulses",
        "Maize",
        "Cotton",
        "Barley",
        "Vegetables",
    ]

    for turn_index, crop_name in enumerate(demo_choices):
        row, col = divmod(turn_index, FarmGame.GRID_SIZE)
        game.play_turn(
            row=row,
            col=col,
            crop_name=crop_name,
            water_delay=40 + (turn_index % 3) * 10,
            fertilizer_delay=30 + (turn_index % 2) * 35,
            harvest_delay=35 + (turn_index % 4) * 5,
        )
        if game.game_result() != "ongoing":
            break

    return game


if __name__ == "__main__":
    result = run_demo()
    print(f"Final result: {result.game_result()}")