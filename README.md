# Farming Simulation Game

This project contains a Python backend plus a simple Tkinter frontend for an AI-assisted farming simulation game.

## Run the UI

```bash
python main.py
```

## Run the scripted demo

```bash
python main.py --demo
```

The UI shows the dashboard, crop buttons, AI recommendation, timers, event messages, and a turn-by-turn output panel.

## Controls

- Pick a crop on the left, then click a farm cell to plant it.
- Use Water, Fertilize, and Harvest on the selected crop cell.
- If a crop action timer reaches zero before you act, that crop dies and is removed from the grid.
- Click Next Season to advance weather and season state.

- Game state with soil, water, money, season, and a 4x4 grid
- Crop catalog for Rice, Wheat, Pulses, Sugarcane, Maize, Cotton, Barley, Soybean, Groundnut, and Vegetables
- Incompatible crop pair handling
- Minimax AI with alpha-beta pruning
- Environment simulation with water-based decision trees and random events
- Time-limited watering, fertilizer, and harvest actions
- Win/loss checks and step-by-step logging