-- CopyCat database schema.
-- Run once in the Supabase dashboard: SQL Editor -> New query -> paste -> Run.
-- Safe to re-run (idempotent).
--
-- The backend connects with the project's secret/service key (SUPABASE_SECRET_KEY),
-- which bypasses Row Level Security, and scopes every query to the signed-in user
-- itself (backend/src/backend/auth.py + storage/). RLS is enabled and the only
-- policies let a signed-in user touch their OWN rows, so the public anon key can
-- never read anyone else's data even if it leaks.
--
-- Sign-in is Supabase Auth magic link: enable the Email provider (on by default)
-- and add your frontend URL under Authentication -> URL Configuration.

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
-- Ownership: every row belongs to a signed-in user.
-- ADD COLUMN IF NOT EXISTS also upgrades databases created before auth existed.
-- Pre-auth rows get user_id = null and are hidden once auth is on; to keep
-- them, assign them to your user:
--   update public.skills            set user_id = '<your auth.users id>' where user_id is null;
--   update public.execution_history set user_id = '<your auth.users id>' where user_id is null;
-- ---------------------------------------------------------------------------
alter table public.skills
    add column if not exists user_id uuid references auth.users (id) on delete cascade;
alter table public.execution_history
    add column if not exists user_id uuid references auth.users (id) on delete cascade;

create index if not exists skills_user_id_idx            on public.skills (user_id);
create index if not exists execution_history_user_id_idx on public.execution_history (user_id);

-- ---------------------------------------------------------------------------
-- "Done when" statements for browser skills (ai/success_check.py)
-- ---------------------------------------------------------------------------
alter table public.skills
    add column if not exists success_criteria jsonb not null default '[]'::jsonb;

-- ---------------------------------------------------------------------------
-- Lock down public access
-- ---------------------------------------------------------------------------
alter table public.skills            enable row level security;
alter table public.execution_history enable row level security;

drop policy if exists "own skills" on public.skills;
create policy "own skills" on public.skills
    for all to authenticated
    using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));

drop policy if exists "own execution history" on public.execution_history;
create policy "own execution history" on public.execution_history
    for all to authenticated
    using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));

-- ---------------------------------------------------------------------------
-- Chat & memory (phase C)
-- chats: one conversation. compacted_summary holds the model-written summary of
-- messages older than the 10-message window; summarized_count is how many of the
-- chat's oldest messages that summary already covers.
-- ---------------------------------------------------------------------------
create table if not exists public.chats (
    id                uuid primary key default gen_random_uuid(),
    user_id           uuid references auth.users (id) on delete cascade,
    title             text        not null default 'New chat',
    compacted_summary text,
    summarized_count  integer     not null default 0,
    created_at        timestamptz not null default now(),
    updated_at        timestamptz not null default now()
);
create index if not exists chats_user_updated_idx on public.chats (user_id, updated_at desc);

-- chat_messages: one turn half. `meta` carries what the UI needs to redraw an
-- assistant bubble after a reload (success flag, skills that ran). clock_timestamp()
-- (not now()) keeps two rows written in one transaction in order.
create table if not exists public.chat_messages (
    id                 uuid primary key default gen_random_uuid(),
    chat_id            uuid        not null references public.chats (id) on delete cascade,
    user_id            uuid references auth.users (id) on delete cascade,
    role               text        not null check (role in ('user', 'assistant')),
    content            text        not null,
    speakable          text,
    modality           text        not null default 'text',
    resolved_skill_ids jsonb       not null default '[]'::jsonb,
    meta               jsonb       not null default '{}'::jsonb,
    created_at         timestamptz not null default clock_timestamp()
);
create index if not exists chat_messages_chat_created_idx on public.chat_messages (chat_id, created_at);

-- user_profiles: "what CopyCat remembers". facts = [{id, text, created_at}].
-- One row per user (user_id is unique); the user can forget facts at any time.
create table if not exists public.user_profiles (
    id         uuid primary key default gen_random_uuid(),
    user_id    uuid unique references auth.users (id) on delete cascade,
    facts      jsonb       not null default '[]'::jsonb,
    updated_at timestamptz not null default now()
);

alter table public.chats         enable row level security;
alter table public.chat_messages enable row level security;
alter table public.user_profiles enable row level security;

drop policy if exists "own chats" on public.chats;
create policy "own chats" on public.chats
    for all to authenticated
    using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));

drop policy if exists "own chat messages" on public.chat_messages;
create policy "own chat messages" on public.chat_messages
    for all to authenticated
    using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));

drop policy if exists "own profile" on public.user_profiles;
create policy "own profile" on public.user_profiles
    for all to authenticated
    using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
