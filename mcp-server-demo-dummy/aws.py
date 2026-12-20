import re
import sys

import boto3

REGION = "ap-south-1"  # Replace with your AWS region
ec2 = boto3.client("ec2", region_name=REGION)

INSTANCE_ID_RE = re.compile(r"^i-[0-9a-f]{8,17}$")


def list_instances():
    """Return a list of all EC2 instances in the region."""
    instances = []
    # Use a paginator in case there are many instances
    paginator = ec2.get_paginator("describe_instances")
    for page in paginator.paginate():
        for reservation in page["Reservations"]:
            for instance in reservation["Instances"]:
                name = next(
                    (t["Value"] for t in instance.get("Tags", []) if t["Key"] == "Name"),
                    "",
                )
                instances.append({
                    "id": instance["InstanceId"],
                    "name": name,
                    "type": instance["InstanceType"],
                    "state": instance["State"]["Name"],
                    "public_ip": instance.get("PublicIpAddress", "N/A"),
                })
    return instances


def delete_instance(instance_id):
    """Terminate (permanently delete) exactly one EC2 instance by its ID."""
    instance_id = instance_id.strip()
    if not INSTANCE_ID_RE.match(instance_id):
        raise ValueError(f"'{instance_id}' is not a valid instance ID (expected i-xxxxxxxx)")

    # Raises an error if the instance doesn't exist
    ec2.describe_instances(InstanceIds=[instance_id])

    resp = ec2.terminate_instances(InstanceIds=[instance_id])
    change = resp["TerminatingInstances"][0]
    return change["PreviousState"]["Name"], change["CurrentState"]["Name"]


def print_instances():
    instances = list_instances()
    if not instances:
        print(f"No instances found in {REGION}")
    for i in instances:
        print(
            f"ID: {i['id']} | Name: {i['name'] or '-'} | Type: {i['type']} | "
            f"State: {i['state']} | Public IP: {i['public_ip']}"
        )


if __name__ == "__main__":
    # Usage:
    #   python aws.py                  -> list instances
    #   python aws.py list             -> list instances
    #   python aws.py delete i-0abc... -> terminate one instance (asks to confirm)
    args = sys.argv[1:]

    if not args or args[0] == "list":
        print_instances()
    elif args[0] == "delete" and len(args) == 2:
        target = args[1]
        answer = input(f"Type the instance ID again to terminate {target}: ")
        if answer.strip() != target:
            print("IDs don't match. Aborted.")
            sys.exit(1)
        before, after = delete_instance(target)
        print(f"{target}: {before} -> {after}")
    else:
        print("Usage: python aws.py [list] | python aws.py delete <instance-id>")
        sys.exit(1)
