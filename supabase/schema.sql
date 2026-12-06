-- CopyCat database schema.
-- Run once in the Supabase dashboard: SQL Editor -> New query -> paste -> Run.
-- Safe to re-run (idempotent).
--
-- The backend connects with the project's secret/service key (SUPABASE_SECRET_KEY),
-- which bypasses Row Level Security. RLS is enabled with NO policies so the public
-- anon key cannot read or write these tables.

create extension if not exists pgcrypto;  -- gen_random_uuid()

-- ---------------------------------------------------------------------------
-- skills: learned workflows (backend/src/backend/storage/skills.py)
-- ---------------------------------------------------------------------------
create table if not exists public.skills (
    id           uuid primary key default gen_random_uuid(),
    name         text        not null,
    description  text        not null default '',
    steps        jsonb       not null default '[]'::jsonb,   -- ordered list of step objects
    environment  text        not null,                       -- windows | macos | browser (not constrained: the AI sets it)
    confidence   text        not null default 'medium',      -- low | medium | high
    status       text        not null default 'pending'
                 check (status in ('pending', 'accepted', 'rejected')),
    tested       boolean     not null default false,
    created_at   timestamptz not null default now()
);

create index if not exists skills_status_idx     on public.skills (status);
create index if not exists skills_created_at_idx on public.skills (created_at desc);

-- ---------------------------------------------------------------------------
-- execution_history: one row per skill run (storage/execution_history.py)
-- skill_id is deliberately NOT a foreign key: deleting a skill keeps its history.
-- ---------------------------------------------------------------------------
create table if not exists public.execution_history (
    id                uuid primary key default gen_random_uuid(),
    command           text        not null,
    skill_id          uuid,
    skill_name        text        not null,
    environment       text        not null,
    success           boolean     not null,
    execution_plan    jsonb       not null default '{}'::jsonb,
    execution_result  jsonb       not null default '{}'::jsonb,
    created_at        timestamptz not null default now()
);

create index if not exists execution_history_created_at_idx
    on public.execution_history (created_at desc);
create index if not exists execution_history_skill_id_idx
    on public.execution_history (skill_id);

-- ---------------------------------------------------------------------------
-- Lock down public access
-- ---------------------------------------------------------------------------
alter table public.skills            enable row level security;
alter table public.execution_history enable row level security;
