-- ============================================================================
-- NiData Migration Script: Add Business Domains Reference Table
-- ============================================================================
-- Purpose: Migrate from hardcoded business_domain VARCHAR to ref_business_domains
-- Version: 1.0
-- Date: 2026-01-07
--
-- This script:
-- 1. Creates the ref_business_domains reference table
-- 2. Populates it with default business domains
-- 3. Migrates existing use_case_master.business_domain values
-- 4. Adds foreign key constraint to use_case_master
-- 5. Migrates report_catalog.business_domain values
-- 6. Adds foreign key constraint to report_catalog
--
-- IMPORTANT: This script is idempotent and can be run multiple times safely
-- ============================================================================

-- Step 1: Create ref_business_domains table
-- ============================================================================

CREATE TABLE IF NOT EXISTS ref_business_domains (
    domain_code VARCHAR(20) PRIMARY KEY,
    domain_name VARCHAR(100) NOT NULL,
    domain_category VARCHAR(50),
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    sort_order INTEGER NOT NULL,
    is_system BOOLEAN DEFAULT FALSE,  -- System domains cannot be deleted
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    updated_by VARCHAR(100)
);

-- Step 2: Populate with default business domains
-- ============================================================================

INSERT INTO ref_business_domains (domain_code, domain_name, domain_category, description, is_active, sort_order, is_system, created_by)
VALUES
    ('SALES', 'Sales', 'REVENUE', 'Sales and revenue generation activities', TRUE, 1, TRUE, 'SYSTEM'),
    ('MARKETING', 'Marketing', 'REVENUE', 'Marketing campaigns and customer acquisition', TRUE, 2, TRUE, 'SYSTEM'),
    ('FINANCE', 'Finance', 'CORPORATE', 'Financial planning, accounting, and reporting', TRUE, 3, TRUE, 'SYSTEM'),
    ('RISK', 'Risk', 'CORPORATE', 'Risk management and compliance', TRUE, 4, TRUE, 'SYSTEM'),
    ('OPERATIONS', 'Operations', 'OPERATIONAL', 'Business operations and process management', TRUE, 5, TRUE, 'SYSTEM'),
    ('CUSTOMER_SVC', 'Customer Service', 'OPERATIONAL', 'Customer support and service management', TRUE, 6, TRUE, 'SYSTEM'),
    ('HR', 'Human Resources', 'CORPORATE', 'HR, talent management, and employee services', TRUE, 7, TRUE, 'SYSTEM'),
    ('IT', 'Information Technology', 'CORPORATE', 'IT infrastructure and technology services', TRUE, 8, TRUE, 'SYSTEM'),
    ('PRODUCT', 'Product', 'OPERATIONAL', 'Product development and management', TRUE, 9, TRUE, 'SYSTEM'),
    ('DATA_ANALYTICS', 'Data & Analytics', 'CORPORATE', 'Data science, analytics, and business intelligence', TRUE, 10, TRUE, 'SYSTEM'),
    ('SUPPLY_CHAIN', 'Supply Chain', 'OPERATIONAL', 'Supply chain and logistics', TRUE, 11, TRUE, 'SYSTEM')
ON CONFLICT (domain_code) DO NOTHING;

-- Step 3: Migrate existing use_case_master data
-- ============================================================================

-- First, add the new business_domain_code column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'use_case_master'
        AND column_name = 'business_domain_code'
    ) THEN
        ALTER TABLE use_case_master
        ADD COLUMN business_domain_code VARCHAR(20);
    END IF;
END $$;

-- Migrate data from business_domain to business_domain_code
-- This handles common variations and maps them to domain codes

