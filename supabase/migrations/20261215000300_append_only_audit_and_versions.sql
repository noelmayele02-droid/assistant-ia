-- Make workflow snapshots and audit events append-only for authenticated users.
drop policy if exists "Users manage their own workflow versions" on public.workflow_versions;
create policy "Owners read workflow versions" on public.workflow_versions
  for select to authenticated using ((select auth.uid()) = owner_id);
create policy "Owners create workflow versions" on public.workflow_versions
  for insert to authenticated with check ((select auth.uid()) = owner_id);
revoke update, delete on public.workflow_versions from authenticated;

drop policy if exists "Users manage their own workflow activity" on public.workflow_activity;
create policy "Owners read workflow activity" on public.workflow_activity
  for select to authenticated using ((select auth.uid()) = owner_id);
create policy "Owners append workflow activity" on public.workflow_activity
  for insert to authenticated with check ((select auth.uid()) = owner_id);
revoke update, delete on public.workflow_activity from authenticated;
