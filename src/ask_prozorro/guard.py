import sqlglot
from sqlglot import exp

FORBIDDEN_FUNCTIONS = ("ai_", "http_", "read_files", "remote_query", "secret", "java_method", "reflect", "try_reflect", "vector_search")


class UnsafeQuery(ValueError):
    pass


def check_division(tree):
    for node in tree.find_all(exp.EQ, exp.In, exp.Like):
        if not any(column.name.lower() == "cpv_division" for column in node.find_all(exp.Column)):
            continue
        for literal in node.find_all(exp.Literal):
            if len(literal.this.rstrip("%")) > 2:
                code = literal.this.rstrip("%")
                raise UnsafeQuery(f"cpv_division holds only two digits. Use cpv_code LIKE '{code}%' instead")


def sample_sql(query, tables):
    tree = sqlglot.parse_one(query, read="databricks")
    found = list(tree.find_all(exp.Table))
    if not isinstance(tree, exp.Select) or tree.find(exp.CTE, exp.Subquery) or len(found) != 1:
        return None
    if found[0].name.lower() not in tables:
        return None
    title = "title" if found[0].name.lower() != "tenders_ua" else "buyer_name AS title"
    sample = exp.select("tender_code", title, dialect="databricks").from_(found[0].copy())
    if tree.args.get("where"):
        sample.set("where", tree.args["where"].copy())
    return sample.limit(5).sql(dialect="databricks")


def guard_sql(query, catalog, schema, tables, max_rows=100):
    try:
        statements = [s for s in sqlglot.parse(query, read="databricks") if s is not None]
    except sqlglot.errors.SqlglotError as error:
        raise UnsafeQuery(f"Query could not be parsed: {error}") from error
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise UnsafeQuery("Only a single SELECT statement is allowed")
    tree = statements[0]
    if tree.find(exp.Insert, exp.Update, exp.Delete, exp.Merge, exp.Create, exp.Drop, exp.Command):
        raise UnsafeQuery("Only read queries are allowed")
    for function in tree.find_all(exp.Func):
        name = (function.name if isinstance(function, exp.Anonymous) else function.sql_name()).lower()
        if name.startswith(FORBIDDEN_FUNCTIONS):
            raise UnsafeQuery(f"Function {name} is not allowed")
    check_division(tree)
    aliases = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise UnsafeQuery("Table functions are not allowed")
        name = table.name.lower()
        if name in aliases and not table.db:
            continue
        if name not in tables or (table.db and table.db.lower() != schema) or (table.catalog and table.catalog.lower() != catalog):
            raise UnsafeQuery(f"Table {table.sql()} is not available. Use: {', '.join(sorted(tables))}")
        table.set("db", exp.to_identifier(schema))
        table.set("catalog", exp.to_identifier(catalog))
    return f"SELECT * FROM (\n{tree.sql(dialect='databricks', pretty=True)}\n) LIMIT {max_rows}"
