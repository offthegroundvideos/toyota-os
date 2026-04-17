import http.server
import socketserver
import os
PORT = 8010
os.chdir(r"C:\toyota-os")
Handler = http.server.SimpleHTTPRequestHandler
with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
    httpd.serve_forever()
