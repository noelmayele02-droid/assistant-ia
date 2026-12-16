-- Cloud conversations and user-controlled long-term project memories.
-- This migration was applied to the FlowPilot Supabase production project as
-- migration 20261216021453 before the matching source file was committed.
create table if not exists public.flowpilot_conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  conversation_id text not null,
  title text not null default 'Nouvelle conversation',
  messages jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, conversation_id),
  constraint flowpilot_conversations_messages_array check (jsonb_typeof(messages) = 'array')
);
create index if not exists flowpilot_conversations_user_updated_idx
  on public.flowpilot_conversations(user_id, updated_at desc);
alter table public.flowpilot_conversations enable row level security;
drop policy if exists "Users read own FlowPilot conversations" on public.flowpilot_conversations;
create policy "Users read own FlowPilot conversations" on public.flowpilot_conversations
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists "Users insert own FlowPilot conversations" on public.flowpilot_conversations;
create policy "Users insert own FlowPilot conversations" on public.flowpilot_conversations
  for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists "Users update own FlowPilot conversations" on public.flowpilot_conversations;
create policy "Users update own FlowPilot conversations" on public.flowpilot_conversations
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
drop policy if exists "Users delete own FlowPilot conversations" on public.flowpilot_conversations;
create policy "Users delete own FlowPilot conversations" on public.flowpilot_conversations
  for delete to authenticated using ((select auth.uid()) = user_id);
grant select, insert, update, delete on public.flowpilot_conversations to authenticated;

create table if not exists public.flowpilot_memory_facts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  project_key text not null default 'general',
  category text not null default 'note',
  content text not null check (char_length(content) between 1 and 5000),
  source_conversation_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists flowpilot_memory_facts_user_project_idx
  on public.flowpilot_memory_facts(user_id, project_key, updated_at desc);
alter table public.flowpilot_memory_facts enable row level security;
drop policy if exists "Users read own FlowPilot memories" on public.flowpilot_memory_facts;
create policy "Users read own FlowPilot memories" on public.flowpilot_memory_facts
  for select to authenticated using ((select auth.uid()) = user_id);
drop policy if exists "Users insert own FlowPilot memories" on public.flowpilot_memory_facts;
create policy "Users insert own FlowPilot memories" on public.flowpilot_memory_facts
  for insert to authenticated with check ((select auth.uid()) = user_id);
drop policy if exists "Users update own FlowPilot memories" on public.flowpilot_memory_facts;
create policy "Users update own FlowPilot memories" on public.flowpilot_memory_facts
  for update to authenticated using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);
drop policy if exists "Users delete own FlowPilot memories" on public.flowpilot_memory_facts;
create policy "Users delete own FlowPilot memories" on public.flowpilot_memory_facts
  for delete to authenticated using ((select auth.uid()) = user_id);
grant select, insert, update, delete on public.flowpilot_memory_facts to authenticated;
