CREATE TABLE real_incident_corpus (
    corpus_id UUID PRIMARY KEY,
    external_id TEXT NOT NULL,
    source_name TEXT NOT NULL DEFAULT 'manual',
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    occurred_at TIMESTAMPTZ,
    service_name TEXT,
    expected_root_cause TEXT NOT NULL,
    expected_severity TEXT NOT NULL CHECK (
        expected_severity IN ('P1', 'P2', 'P3', 'P4', 'unknown')
    ),
    expected_impact TEXT NOT NULL,
    expected_consequences JSONB NOT NULL DEFAULT '[]'::jsonb
        CHECK (jsonb_typeof(expected_consequences) = 'array'),
    source_url TEXT,
    report_id UUID REFERENCES rca_reports(report_id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT real_incident_corpus_external_source_unique
        UNIQUE (source_name, external_id)
);

CREATE UNIQUE INDEX real_incident_corpus_report_id_unique
    ON real_incident_corpus (report_id)
    WHERE report_id IS NOT NULL;

CREATE INDEX real_incident_corpus_occurred_at_idx
    ON real_incident_corpus (occurred_at DESC, corpus_id DESC);

CREATE INDEX real_incident_corpus_severity_idx
    ON real_incident_corpus (expected_severity, occurred_at DESC);
