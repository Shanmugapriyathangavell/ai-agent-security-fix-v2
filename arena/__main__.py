import sys
import webbrowser

from .server import serve

numbers = [arg for arg in sys.argv[1:] if arg.isdigit()]
port = int(numbers[0]) if numbers else 8000
if "--no-browser" not in sys.argv:
    webbrowser.open(f"http://127.0.0.1:{port}")
serve(port)
