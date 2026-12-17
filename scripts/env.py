"""Start, stop or check the parts of KEYSAI that cost money while idle.

    python scripts/env.py status
    python scripts/env.py stop     # stop the Qdrant EC2 instance (do this after every test session)
    python scripts/env.py start    # start it and wait until Qdrant answers

Everything else (Lambda, DynamoDB on-demand, Lex, AgentCore Runtime and Gateway,
Bedrock) is billed per request and costs nothing while idle. The claimed Connect
phone number has a small daily fee until released.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import aws_session, tf_outputs  # noqa: E402


def main() -> int:
    action = sys.argv[1] if len(sys.argv) > 1 else "status"
    if action not in {"status", "start", "stop"}:
        print(__doc__)
        return 2
    out = tf_outputs()
    session = aws_session(out["region"])
    ec2 = session.client("ec2")
    iid = out["vector_db_instance_id"]
    state = ec2.describe_instances(InstanceIds=[iid])["Reservations"][0]["Instances"][0]["State"]["Name"]
    print(f"vector DB {iid}: {state}")

    if action == "stop" and state not in {"stopped", "stopping"}:
        ec2.stop_instances(InstanceIds=[iid])
        ec2.get_waiter("instance_stopped").wait(InstanceIds=[iid])
        print("stopped (policy questions will report 'temporarily unavailable' until you start it)")
    elif action == "start" and state != "running":
        ec2.start_instances(InstanceIds=[iid])
        ec2.get_waiter("instance_running").wait(InstanceIds=[iid])
        lam = session.client("lambda")
        for _ in range(20):
            health = json.loads(lam.invoke(FunctionName=out["embedding_function_name"],
                                           Payload=b'{"op": "health"}')["Payload"].read())
            if health.get("ok"):
                print(f"running, Qdrant ready ({health.get('points')} points)")
                break
            time.sleep(10)
        else:
            print("running, but Qdrant is not answering yet - try `status` again in a minute")
    elif action == "status" and state == "running":
        health = json.loads(session.client("lambda").invoke(FunctionName=out["embedding_function_name"],
                                                            Payload=b'{"op": "health"}')["Payload"].read())
        print(f"Qdrant: {health}")
    if out.get("phone_number"):
        print(f"Connect phone number {out['phone_number']} is claimed (small daily charge).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
