# aws-demo MCP server

A tiny MCP server (Python, stdio) that lets Claude:

| Tool | What it does |
|---|---|
| `list_ec2_instances` | Lists EC2 instances in the region (id, name, state, type, IPs) |
| `terminate_ec2_instance` | Terminates **one** instance. Needs the exact ID twice (`instance_id` + `confirm_instance_id`) and refuses anything that isn't a valid `i-…` ID |
| `list_s3_objects` | Lists objects in the configured bucket (optional `prefix`) |
| `upload_file_to_s3` | Uploads a local file to the configured bucket (optional `key`) |

## 1. Prerequisites

- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Python 3.11+ (uv will fetch it if needed)
- Working AWS credentials (`aws configure` or a named profile). Check with:
  ```bash
  aws sts get-caller-identity
  ```

IAM permissions needed: `ec2:DescribeInstances`, `ec2:TerminateInstances`, `s3:ListBucket`, `s3:PutObject` on your bucket.

## 2. Install

```bash
cd /Users/akhilesh/projects/aiops-mlops-dec26/mcp-server-demo-dummy
uv sync
```

## 3. Configuration (env vars)

| Var | Default | Notes |
|---|---|---|
| `S3_BUCKET` | `my-demo-bucket-change-me` | **Set your bucket name here** |
| `AWS_REGION` | `us-east-1` | Region for EC2 + S3 |
| `AWS_PROFILE` | *(default profile)* | Optional named profile from `~/.aws` |

You pass these in the Claude config below, so no code edits needed when you change the bucket.

## 4. Use with Claude Code (CLI)

```bash
claude mcp add aws-demo \
  --scope user \
  -e S3_BUCKET=your-bucket-name \
  -e AWS_REGION=us-east-1 \
  -- uv --directory /Users/akhilesh/projects/aiops-mlops-dec26/mcp-server-demo-dummy run server.py
```

- `--scope user` makes it available in every project. Drop it (default `local`) to only use it in the current folder, or use `--scope project` to write a shared `.mcp.json`.
- Add `-e AWS_PROFILE=myprofile` if you don't use the default profile.

Verify:

```bash
claude mcp list          # should show aws-demo ... ✓ Connected
```

Inside a `claude` session, run `/mcp` to see the server and its tools. Then just ask:

- "list my ec2 instances"
- "terminate instance i-0123456789abcdef0"
- "list files in my s3 bucket under logs/"
- "upload ~/Desktop/report.pdf to s3 as reports/report.pdf"

Claude Code asks for your permission before every tool call, so termination never happens silently.

Change the bucket later:

```bash
claude mcp remove aws-demo --scope user
# then re-run the `claude mcp add` command with the new S3_BUCKET
```

## 5. Use with Claude Desktop

1. Open **Claude Desktop → Settings → Developer → Edit Config**. This opens
   `~/Library/Application Support/Claude/claude_desktop_config.json`.
2. Add (merge into existing `mcpServers` if you already have some):

```json
{
  "mcpServers": {
    "aws-demo": {
      "command": "/Users/akhilesh/.local/bin/uv",
      "args": [
        "--directory",
        "/Users/akhilesh/projects/aiops-mlops-dec26/mcp-server-demo-dummy",
        "run",
        "server.py"
      ],
      "env": {
        "S3_BUCKET": "your-bucket-name",
        "AWS_REGION": "us-east-1"
      }
    }
  }
}
```

   Use the **full path** to `uv` (`which uv`): Desktop doesn't load your shell `PATH`.
3. Fully quit Claude Desktop (⌘Q) and reopen it.
4. In a chat, click the tools/connectors icon. `aws-demo` should be listed with 4 tools.

Logs if it doesn't show up: `~/Library/Logs/Claude/mcp-server-aws-demo.log`

## 6. Quick local test (optional)

```bash
# opens the MCP Inspector in your browser
npx @modelcontextprotocol/inspector uv run server.py
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `AuthFailure` / `could not validate credentials` | Your AWS keys are expired or wrong. Run `aws configure` (or `aws sso login --profile X`) and check with `aws sts get-caller-identity` |
| `NoSuchBucket` | Set `S3_BUCKET` to a bucket that exists in your account |
| Empty EC2 list | Wrong region. Set `AWS_REGION` |
| Server not showing in Desktop | Use the absolute `uv` path, then restart Desktop completely |

## Safety notes

- Termination is permanent. The tool only accepts a single exact instance ID, has to receive it twice, and checks that the instance exists first.
- Keep approval prompts on for `terminate_ec2_instance` (don't add it to auto-allow lists).
