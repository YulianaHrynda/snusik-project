import argparse

from databricks.sdk import WorkspaceClient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("app_name")
    parser.add_argument("warehouse_id")
    parser.add_argument("--catalog", default="workspace")
    parser.add_argument("--schema", default="prozorro_gold")
    args = parser.parse_args()
    client = WorkspaceClient()
    principal = client.apps.get(args.app_name).service_principal_client_id
    for statement in (
        f"GRANT USE CATALOG ON CATALOG {args.catalog} TO `{principal}`",
        f"GRANT USE SCHEMA, SELECT, READ VOLUME ON SCHEMA {args.catalog}.{args.schema} TO `{principal}`",
    ):
        response = client.statement_execution.execute_statement(
            statement=statement, warehouse_id=args.warehouse_id, wait_timeout="50s"
        )
        print(response.status.state.value, statement)


if __name__ == "__main__":
    main()
