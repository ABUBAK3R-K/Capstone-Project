-- Existing public URLs and rows remain intact. New media is private.
insert into storage.buckets(id,name,public) values ('report-private','report-private',false);
create policy "Upload own civic photo" on storage.objects for insert to authenticated
with check (bucket_id='report-private' and split_part(name,'/',1)=auth.uid()::text);
create policy "Read civic photo" on storage.objects for select to authenticated
using (bucket_id='report-private' and (split_part(name,'/',1)=auth.uid()::text
  or exists(select 1 from public.profiles where id=auth.uid() and role in ('admin','authority'))));

-- Serialize retries without deleting historical duplicate rows.
create function public.guard_cityguide_retry() returns trigger language plpgsql
set search_path = public, pg_temp as $$
begin
  if tg_table_name='interactions' then
    if new.interaction_type in ('favorite','visit') then
      perform pg_advisory_xact_lock(hashtextextended(new.user_id::text || new.place_id::text,0));
      if exists(select 1 from interactions where user_id=new.user_id and place_id=new.place_id
          and interaction_type=new.interaction_type) then return null; end if;
    end if;
  else
    perform pg_advisory_xact_lock(hashtextextended(new.customer_id::text || new.service_id::text,1));
    if exists(select 1 from bookings where customer_id=new.customer_id and service_id=new.service_id
        and ((new.order_group_id is not null and order_group_id=new.order_group_id)
        or (new.service_type='appointment' and requested_time=new.requested_time
          and status in ('pending','confirmed')))) then
      raise exception 'Booking already submitted. Check My bookings.' using errcode='23505';
    end if;
  end if;
  return new;
end $$;
create trigger guard_marks before insert on public.interactions for each row execute function public.guard_cityguide_retry();
create trigger guard_bookings before insert on public.bookings for each row execute function public.guard_cityguide_retry();

-- Keep a history of actual transitions. Do not infer dates for older reports.
create table public.report_status_history (
  id bigint generated always as identity primary key,
  report_id uuid not null references public.problem_reports(id) on delete cascade,
  status text not null,
  changed_at timestamptz not null default clock_timestamp()
);
create index report_history_report_idx on public.report_status_history(report_id,changed_at);
alter table public.report_status_history enable row level security;
revoke all on public.report_status_history from anon,authenticated;
grant select on public.report_status_history to authenticated;
create policy "History follows report visibility" on public.report_status_history
for select to authenticated using (
  exists(select 1 from public.problem_reports r where r.id=report_id)
);
create function public.capture_report_status() returns trigger language plpgsql
security definer set search_path = '' as $$
begin
  if new.status is not null and (tg_op='INSERT' or old.status is distinct from new.status) then
    insert into public.report_status_history(report_id,status) values(new.id,new.status);
  end if;
  return new;
end $$;
revoke all on function public.capture_report_status() from public;
create trigger capture_report_status after insert or update of status on public.problem_reports
for each row execute function public.capture_report_status();
