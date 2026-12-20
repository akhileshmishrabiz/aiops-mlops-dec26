"""Very small AWS MCP server.

Tools:
  - list_ec2_instances
  - terminate_ec2_instance   (exact instance ID + confirmation required)
  - list_s3_objects          (in the configured bucket)
  - upload_file_to_s3        (to the configured bucket)

Config (env vars):
  S3_BUCKET    bucket name used by the S3 tools   (change later)
  AWS_REGION   region, default us-east-1
  AWS_PROFILE  optional, picked up by boto3 automatically
"""

import os
import re

import boto3
from mcp.server.mcpserver import MCPServer

S3_BUCKET = os.environ.get("S3_BUCKET", "my-demo-bucket-change-me")
REGION = os.environ.get("AWS_REGION", "us-east-1")

mcp = MCPServer("aws-demo")
ec2 = boto3.client("ec2", region_name=REGION)
s3 = boto3.client("s3", region_name=REGION)

INSTANCE_ID_RE = re.compile(r"^i-[0-9a-f]{8,17}$")


@mcp.tool()
def list_ec2_instances() -> list[dict]:
    """List all EC2 instances in the configured region (id, name, state, type, IPs)."""
    out = []
    for page in ec2.get_paginator("describe_instances").paginate():
        for res in page["Reservations"]:
            for i in res["Instances"]:
                name = next((t["Value"] for t in i.get("Tags", []) if t["Key"] == "Name"), "")
                out.append({
                    "instance_id": i["InstanceId"],
                    "name": name,
                    "state": i["State"]["Name"],
                    "type": i["InstanceType"],
                    "private_ip": i.get("PrivateIpAddress"),
                    "public_ip": i.get("PublicIpAddress"),
                    "launch_time": i["LaunchTime"].isoformat(),
                })
    return out


@mcp.tool()
def terminate_ec2_instance(instance_id: str, confirm_instance_id: str) -> str:
    """Terminate (permanently delete) ONE EC2 instance.

    Safety: you must pass the exact instance ID twice -- `instance_id` and
    `confirm_instance_id` must match exactly. Always ask the user to confirm
    the exact ID before calling this. No wildcards, names, or lists.
    """
    instance_id = instance_id.strip()
    if not INSTANCE_ID_RE.match(instance_id):
        return f"Refused: '{instance_id}' is not a valid EC2 instance ID (expected i-xxxxxxxx)."
    if instance_id != confirm_instance_id.strip():
        return "Refused: instance_id and confirm_instance_id do not match."

    # Make sure it actually exists before terminating.
    try:
        ec2.describe_instances(InstanceIds=[instance_id])
    except Exception as e:
        return f"Refused: could not find {instance_id}: {e}"

    resp = ec2.terminate_instances(InstanceIds=[instance_id])
    ch = resp["TerminatingInstances"][0]
    return f"{instance_id}: {ch['PreviousState']['Name']} -> {ch['CurrentState']['Name']}"


@mcp.tool()
def list_s3_objects(prefix: str = "", max_items: int = 100) -> dict:
    """List objects in the configured S3 bucket, optionally filtered by prefix."""
    items = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=S3_BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            items.append({
                "key": obj["Key"],
                "size_bytes": obj["Size"],
                "last_modified": obj["LastModified"].isoformat(),
            })
            if len(items) >= max_items:
                return {"bucket": S3_BUCKET, "objects": items, "truncated": True}
    return {"bucket": S3_BUCKET, "objects": items, "truncated": False}


@mcp.tool()
def upload_file_to_s3(local_path: str, key: str = "") -> str:
    """Upload a local file to the configured S3 bucket.

    local_path: absolute path of the file on this machine.
    key: object key in the bucket (defaults to the file name).
    """
    path = os.path.expanduser(local_path)
    if not os.path.isfile(path):
        return f"Error: file not found: {path}"
    key = key or os.path.basename(path)
    s3.upload_file(path, S3_BUCKET, key)
    return f"Uploaded {path} -> s3://{S3_BUCKET}/{key}"


if __name__ == "__main__":
    mcp.run()  # stdio transport
