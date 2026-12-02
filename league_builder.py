"""Entry point for the packaged Windows app (LeagueBuilder.exe): starts the app and opens it in the browser."""
import sys

from fmlib.app import run

if __name__ == "__main__":
    run("--no-browser" not in sys.argv)
