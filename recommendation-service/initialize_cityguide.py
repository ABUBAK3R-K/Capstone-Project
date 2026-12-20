"""First boot of the dedicated CityGuide Render service only."""
import csv
import os
from pathlib import Path
from urllib.parse import urlsplit

import psycopg2

REF = "awxjvjfpzxbhqfghbbor"
ROOT = Path(__file__).parent / "supabase"


def initialize(cur):
    cur.execute("select pg_advisory_xact_lock(1357913579)")
    cur.execute("select to_regclass('cityguide_internal.initialized_v12')")
    if cur.fetchone()[0]:
        print("CityGuide v12 already initialized")
        return
    cur.execute("""
        select exists(select from pg_class where relnamespace='public'::regnamespace
                      and relkind in ('r','p','v','m','f','S'))
            or exists(select from pg_proc p where pronamespace='public'::regnamespace
                      and not (p.proname='rls_auto_enable'
                          and p.prorettype='event_trigger'::regtype
                          and exists(select from pg_event_trigger e where e.evtfoid=p.oid
                                     and e.evtname='ensure_rls' and e.evtevent='ddl_command_end'
                                     and e.evtenabled='O')))
            or exists(select from auth.users)
            or exists(select from storage.buckets)
            or exists(select from storage.objects)
            or exists(select from pg_namespace where nspname not in
              ('public','auth','storage','extensions','graphql','graphql_public',
               'information_schema','net','realtime','_realtime','supabase_functions',
               'supabase_migrations','vault','pgbouncer','pgsodium','pgsodium_masks',
               'cron','pgmq','pgmq_public') and nspname not like 'pg_%'
               and exists(select from pg_class where relnamespace=pg_namespace.oid
                           and relkind in ('r','p','f','m')))
    """)
    if cur.fetchone()[0]:
        raise SystemExit("Existing data or schema detected. No initialization performed.")
    print("Empty project confirmed")
    cur.execute("set local search_path=public,extensions")
    files = sorted((ROOT / "migrations").glob("*.sql"))
    if [f.name[:3] for f in files] != [f"{n:03d}" for n in range(1, 13)]:
        raise SystemExit("Unexpected migration set")
    for file in files:
        print(file.name)
        cur.execute(file.read_text(encoding="utf-8"))
    with (ROOT / "seed/bhatkal-taluk-200.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 200:
        raise SystemExit("Unexpected catalogue size")
    cur.executemany("""
        insert into public.places(id,name,category,subcategory,address,location,source,description)
        values (%(id)s,%(name)s,%(category)s,%(subtype)s,%(locality)s,
          ST_SetSRID(ST_MakePoint(%(longitude)s::float,%(latitude)s::float),4326),
          'overture_preview','Unverified listing from Overture Maps. Confirm details before visiting.')
    """, rows)
    cur.execute("create schema cityguide_internal")
    cur.execute("create table cityguide_internal.initialized_v12 as select now() as installed_at")


def main():
    url = os.environ["DATABASE_URL"].strip()
    target = urlsplit(url)
    if (target.hostname != "aws-1-eu-west-1.pooler.supabase.com"
            or target.username != "postgres." + REF or target.port != 5432
            or target.path != "/postgres" or target.query or target.fragment
            or os.environ["SUPABASE_URL"].rstrip("/") != f"https://{REF}.supabase.co"):
        raise SystemExit("Unexpected Supabase target. Check the session pooler and API URLs.")
    try:
        with psycopg2.connect(url, sslmode="require", connect_timeout=15) as conn:
            with conn.cursor() as cur:
                initialize(cur)
        print("CityGuide database ready")
    except psycopg2.Error as error:
        raise SystemExit(f"Database setup failed: {type(error).__name__} {error.pgcode}") from None


if __name__ == "__main__":
    main()
