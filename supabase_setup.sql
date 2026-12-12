-- Run this once in Supabase: SQL Editor > New query > paste > Run.
-- It creates four small tables and locks them so only your app's secret key can use them.

create table if not exists trades (
  id bigint generated always as identity primary key,
  "date" date not null,
  instrument text,
  direction text,
  entry numeric,
  stop numeric,
  "exit" numeric,
  risk_pct numeric,
  r_multiple numeric,
  result_pct numeric,
  memo text,
  notes text
);

create table if not exists memos (
  name text primary key,
  content text not null,
  updated_at timestamptz default now()
);

create table if not exists memo_images (
  id bigint generated always as identity primary key,
  memo_name text not null,
  caption text,
  data text not null,
  created_at timestamptz default now()
);

create table if not exists daily_notes (
  id bigint generated always as identity primary key,
  "date" date,
  fedwatch text,
  cot text,
  "view" text
);

create table if not exists settings (
  key text primary key,
  value jsonb
);

-- Row level security ON with no public policies = the public (anon) key can't read or write.
alter table trades enable row level security;
alter table memos enable row level security;
alter table memo_images enable row level security;
alter table daily_notes enable row level security;
alter table settings enable row level security;

-- Newer Supabase projects don't automatically give the app's secret key access to new tables.
-- These lines grant it (only the secret "service_role" key, never the public key).
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
