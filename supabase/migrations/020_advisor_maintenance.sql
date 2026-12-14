-- Shared production database. Some installations omit the optional worker tables.
begin;
set local lock_timeout = '2s';
set local statement_timeout = '15s';

alter function public.ggongbab_touch_updated_at() set search_path = pg_catalog;
create index if not exists visit_counts_page_idx on public.visit_counts (page);

do $maintenance$
begin
  if to_regprocedure('public.ggongbab_record_heartbeat(text,timestamptz,timestamptz,timestamptz,text,text,boolean,boolean,text)') is not null then
    alter function public.ggongbab_record_heartbeat(
      text,timestamptz,timestamptz,timestamptz,text,text,boolean,boolean,text
    ) set search_path = pg_catalog;
  end if;
  if to_regclass('public.event_conflicts') is not null then
    create index if not exists event_conflicts_raw_item_idx on public.event_conflicts (raw_item_id);
  end if;

  -- A legacy installation may rely solely on the standalone unique index.
  if exists (
    select 1 from pg_index pk
    join pg_index dup on dup.indrelid = pk.indrelid
    where pk.indrelid = 'public.event_sources'::regclass and pk.indisprimary and pk.indisvalid
      and dup.indexrelid = to_regclass('public.event_sources_unique_idx')
      and dup.indisunique and not dup.indisprimary and not dup.indisreplident
      and dup.indkey = pk.indkey and dup.indclass = pk.indclass
      and dup.indoption = pk.indoption and dup.indcollation = pk.indcollation
      and dup.indpred is null and dup.indexprs is null
      and not exists (select 1 from pg_constraint where conindid = dup.indexrelid)
  ) then
    drop index public.event_sources_unique_idx;
  end if;
end
$maintenance$;
commit;
