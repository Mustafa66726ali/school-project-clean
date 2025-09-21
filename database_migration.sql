
-- إضافة أعمدة Google للمدرسين
-- Add Google columns to teachers table

-- التحقق من وجود الأعمدة قبل الإضافة
DO $$ 
BEGIN
    -- إضافة عمود google_email إذا لم يكن موجوداً
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'teachers' AND column_name = 'google_email') THEN
        ALTER TABLE teachers ADD COLUMN google_email VARCHAR(255);
        RAISE NOTICE 'Added google_email column to teachers table';
    ELSE
        RAISE NOTICE 'google_email column already exists';
    END IF;
    
    -- إضافة عمود is_google_verified إذا لم يكن موجوداً
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name = 'teachers' AND column_name = 'is_google_verified') THEN
        ALTER TABLE teachers ADD COLUMN is_google_verified BOOLEAN DEFAULT FALSE;
        RAISE NOTICE 'Added is_google_verified column to teachers table';
    ELSE
        RAISE NOTICE 'is_google_verified column already exists';
    END IF;
END $$;

-- تحديث القيم الافتراضية للمدرسين الموجودين
UPDATE teachers SET is_google_verified = FALSE WHERE is_google_verified IS NULL;

-- إنشاء جدول رموز التحقق إذا لم يكن موجوداً
CREATE TABLE IF NOT EXISTS teacher_verifications (
    id SERIAL PRIMARY KEY,
    teacher_id INTEGER NOT NULL REFERENCES teachers(id) ON DELETE CASCADE,
    google_email VARCHAR(255) NOT NULL,
    verification_code VARCHAR(6) NOT NULL,
    is_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    verified_at TIMESTAMP,
    expires_at TIMESTAMP NOT NULL
);

-- إنشاء الفهارس لتحسين الأداء
CREATE INDEX IF NOT EXISTS idx_teacher_verifications_teacher_id ON teacher_verifications(teacher_id);
CREATE INDEX IF NOT EXISTS idx_teacher_verifications_code ON teacher_verifications(verification_code);
CREATE INDEX IF NOT EXISTS idx_teacher_verifications_expires ON teacher_verifications(expires_at);

-- عرض النتائج
SELECT 'Database migration completed successfully!' as status;
