"""Steps to run once after `terraform apply` (safe to re-run).

    python scripts/post_deploy.py              # all steps
    python scripts/post_deploy.py --only index # one step: seed | vectordb | index | lex-policy | traces | smoke

1. seed        load test tenants, leases, payments and maintenance requests into DynamoDB
2. vectordb    start the Qdrant EC2 instance if stopped and wait until Qdrant answers
3. index       chunk the six policy documents, embed them with the self-hosted model and load Qdrant
4. lex-policy  make sure the Lex bot alias allows the Connect instance to call it
5. traces      turn on CloudWatch Transaction Search so AgentCore and Lambda traces are searchable
6. smoke       one policy search and one text turn through Lex -> agent
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import ROOT, aws_session, die, tf_outputs  # noqa: E402

sys.path.insert(0, str(ROOT / "layer4-rag" / "embedding-service"))


def invoke(lambda_client, name: str, payload: dict) -> dict:
    resp = lambda_client.invoke(FunctionName=name, Payload=json.dumps(payload).encode())
    body = json.loads(resp["Payload"].read() or b"{}")
    if resp.get("FunctionError"):
        die(f"{name} failed: {body}")
    return body


def step_seed(out, session):
    subprocess.run([sys.executable, str(ROOT / "data" / "seed_data.py")], check=True)


def step_vectordb(out, session):
    ec2 = session.client("ec2")
    iid = out["vector_db_instance_id"]
    state = ec2.describe_instances(InstanceIds=[iid])["Reservations"][0]["Instances"][0]["State"]["Name"]
    if state == "stopped":
        print(f"  starting {iid}")
        ec2.start_instances(InstanceIds=[iid])
    if state != "running":
        ec2.get_waiter("instance_running").wait(InstanceIds=[iid])
    lam = session.client("lambda")
    deadline = time.time() + 600
    while time.time() < deadline:
        health = invoke(lam, out["embedding_function_name"], {"op": "health"})
        if health.get("ok"):
            print(f"  Qdrant {health.get('qdrant_version')} ready, collection points: {health.get('points')}")
            return
        print("  waiting for Qdrant (first boot installs Docker, about 2-3 minutes)...")
        time.sleep(20)
    die("Qdrant did not become reachable. Check the instance with SSM Session Manager: sudo docker logs qdrant")


def step_index(out, session):
    from chunking import load_documents
    from lexical import tokenize

    chunks = [c.to_dict() for c in load_documents(ROOT / "layer4-rag" / "documents")]
    avg_tokens = sum(len(tokenize(c["text"])) for c in chunks) / len(chunks)
    lam = session.client("lambda")
    total = 0
    for start in range(0, len(chunks), 20):
        batch = chunks[start:start + 20]
        result = invoke(lam, out["embedding_function_name"],
                        {"op": "index", "recreate": start == 0, "chunks": batch, "avg_tokens": avg_tokens})
        if not result.get("ok"):
            die(f"indexing failed: {result}")
        total += result["indexed"]
        print(f"  indexed {total}/{len(chunks)} chunks (Qdrant points: {result.get('points')})")
    docs = sorted({c["doc_id"] for c in chunks})
    print(f"  {len(docs)} documents: {', '.join(docs)}")


def step_lex_policy(out, session):
    lex = session.client("lexv2-models")
    alias_arn, instance_arn = out["lex_bot_alias_arn"], out["connect_instance_arn"]
    revision, statements = None, []
    try:
        policy = lex.describe_resource_policy(resourceArn=alias_arn)
        revision = policy.get("revisionId")
        statements = json.loads(policy.get("policy") or "{}").get("Statement", [])
    except lex.exceptions.ResourceNotFoundException:
        pass
    if any("connect.amazonaws.com" in json.dumps(s.get("Principal", {})) for s in statements):
        print("  Lex alias already allows Amazon Connect")
        return
    kwargs = dict(
        resourceArn=alias_arn,
        statementId="AllowKeystoneLivingConnect",
        effect="Allow",
        principal=[{"service": "connect.amazonaws.com"}],
        action=["lex:RecognizeText", "lex:StartConversation"],
        condition={"ArnEquals": {"AWS:SourceArn": instance_arn}, "StringEquals": {"AWS:SourceAccount": out["account_id"]}},
    )
    if revision:
        kwargs["expectedRevisionId"] = revision
    lex.create_resource_policy_statement(**kwargs)
    print("  added resource policy: Connect may call the Lex alias")


def step_traces(out, session):
    xray = session.client("xray")
    if xray.get_trace_segment_destination().get("Destination") == "CloudWatchLogs":
        print("  Transaction Search already enabled")
        return
    acct, region = out["account_id"], out["region"]
    session.client("logs").put_resource_policy(policyName="KEYSAI-TransactionSearch", policyDocument=json.dumps({
        "Version": "2012-10-17",
        "Statement": [{
            "Sid": "TransactionSearchXRayAccess",
            "Effect": "Allow",
            "Principal": {"Service": "xray.amazonaws.com"},
            "Action": "logs:PutLogEvents",
            "Resource": [f"arn:aws:logs:{region}:{acct}:log-group:aws/spans:*",
                         f"arn:aws:logs:{region}:{acct}:log-group:/aws/application-signals/data:*"],
            "Condition": {"ArnLike": {"aws:SourceArn": f"arn:aws:xray:{region}:{acct}:*"},
                          "StringEquals": {"aws:SourceAccount": acct}},
        }],
    }))
    xray.update_trace_segment_destination(Destination="CloudWatchLogs")
    print("  CloudWatch Transaction Search enabled (spans go to the aws/spans log group)")


def step_smoke(out, session):
    lam = session.client("lambda")
    search = invoke(lam, out["embedding_function_name"], {"op": "search", "query": "How much is the late fee?", "top_k": 1})
    print(f"  search_policies -> {search.get('results', [{}])[0].get('document') if search.get('ok') else search}")
    lex = session.client("lexv2-runtime")
    resp = lex.recognize_text(botId=out["lex_bot_id"], botAliasId=out["lex_bot_alias_id"], localeId=out["lex_locale_id"],
                              sessionId=str(uuid.uuid4()), text="Hi, what are the quiet hours on weekends?",
                              sessionState={"sessionAttributes": {"channel": "smoke-test"}})
    print("  KEYSAI -> " + " ".join(m.get("content", "") for m in resp.get("messages", [])))


STEPS = {"seed": step_seed, "vectordb": step_vectordb, "index": step_index,
         "lex-policy": step_lex_policy, "traces": step_traces, "smoke": step_smoke}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=list(STEPS))
    args = parser.parse_args()
    out = tf_outputs()
    session = aws_session(out["region"])
    for name, fn in STEPS.items():
        if args.only and name != args.only:
            continue
        print(f"\n== {name}")
        fn(out, session)
    if not args.only:
        print("\nDone.")
        print(f"  Phone number:   {out.get('phone_number') or '(not claimed)'}")
        print(f"  Connect admin:  {out['connect_access_url']}  (use 'Log in for emergency access' from the Connect console)")
        print("  Confirm the SNS subscription email so alarms reach you.")
        print("  Stop the vector DB when you finish testing: python scripts/env.py stop")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
