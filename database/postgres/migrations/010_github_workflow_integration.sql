CREATE TABLE github_workflow_runs (
    repository TEXT NOT NULL,
    run_id BIGINT NOT NULL,
    workflow TEXT NOT NULL,
    branch TEXT NOT NULL,
    commit_sha TEXT NOT NULL,
    status TEXT NOT NULL,
    conclusion TEXT NOT NULL,
    triggered_at TIMESTAMPTZ NOT NULL,
    incident_id UUID NOT NULL UNIQUE REFERENCES incidents(incident_id) ON DELETE RESTRICT,
    investigation_status TEXT NOT NULL DEFAULT 'not_requested'
        CHECK (investigation_status IN (
            'not_requested', 'running', 'succeeded', 'failed'
        )),
    investigation_report_id UUID REFERENCES rca_reports(report_id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (repository, run_id)
);

CREATE TABLE github_workflow_failures (
    failure_id UUID PRIMARY KEY,
    repository TEXT NOT NULL,
    run_id BIGINT NOT NULL,
    failure_key TEXT NOT NULL,
    job_id BIGINT,
    job_name TEXT NOT NULL,
    failed_step TEXT NOT NULL,
    failure_message TEXT NOT NULL,
    log_snippet TEXT NOT NULL,
    incident_id UUID NOT NULL REFERENCES incidents(incident_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT github_workflow_failures_run_fkey
        FOREIGN KEY (repository, run_id)
        REFERENCES github_workflow_runs(repository, run_id)
        ON DELETE CASCADE,
    CONSTRAINT github_workflow_failures_source_unique
        UNIQUE (repository, run_id, failure_key)
);

CREATE INDEX github_workflow_runs_triggered_at_idx
    ON github_workflow_runs (triggered_at DESC, run_id DESC);

CREATE INDEX github_workflow_failures_incident_idx
    ON github_workflow_failures (incident_id, created_at DESC);
