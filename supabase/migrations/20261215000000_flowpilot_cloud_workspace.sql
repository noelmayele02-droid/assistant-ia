-- FlowPilot cloud workspace: private per-user projects, versions and audit activity.
create table if not exists public.workflow_projects (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 160),
  workflow jsonb not null check (jsonb_typeof(workflow) = 'object'),
  updated_at timestamptz not null default now()
);
create index if not exists workflow_projects_owner_updated_idx
  on public.workflow_projects (owner_id, updated_at desc);

create table if not exists public.workflow_versions (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  workflow jsonb not null check (jsonb_typeof(workflow) = 'object'),
  created_at timestamptz not null default now()
);
create index if not exists workflow_versions_owner_created_idx
  on public.workflow_versions (owner_id, created_at desc);

create table if not exists public.workflow_activity (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references auth.users(id) on delete cascade,
  event text not null check (char_length(event) between 1 and 240),
  project_name text not null check (char_length(project_name) between 1 and 160),
  status text not null default 'OK' check (char_length(status) between 1 and 40),
  created_at timestamptz not null default now()
);
create index if not exists workflow_activity_owner_created_idx
  on public.workflow_activity (owner_id, created_at desc);

alter table public.workflow_projects enable row level security;
alter table public.workflow_versions enable row level security;
alter table public.workflow_activity enable row level security;

grant select, insert, update, delete on public.workflow_projects to authenticated;
grant select, insert, update, delete on public.workflow_versions to authenticated;
grant select, insert, update, delete on public.workflow_activity to authenticated;

drop policy if exists "Owners manage workflow projects" on public.workflow_projects;
create policy "Owners manage workflow projects" on public.workflow_projects
  for all to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);

drop policy if exists "Owners manage workflow versions" on public.workflow_versions;
create policy "Owners manage workflow versions" on public.workflow_versions
  for all to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);

drop policy if exists "Owners manage workflow activity" on public.workflow_activity;
create policy "Owners manage workflow activity" on public.workflow_activity
  for all to authenticated
  using ((select auth.uid()) = owner_id)
  with check ((select auth.uid()) = owner_id);
