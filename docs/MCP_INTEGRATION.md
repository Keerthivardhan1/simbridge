# Connect SimBridge to AI clients

SimBridge exposes three MCP tools

- `solve_question` creates a worked 3D lesson from a supported mechanics question.
- `simulate` runs an explicit model with SI parameters.
- `capabilities` lists supported models and limits.

The optional MCP Apps widget provides playback, orbit, pan, zoom, guided
camera shots, timed captions and optional voice. Small objects are enlarged
for visibility. Voice depends on the host's browser capabilities. Text results
remain available in clients without the widget.

## Install and run locally

~~~bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[mcp]'
.venv/bin/python -m simbridge.mcp_server --transport http
~~~

The HTTP endpoint is `http://127.0.0.1:8787/mcp`. For a local stdio client,
run `.venv/bin/python -m simbridge.mcp_server`. Stdio writes protocol messages
to stdout, so avoid adding print statements there.

Preview the widget with a local sample host

~~~bash
.venv/bin/python examples/preview_mcp_widget.py
~~~

Open `http://127.0.0.1:8788`.

## ChatGPT

ChatGPT needs a reachable HTTPS MCP endpoint or an available Secure MCP Tunnel.
A local loopback URL alone cannot be connected from ChatGPT. Choose your
hosting environment and run the HTTP server there. Set its listening host
and port to match your platform. The endpoint path is `/mcp`.

1. Open [ChatGPT Plugins](https://chatgpt.com/plugins).
2. Select **Add** and **Add custom MCP server**.
3. Enter **SimBridge** and a description of the 3D mechanics lessons.
4. Enter the reachable server URL or select your available tunnel.
5. Follow the connection form, then select **Create as a plugin**.
6. Install it and select it with `@` in a new chat.

Try “A ball is dropped from 20 m. How long until it hits the ground?
Show the 3D motion and explain the solution.”

The expected answer is approximately 2.02 s with a PASS verification.
Check the widget, captions, camera controls and text answer in the host.
Availability depends on the ChatGPT account and workspace.

[OpenAI connection guide](https://developers.openai.com/plugins/deploy/connect-chatgpt)

## Codex

For a local installation, run from the project directory

~~~bash
codex mcp add simbridge -- "$PWD/.venv/bin/python" -m simbridge.mcp_server
codex mcp list
~~~

Start a new Codex session and ask it to use `solve_question`. This uses stdio.
The model can read the result even when its host does not display MCP Apps.

## Other MCP clients

For clients supporting local stdio, use the absolute path to your installed
Python interpreter in the client's MCP configuration. A typical configuration
looks like this

~~~json
{
  "mcpServers": {
    "simbridge": {
      "command": "/absolute/path/to/simbridge/.venv/bin/python",
      "args": ["-m", "simbridge.mcp_server"]
    }
  }
}
~~~

For clients supporting Streamable HTTP, use the deployed `/mcp` URL. Client
configuration and widget support vary by host. Claude and other model hosts
still need their own live integration tests.

## Portable plugin package

After obtaining your deployed HTTPS endpoint, generate a plugin folder

~~~bash
.venv/bin/python -m simbridge.plugin_package \
  --url https://YOUR-HOST/mcp --output /tmp/simbridge-plugin
~~~

The folder contains `plugin.json`, `mcp.json` and the mechanics skill. The
output directory must be new. Follow the host's plugin installation or
marketplace process. ChatGPT custom MCP registration is described above.

[OpenAI packaging guide](https://developers.openai.com/plugins/build/plugins)

## Verification

Run ordinary tests with

~~~bash
.venv/bin/python -m unittest discover -s tests -q
~~~

Run the optional protocol tests with

~~~bash
SIMBRIDGE_MCP_TESTS=1 .venv/bin/python -m unittest discover -s tests -p test_mcp_integration.py -v
~~~

These tests launch real MCP servers and use the official Python MCP client
over stdio and loopback HTTP. Client names in the tests are simulated client
identities. They do not establish a connection to those AI services.
The local widget preview uses a minimal mock MCP Apps host.

The Codex integration was also tested with a real Codex model session calling
`solve_question`. ChatGPT end-to-end verification requires a registered,
reachable connection and must be performed in ChatGPT.

## Deploy on Render

The repository includes `render.yaml` for a Render Blueprint. It uses a Free
web service for initial testing and installs only the MCP extra. The Python
version is pinned to the version family used for local testing.

1. Commit and push the project, including `render.yaml`, to a Git repository
   accessible to your Render account.
2. In the [Render Dashboard](https://dashboard.render.com/), select **New**,
   then **Blueprint**, and connect the repository.
3. Review the service settings and deploy.
4. Once the service is live, copy its `https://…onrender.com` address.
   The health endpoint is `/health` and the ChatGPT MCP URL is `/mcp`.
5. Enter the full HTTPS MCP URL in the ChatGPT connection form described above.

For manual setup, choose **Web Service** with Python and use the build and
start commands in `render.yaml`. Set `PYTHON_VERSION` to `3.12.11` and the
health check path to `/health`.

Render Free services spin down after 15 minutes of inactivity. The next request
can take about a minute while the service starts. This can affect the first
ChatGPT connection attempt. Wait for the service to wake and retry. Review
Render's current plan limits before selecting a paid instance.

[Render web services](https://render.com/docs/web-services) ·
[Render Free limits](https://render.com/docs/free)
