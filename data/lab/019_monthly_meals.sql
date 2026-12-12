-- Lab trial. Apply after account and canonical event migrations.
begin;

create table public.monthly_meal_logs (
  user_id uuid not null references auth.users(id) on delete cascade,
  event_id uuid not null,
  meal_day date not null,
  reference_won integer check (reference_won between 1 and 100000),
  primary key (user_id, event_id)
);

-- Reviewed comparable prices are maintained by the operator.
create table public.monthly_meal_values (
  event_id uuid primary key,
  reference_won integer not null check (reference_won between 1 and 100000),
  source_url text not null check (source_url ~ '^https://'),
  checked_on date not null
);

create table public.monthly_meal_groups (
  id uuid primary key default gen_random_uuid()
);

create table public.monthly_meal_members (
  user_id uuid primary key references auth.users(id) on delete cascade,
  group_id uuid not null references public.monthly_meal_groups(id),
  nickname text not null check (char_length(btrim(nickname)) between 1 and 20 and nickname !~ '[[:cntrl:]]')
);
create unique index monthly_meal_nicknames on public.monthly_meal_members (group_id, lower(nickname));

alter table public.monthly_meal_logs enable row level security;
alter table public.monthly_meal_values enable row level security;
alter table public.monthly_meal_groups enable row level security;
alter table public.monthly_meal_members enable row level security;
revoke all on public.monthly_meal_logs, public.monthly_meal_values,
  public.monthly_meal_groups, public.monthly_meal_members from public, anon, authenticated;

create function public.monthly_meals(
  p_month date, p_action text default 'read',
  p_event uuid default null, p_group uuid default null, p_nickname text default null
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  me uuid := auth.uid();
  today date := (now() at time zone 'Asia/Seoul')::date;
  this_month date := date_trunc('month', today)::date;
  until_month date := (p_month + interval '1 month')::date;
  my_group uuid;
  member_name text;
  event_day date;
  amount integer;
  own_rows jsonb;
  leaders jsonb;
begin
  if me is null then raise exception 'sign in first' using errcode = '28000'; end if;
  if p_month is null or p_month <> date_trunc('month', p_month)::date or
     p_month > this_month then
    raise exception 'invalid month' using errcode = '22023';
  end if;

  if p_action <> 'read' then
    -- Serialize mutations for each account, including data clearing.
    perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(me::text, 19));
  end if;
  select m.group_id, m.nickname into my_group, member_name
    from public.monthly_meal_members m where m.user_id = me;

  case p_action
    when 'record' then
      if not exists (select 1 from public.monthly_meal_logs where user_id = me and event_id = p_event) then
        select (e.event_start at time zone 'Asia/Seoul')::date, v.reference_won
          into event_day, amount
          from public.events e left join public.monthly_meal_values v on v.event_id = e.id
         where e.id = p_event and e.status = 'published' and not e.needs_review
           and e.confidence between 0.7 and 1 and e.food_provided = 'true'
           and e.event_start <= now()
           and (e.event_start at time zone 'Asia/Seoul')::date >= today - 30;
        if event_day is null or event_day < p_month or event_day >= until_month then
          raise exception 'event unavailable' using errcode = '22023';
        end if;
        insert into public.monthly_meal_logs values (me, p_event, event_day, amount)
          on conflict do nothing;
      end if;
    when 'undo' then
      delete from public.monthly_meal_logs where user_id = me and event_id = p_event
        and meal_day >= p_month and meal_day < until_month;
    when 'create', 'join' then
      if my_group is not null then
        raise exception 'leave current group first' using errcode = '22023';
      end if;
      member_name := btrim(p_nickname);
      if member_name is null or char_length(member_name) not between 1 and 20
         or member_name ~ '[[:cntrl:]]' then
        raise exception 'invalid nickname' using errcode = '22023';
      end if;
      if p_action = 'create' then
        insert into public.monthly_meal_groups default values returning id into my_group;
      else
        select g.id into my_group from public.monthly_meal_groups g where g.id = p_group for update;
        if my_group is null or not exists (select 1 from public.monthly_meal_members where group_id = my_group) then
          raise exception 'invite unavailable' using errcode = '22023';
        end if;
        if (select count(*) from public.monthly_meal_members where group_id = my_group) >= 30 then
          raise exception 'group full' using errcode = '22023';
        end if;
      end if;
      insert into public.monthly_meal_members values (me, my_group, member_name);
    when 'leave' then
      delete from public.monthly_meal_members where user_id = me;
      my_group := null;
    when 'read' then null;
    else raise exception 'invalid action' using errcode = '22023';
  end case;

  select coalesce(jsonb_agg(jsonb_build_object('event', l.event_id, 'day', l.meal_day,
      'won', l.reference_won) order by l.meal_day desc, l.event_id), '[]'::jsonb)
    into own_rows from public.monthly_meal_logs l
   where l.user_id = me and l.meal_day >= p_month and l.meal_day < until_month;

  select coalesce(jsonb_agg(to_jsonb(r) order by r.rank, r.nickname), '[]'::jsonb)
    into leaders from (
      select m.nickname, (m.user_id = me) as own, count(l.event_id) as meals,
             rank() over (order by count(l.event_id) desc) as rank
      from public.monthly_meal_members m
      left join public.monthly_meal_logs l on l.user_id = m.user_id and l.meal_day >= p_month and l.meal_day < until_month
      where m.group_id = my_group group by m.user_id, m.nickname
    ) r;

  return jsonb_build_object('group', my_group, 'records', own_rows, 'leaders', leaders);
end;
$$;
revoke all on function public.monthly_meals(date,text,uuid,uuid,text) from public, anon, authenticated;
grant execute on function public.monthly_meals(date,text,uuid,uuid,text) to authenticated;

-- Keep the account's existing data-clear action atomic with monthly records.
create or replace function public.delete_my_saved_data()
returns void language plpgsql security definer set search_path = ''
as $$
declare me uuid := auth.uid();
begin
  if me is null then raise exception 'sign in first' using errcode = '28000'; end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(me::text, 19));
  delete from public.saved_events where user_id = me;
  delete from public.saved_places where user_id = me;
  delete from public.place_lists where user_id = me;
  delete from public.monthly_meal_logs where user_id = me;
  delete from public.monthly_meal_members where user_id = me;
end;
$$;

commit;
