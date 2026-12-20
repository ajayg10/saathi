import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boto3.dynamodb.conditions import Attr

from app.core.config import get_settings
from app.db.dynamodb import get_table
from app.modules.saathi.services.checkin_workflow_service import _ACTIVE_SESSION_STATUSES, expire_if_stale


def main(apply: bool) -> None:
    table = get_table(get_settings())
    kwargs = {"FilterExpression": Attr("entity_type").eq("CHECKIN_SESSION") & Attr("status").is_in(list(_ACTIVE_SESSION_STATUSES))}
    stuck = []
    while True:
        page = table.scan(**kwargs)
        stuck.extend(page["Items"])
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
    expired = 0
    for item in stuck:
        print(f"{item['session_id']}  {item.get('profile_name', '')}  {item['status']}  updated {item.get('updated_at')}")
        if apply and expire_if_stale(table, item):
            expired += 1
    print(f"{len(stuck)} active session(s) found; {expired} expired." if apply else f"{len(stuck)} active session(s) found. Run with --apply to expire those older than 10 minutes.")


if __name__ == "__main__":
    main("--apply" in sys.argv)
