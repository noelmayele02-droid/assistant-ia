-- Cover the workflow_versions -> workflow_projects foreign key for efficient deletes and joins.
create index if not exists workflow_versions_project_id_idx
  on public.workflow_versions (project_id);
