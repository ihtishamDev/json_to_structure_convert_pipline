
CREATE UNIQUE INDEX IF NOT EXISTS uq_raw_imports_source_data
ON raw_imports (source_file, raw_data);
