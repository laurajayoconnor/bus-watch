#!/usr/bin/env python3

from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

os.chdir('visualizer/public')

class MyHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()

print("Starting simple test server...")
print("Access at http://localhost:8080")

httpd = HTTPServer(('0.0.0.0', 8080), MyHandler)
httpd.serve_forever()