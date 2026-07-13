#!/usr/bin/env python3
"""
Bedrock SME Docs Search Server
Serves the search page locally. Handles port conflicts gracefully.

Usage: python3 serve.py [PORT]
Default port: 8889. Falls back to 8890, 9000, 9001 if busy.
"""

import http.server
import socketserver
import os
import sys
import webbrowser

DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(DIR)

PORTS = [int(sys.argv[1])] if len(sys.argv) > 1 else [8889, 8890, 9000, 9001, 9999]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Suppress request logging noise."""
    def log_message(self, format, *args):
        pass  # Silent - less noise during exam


class ReusableServer(socketserver.TCPServer):
    allow_reuse_address = True


def main():
    for port in PORTS:
        try:
            httpd = ReusableServer(("", port), QuietHandler)
            url = f"http://localhost:{port}/search.html"
            print(f"🔍 Bedrock SME Docs Search")
            print(f"   ✅ Ready at: {url}")
            print(f"   📁 Serving: {DIR}")
            print(f"   Press Ctrl+C to stop\n")
            
            # Auto-open in browser
            webbrowser.open(url)
            
            httpd.serve_forever()
        except OSError as e:
            if "Address already in use" in str(e):
                if port == PORTS[-1]:
                    print(f"❌ All ports busy ({PORTS}). Kill existing servers or specify a port:")
                    print(f"   python3 serve.py 9999")
                    sys.exit(1)
                continue
            raise
        except KeyboardInterrupt:
            print("\n👋 Stopped.")
            sys.exit(0)


if __name__ == "__main__":
    main()
