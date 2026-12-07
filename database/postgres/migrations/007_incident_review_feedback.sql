CREATE TABLE incident_review_feedback (
    id UUID PRIMARY KEY,
    incident_id UUID NOT NULL REFERENCES incidents(incident_id) ON DELETE RESTRICT,
    report_id UUID NOT NULL REFERENCES rca_reports(report_id) ON DELETE RESTRICT,
    review_status TEXT NOT NULL CHECK (
        review_status IN ('approved', 'rejected', 'modified')
    ),
    approved BOOLEAN NOT NULL DEFAULT FALSE,
    rejected BOOLEAN NOT NULL DEFAULT FALSE,
    modified BOOLEAN NOT NULL DEFAULT FALSE,
    review_notes TEXT NOT NULL DEFAULT '',
    reviewed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    modified_rca JSONB,
    CONSTRAINT incident_review_feedback_action_flags_check CHECK (
        (review_status = 'approved' AND approved AND NOT rejected AND NOT modified)
        OR (review_status = 'rejected' AND NOT approved AND rejected AND NOT modified)
        OR (review_status = 'modified' AND NOT approved AND NOT rejected AND modified)
    ),
    CONSTRAINT incident_review_feedback_modified_rca_check CHECK (
        (review_status = 'modified' AND modified_rca IS NOT NULL)
        OR (review_status <> 'modified' AND modified_rca IS NULL)
    )
);

CREATE INDEX incident_review_feedback_report_reviewed_idx
    ON incident_review_feedback (report_id, reviewed_at DESC, id DESC);

CREATE INDEX incident_review_feedback_incident_reviewed_idx
    ON incident_review_feedback (incident_id, reviewed_at DESC, id DESC);
