-- AEGIS-X PostgreSQL Initialization Script
-- Ensures UUID extension is available for Phase 0 and beyond.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
