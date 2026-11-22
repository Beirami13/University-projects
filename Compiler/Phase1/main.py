import sys

try:
    import gui
except ImportError as exc:
    print(f"Tkinter is required to run the UI: {exc}")
    sys.exit(1)

if __name__ == "__main__":
    gui.run()
