"""Preview the MCP lesson widget locally with a minimal host."""

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.resources import files

from simbridge.mcp_server import execute


def preview_page(question):
    result = execute("solve_question", {"question": question})
    if result.get("status") != "solved":
        raise ValueError(f"Question could not be solved: {result.get('status')}")
    widget = files("simbridge").joinpath("mcp_widget.html").read_text(encoding="utf-8")
    payload = json.dumps({"structuredContent": result}).replace("<", "\\u003c")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>SimBridge widget preview</title></head><body style="margin:0">
<iframe id="lesson" title="SimBridge lesson" style="width:100%;height:650px;border:0"
srcdoc="{html.escape(widget, quote=True)}"></iframe>
<script>
const frame=document.getElementById('lesson'), result={payload};
window.addEventListener('message',event=>{{
 if(event.source!==frame.contentWindow)return;
 const m=event.data;
 if(m.method==='ui/initialize'){{
  frame.contentWindow.postMessage({{jsonrpc:'2.0',id:m.id,result:{{}}}},'*');
  frame.contentWindow.postMessage({{jsonrpc:'2.0',method:'ui/notifications/tool-result',params:result}},'*');
 }}
}});
</script></body></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--question", default="A ball is dropped from 20 m. How long until it hits the ground?")
    args = parser.parse_args()
    page = preview_page(args.question).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page)

    print(f"Preview at http://127.0.0.1:{args.port}", flush=True)
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
