"""
Main Entry Point
----------------
This script serves as the entry point for the Smart Farming Game.
It supports two modes of execution:
1. UI Mode (default): Launches the Tkinter graphical user interface.
2. Demo Mode (--demo): Runs a headless backend simulation of the game.
"""

from __future__ import annotations

import argparse
import tkinter as tk

from farming_game import run_demo
from ui import launch_app


if __name__ == "__main__":
    # Initialize argument parser for command line options to configure execution mode
    parser = argparse.ArgumentParser(description="Farming simulation game")
    # Add a flag to run the game in headless demo mode (useful for testing or no-display environments)
    parser.add_argument("--demo", action="store_true", help="Run the backend demo instead of the UI")
    args = parser.parse_args()

    if args.demo:
        # User requested demo mode, run the game in headless demo mode using the farming_game module
        game = run_demo()
        print(f"Game finished: {game.game_result()}")
    else:
        # Attempt to launch the Tkinter GUI (Default Behavior)
        try:
            launch_app()
        except tk.TclError:
            # Catch Tkinter errors (e.g., when running in a headless environment without an X server)
            # Fallback to headless demo mode if GUI cannot be initialized
            print("Tkinter UI could not start in this environment. Running the scripted demo instead.")
            game = run_demo()
            print(f"Game finished: {game.game_result()}")