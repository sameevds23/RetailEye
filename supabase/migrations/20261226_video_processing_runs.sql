-- Add processing-run identity without changing or deleting existing records.
create table if not exists public.video_processing_runs (
    id uuid primary key default gen_random_uuid(),
    video_name text not null,
    started_at timestamptz not null default now(),
    completed_at timestamptz,
    status text not null default 'processing'
        check (status in ('processing', 'completed', 'failed')),
    total_incidents integer not null default 0 check (total_incidents >= 0),
    entry_count integer not null default 0 check (entry_count >= 0),
    stay_count integer not null default 0 check (stay_count >= 0)
);

alter table public.incidents
    add column if not exists processing_run_id uuid
    references public.video_processing_runs (id) on delete set null;

create index if not exists incidents_processing_run_id_idx
    on public.incidents (processing_run_id);

alter table public.video_processing_runs enable row level security;
