CREATE TABLE IF NOT EXISTS agentic_investigation_traces (
    report_id UUID PRIMARY KEY REFERENCES rca_reports(report_id) ON DELETE CASCADE,
    incident_id UUID NOT NULL REFERENCES incidents(incident_id) ON DELETE RESTRICT,
    participating_agents JSONB NOT NULL CHECK (
        jsonb_typeof(participating_agents) = 'array'
    ),
    agent_trace JSONB NOT NULL CHECK (jsonb_typeof(agent_trace) = 'array'),
    routing_decision TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT agentic_trace_report_incident_unique UNIQUE (report_id, incident_id)
);

CREATE INDEX IF NOT EXISTS agentic_investigation_traces_created_at_idx
    ON agentic_investigation_traces (created_at DESC, report_id DESC);
