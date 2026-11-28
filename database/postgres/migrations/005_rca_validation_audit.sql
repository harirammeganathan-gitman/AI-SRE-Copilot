ALTER TABLE rca_reports
ADD COLUMN IF NOT EXISTS validation_audit JSONB NOT NULL DEFAULT '[]'::jsonb;