UPDATE use_case_master
SET business_domain_code = CASE
    -- Exact matches first
    WHEN UPPER(business_domain) = 'SALES' THEN 'SALES'
    WHEN UPPER(business_domain) = 'MARKETING' THEN 'MARKETING'
    WHEN UPPER(business_domain) = 'FINANCE' THEN 'FINANCE'
    WHEN UPPER(business_domain) IN ('RISK', 'RISK MANAGEMENT') THEN 'RISK'
    WHEN UPPER(business_domain) = 'OPERATIONS' THEN 'OPERATIONS'
    WHEN UPPER(business_domain) IN ('CUSTOMER SERVICE', 'CUSTOMER SUPPORT', 'CUSTOMER_SERVICE') THEN 'CUSTOMER_SVC'
    WHEN UPPER(business_domain) IN ('HR', 'HUMAN RESOURCES', 'HUMAN_RESOURCES') THEN 'HR'
    WHEN UPPER(business_domain) IN ('IT', 'INFORMATION TECHNOLOGY', 'TECHNOLOGY') THEN 'IT'
    WHEN UPPER(business_domain) = 'PRODUCT' THEN 'PRODUCT'
    WHEN UPPER(business_domain) IN ('DATA & ANALYTICS', 'DATA AND ANALYTICS', 'ANALYTICS', 'DATA_ANALYTICS') THEN 'DATA_ANALYTICS'
    WHEN UPPER(business_domain) IN ('SUPPLY CHAIN', 'SUPPLY_CHAIN', 'LOGISTICS') THEN 'SUPPLY_CHAIN'
    -- Fallback: create custom domain entries for unknown values
    ELSE NULL
END
WHERE business_domain IS NOT NULL
AND business_domain_code IS NULL;

-- For any remaining unmapped values, create custom domain entries
DO $$
DECLARE
    rec RECORD;
    new_code VARCHAR(20);
    counter INTEGER := 1;
BEGIN
    FOR rec IN
        SELECT DISTINCT business_domain
        FROM use_case_master
        WHERE business_domain IS NOT NULL
        AND business_domain_code IS NULL
    LOOP
        -- Generate a code from the domain name (uppercase, replace spaces with underscores, truncate to 20 chars)
        new_code := UPPER(REPLACE(TRIM(rec.business_domain), ' ', '_'));
        new_code := SUBSTRING(new_code, 1, 20);

        -- Ensure uniqueness
        WHILE EXISTS (SELECT 1 FROM ref_business_domains WHERE domain_code = new_code) LOOP
            new_code := SUBSTRING(UPPER(REPLACE(TRIM(rec.business_domain), ' ', '_')), 1, 16) || '_' || counter;
            counter := counter + 1;
        END LOOP;

        -- Insert the custom domain
        INSERT INTO ref_business_domains (
            domain_code,
            domain_name,
            domain_category,
            description,
            is_active,
            sort_order,
            is_system,
            created_by
        ) VALUES (
            new_code,
            rec.business_domain,
            'CUSTOM',
            'Custom domain migrated from legacy data',
            TRUE,
            100 + counter,  -- Sort custom domains after system domains
            FALSE,
            'MIGRATION'
        );

        -- Update use_case_master with the new code
        UPDATE use_case_master
        SET business_domain_code = new_code
        WHERE business_domain = rec.business_domain
        AND business_domain_code IS NULL;

        counter := counter + 1;
    END LOOP;
END $$;

-- Step 4: Add foreign key constraint to use_case_master
-- ============================================================================

-- Drop the constraint if it exists (for idempotency)
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.table_constraints
        WHERE constraint_name = 'fk_use_case_business_domain'
    ) THEN
        ALTER TABLE use_case_master DROP CONSTRAINT fk_use_case_business_domain;
    END IF;
END $$;

-- Add the foreign key constraint
ALTER TABLE use_case_master
ADD CONSTRAINT fk_use_case_business_domain
FOREIGN KEY (business_domain_code)
REFERENCES ref_business_domains(domain_code);

-- Step 5: Migrate report_catalog data (if table exists)
-- ============================================================================

