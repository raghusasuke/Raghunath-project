-- Least-privilege role for running the app. Run after init_db, then: \password aicw_app
CREATE ROLE aicw_app LOGIN;
GRANT USAGE ON SCHEMA public TO aicw_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO aicw_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO aicw_app;
REVOKE UPDATE ON audit_logs FROM aicw_app;
