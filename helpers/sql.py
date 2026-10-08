"""SQL pieces shared by every page, so each page asks the database the same way."""

# Sale times are stored as UTC but are really the shop's local clock time,
# so read them "AT TIME ZONE 'UTC'" to get the shop time back unchanged.
SALE_TIME = "(s.sale_at AT TIME ZONE 'UTC')"

# The chosen period, for any query that names the sales table "s"
IN_PERIOD = f"{SALE_TIME}::date BETWEEN :start AND :end"
WHERE = f"{IN_PERIOD} AND s.branch_source_id = ANY(:branch_ids)"

# The same number of days just before it, for comparisons
IN_PREVIOUS = f"{SALE_TIME}::date BETWEEN :prev_start AND :prev_end AND s.branch_source_id = ANY(:branch_ids)"


def make_ask(conn, f):
    """Return an ask(sql) function that fills in the chosen period and branch.

    Answers are cached for 10 minutes. Pass start/end to ask about other dates.
    """

    def ask(sql, start=None, end=None, **extra):
        params = {
            "start": start or f.start,
            "end": end or f.end,
            "prev_start": f.prev_start,
            "prev_end": f.prev_end,
            "branch_ids": f.branch_ids,
            **extra,
        }
        return conn.query(sql, params=params, ttl=600)

    return ask
