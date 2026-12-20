import { PGlite } from '@electric-sql/pglite';
import { postgis } from '@electric-sql/pglite-postgis';
import { pgcrypto } from '@electric-sql/pglite/contrib/pgcrypto';
import { readFileSync, readdirSync } from 'node:fs';

const db = new PGlite({ extensions: { postgis, pgcrypto } });
const read = (p) => readFileSync('supabase/' + p, 'utf8');
try {
  await db.exec(`
 create role anon; create role authenticated;
 create schema auth; create schema storage;
 create table auth.users(id uuid primary key,email text,raw_user_meta_data jsonb);
 create function auth.uid() returns uuid language sql stable as $$
 select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
 create table storage.buckets(id text primary key,name text,public boolean);
 create table storage.objects(bucket_id text, name text, owner uuid);
 alter table storage.objects enable row level security;
 create function storage.foldername(text) returns text[] language sql as $$select string_to_array($1,'/')$$;
 grant usage on schema auth,storage,public to authenticated,anon;
 grant all on storage.objects to authenticated,anon;
 alter default privileges in schema public grant all on tables to anon,authenticated;
`);
  for (const f of readdirSync('supabase/migrations')
    .filter((f) => f.endsWith('.sql'))
    .sort()) {
    console.log(f);
    await db.exec(read('migrations/' + f));
  }
  await db.exec(read('test_rls.sql'));
  console.log('Role suite passed');
  const { places } = JSON.parse(readFileSync('mobile/src/features/map/replay.json', 'utf8'));
  const params = [];
  const statement = read('seed/upsert.sql').replace(/%\((\w+)\)s/g, (_, field) => '$' + params.push(field));
  const seed = async () => {
    for (const place of places) {
      const row = { ...place, osm_id: 'test/' + place.id };
      await db.query(
        statement,
        params.map((k) => row[k]),
      );
    }
  };
  await seed();
  await db.exec(`
insert into auth.users(id) values ('a0000000-0000-0000-0000-000000000001'),('a0000000-0000-0000-0000-000000000002');
update profiles set role='authority' where id='a0000000-0000-0000-0000-000000000002';
set role authenticated;
set request.jwt.claim.sub='a0000000-0000-0000-0000-000000000001';
insert into problem_reports(user_id,category,location,photo_url)
values(auth.uid(),'Pothole','POINT(74.55 13.99)','report-private/' || auth.uid()::text || '/photo.jpg');
insert into storage.objects(bucket_id,name) values('report-private',auth.uid()::text || '/photo.jpg');
insert into interactions(user_id,place_id,interaction_type) select auth.uid(),id,'favorite' from places;
insert into interactions(user_id,place_id,interaction_type) select auth.uid(),id,'favorite' from places;
reset role;
`);
  await seed();
  const check = async (sql) => {
    const res = await db.query(sql);
    if (res.rows[0].ok !== true) throw new Error(sql);
  };
  await check('select count(*)=6 as ok from places');
  await check('select count(*)=6 as ok from interactions join places on places.id=interactions.place_id');
  await check("select count(*)=1 as ok from search_places('KSRTC',13.99,74.55)");
  await db.exec("set role authenticated; set request.jwt.claim.sub='a0000000-0000-0000-0000-000000000002'");
  await check('select count(*)=1 as ok from storage.objects');
  await db.exec("update problem_reports set status='in_progress'; update problem_reports set status='fixed'");
  await db.exec("set request.jwt.claim.sub='a0000000-0000-0000-0000-000000000001'");
  await check("select array_agg(status order by id)=array['reported','in_progress','fixed'] as ok from report_status_history");
  await db.exec("set request.jwt.claim.sub='a0000000-0000-0000-0000-000000000003'");
  await check('select count(*)=0 as ok from storage.objects');
  await check('select count(*)=0 as ok from report_status_history');
  console.log('Repeated seed, search, favourite retry, references and media isolation passed');
} catch (e) {
  console.error(
    e.message,
    e.detail,
    e.where,
    e.query?.slice(Math.max(0, e.position - 110), Number(e.position) + 90),
  );
  process.exitCode = 1;
} finally {
  await db.close();
}