DO $$
BEGIN
    -- Check if report_catalog table exists
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'report_catalog') THEN

        -- Add the new business_domain_code column if it doesn't exist
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'report_catalog'
            AND column_name = 'business_domain_code'
        ) THEN
            ALTER TABLE report_catalog
            ADD COLUMN business_domain_code VARCHAR(20);
        END IF;

        -- Migrate data using the same mapping logic
        UPDATE report_catalog
        SET business_domain_code = CASE
            WHEN UPPER(business_domain) = 'SALES' THEN 'SALES'
            WHEN UPPER(business_domain) = 'MARKETING' THEN 'MARKETING'
            WHEN UPPER(business_domain) = 'FINANCE' THEN 'FINANCE'
            WHEN UPPER(business_domain) IN ('RISK', 'RISK MANAGEMENT') THEN 'RISK'
            WHEN UPPER(business_domain) = 'OPERATIONS' THEN 'OPERATIONS'
            WHEN UPPER(business_domain) IN ('CUSTOMER SERVICE', 'CUSTOMER SUPPORT', 'CUSTOMER_SERVICE') THEN 'CUSTOMER_SVC'
            WHEN UPPER(business_domain) IN ('HR', 'HUMAN RESOURCES', 'HUMAN_RESOURCES') THEN 'HR'
            WHEN UPPER(business_domain) IN ('IT', 'INFORMATION TECHNOLOGY', 'TECHNOLOGY') THEN 'IT'
            WHEN UPPER(business_domain) = 'PRODUCT' THEN 'PRODUCT'
            WHEN UPPER(business_domain) IN ('DATA & ANALYTICS', 'DATA AND ANALYTICS', 'ANALYTICS', 'DATA_ANALYTICS') THEN 'DATA_ANALYTICS'
            WHEN UPPER(business_domain) IN ('SUPPLY CHAIN', 'SUPPLY_CHAIN', 'LOGISTICS') THEN 'SUPPLY_CHAIN'
            ELSE NULL
        END
        WHERE business_domain IS NOT NULL
        AND business_domain_code IS NULL;

        -- Add foreign key constraint
        IF EXISTS (
            SELECT 1 FROM information_schema.table_constraints
            WHERE constraint_name = 'fk_report_business_domain'
        ) THEN
            ALTER TABLE report_catalog DROP CONSTRAINT fk_report_business_domain;
        END IF;

        ALTER TABLE report_catalog
        ADD CONSTRAINT fk_report_business_domain
        FOREIGN KEY (business_domain_code)
        REFERENCES ref_business_domains(domain_code);

    END IF;
END $$;

-- Step 6: (Optional) Drop old business_domain columns
-- ============================================================================
-- IMPORTANT: Only uncomment these lines after verifying the migration was successful
-- and updating all application code to use business_domain_code

-- ALTER TABLE use_case_master DROP COLUMN IF EXISTS business_domain;
-- ALTER TABLE report_catalog DROP COLUMN IF EXISTS business_domain;

-- Step 7: Create index for performance
-- ============================================================================

CREATE INDEX IF NOT EXISTS idx_use_case_business_domain
ON use_case_master(business_domain_code);

CREATE INDEX IF NOT EXISTS idx_report_business_domain
ON report_catalog(business_domain_code);

-- ============================================================================
-- Migration Complete
-- ============================================================================
--
-- Verification queries:
--
-- 1. Check business domains:
--    SELECT * FROM ref_business_domains ORDER BY sort_order;
--
-- 2. Check use case migration:
--    SELECT use_case_id, business_domain, business_domain_code
--    FROM use_case_master LIMIT 10;
--
-- 3. Check for unmigrated records:
--    SELECT COUNT(*) FROM use_case_master
--    WHERE business_domain IS NOT NULL AND business_domain_code IS NULL;
--
-- 4. Validate foreign keys:
--    SELECT constraint_name, table_name
--    FROM information_schema.table_constraints
--    WHERE constraint_name LIKE '%business_domain%';
--
-- ============================================================================
