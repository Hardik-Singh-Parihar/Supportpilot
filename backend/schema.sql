-- SupportPilot database schema
-- Run this in the Supabase SQL Editor.

create table if not exists tickets (
    id uuid primary key default gen_random_uuid(),
    gmail_thread_id text,
    sender text not null,
    subject text not null default '',
    status text not null default 'new' check (
        status in (
            'new',
            'pending',
            'processing',
            'awaiting_human',
            'reply_ready',
            'replied',
            'failed',
            'closed'
        )
    ),
    intent text,
    product text,
    problem_type text,
    confidence double precision,
    escalation_reason text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists messages (
    id uuid primary key default gen_random_uuid(),
    ticket_id uuid not null references tickets(id) on delete cascade,
    gmail_message_id text unique,
    direction text not null check (direction in ('in', 'out')),
    body text not null,
    created_at timestamptz not null default now()
);

create table if not exists agent_runs (
    id uuid primary key default gen_random_uuid(),
    ticket_id uuid not null references tickets(id) on delete cascade,
    agent text not null,
    status text not null,
    decision text,
    model text,
    duration_ms integer,
    error text,
    created_at timestamptz not null default now()
);

create table if not exists agent_settings (
    id uuid primary key default gen_random_uuid(),
    agent text not null unique,
    enabled boolean not null default true
);

-- Enable Row Level Security on every table with no public policies.
alter table tickets enable row level security;
alter table messages enable row level security;
alter table agent_runs enable row level security;
alter table agent_settings enable row level security;
