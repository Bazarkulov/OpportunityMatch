-- PostgreSQL schema of StudentHub (Opportunities, ExamSprint study planner, calendar and to-do, application tracker).
-- Generated from backend/models.py with:  python -m backend.init_db --sql > docs/schema.sql
-- The app creates these tables itself (python -m backend.init_db); this file is for reading.
CREATE TABLE collection_runs (
	id UUID NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	completed_at TIMESTAMP WITH TIME ZONE, 
	status VARCHAR(30) NOT NULL, 
	sources_succeeded INTEGER NOT NULL, 
	sources_failed INTEGER NOT NULL, 
	records_seen INTEGER NOT NULL, 
	records_upserted INTEGER NOT NULL, 
	errors JSONB NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_collection_run_status CHECK (status IN ('running', 'completed', 'partial', 'failed'))
);

CREATE TABLE opportunities (
	id UUID NOT NULL, 
	external_id VARCHAR(250) NOT NULL, 
	fingerprint VARCHAR(64) NOT NULL, 
	title VARCHAR(500) NOT NULL, 
	organization VARCHAR(300) NOT NULL, 
	description TEXT NOT NULL, 
	opportunity_type VARCHAR(100), 
	source VARCHAR(120) NOT NULL, 
	source_url TEXT NOT NULL, 
	sample BOOLEAN NOT NULL, 
	location VARCHAR(300), 
	remote BOOLEAN, 
	deadline DATE, 
	published_at TIMESTAMP WITH TIME ZONE, 
	discovered_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	funding_status VARCHAR(200), 
	degree_requirements JSONB, 
	major_requirements JSONB, 
	nationality_restrictions JSONB, 
	excluded_nationalities JSONB, 
	minimum_gpa FLOAT, 
	gpa_scale FLOAT, 
	language_requirements JSONB, 
	required_skills JSONB, 
	preferred_skills JSONB, 
	fields JSONB, 
	keywords JSONB, 
	raw_source_text TEXT NOT NULL, 
	collected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_verified_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	active BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_opportunity_source_external UNIQUE (source, external_id), 
	CONSTRAINT ck_opportunity_minimum_gpa CHECK (minimum_gpa IS NULL OR minimum_gpa >= 0)
);

CREATE INDEX ix_opportunities_active ON opportunities (active);

CREATE INDEX ix_opportunities_active_deadline ON opportunities (active, deadline);

CREATE INDEX ix_opportunities_fingerprint ON opportunities (fingerprint);

CREATE INDEX ix_opportunities_source ON opportunities (source);

CREATE TABLE users (
	id UUID NOT NULL, 
	email VARCHAR(320) NOT NULL, 
	password_hash TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE applications (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	opportunity_id UUID, 
	title VARCHAR(500) NOT NULL, 
	organization VARCHAR(300) NOT NULL, 
	url TEXT, 
	status VARCHAR(20) NOT NULL, 
	deadline DATE, 
	applied_on DATE, 
	notes TEXT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_application_user_opportunity UNIQUE (user_id, opportunity_id), 
	CONSTRAINT ck_application_status CHECK (status IN ('planning', 'applied', 'interview', 'offer', 'rejected')), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(opportunity_id) REFERENCES opportunities (id) ON DELETE SET NULL
);

CREATE INDEX ix_applications_user_id ON applications (user_id);

CREATE TABLE courses (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	code VARCHAR(30), 
	instructor VARCHAR(120), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_course_user_name UNIQUE (user_id, name), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_courses_user_id ON courses (user_id);

CREATE TABLE days_off (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	day DATE NOT NULL, 
	reason VARCHAR(120), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_day_off_user_day UNIQUE (user_id, day), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_days_off_user_id ON days_off (user_id);

CREATE TABLE saved_opportunities (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	opportunity_id UUID NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_saved_user_opportunity UNIQUE (user_id, opportunity_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE
);

CREATE INDEX ix_saved_opportunities_opportunity_id ON saved_opportunities (opportunity_id);

CREATE INDEX ix_saved_opportunities_user_id ON saved_opportunities (user_id);

CREATE TABLE student_profiles (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	degree_level VARCHAR(80), 
	university VARCHAR(250), 
	major VARCHAR(160), 
	academic_year VARCHAR(80), 
	nationality VARCHAR(100), 
	gpa FLOAT, 
	gpa_scale FLOAT, 
	languages JSONB NOT NULL, 
	skills JSONB NOT NULL, 
	interests JSONB NOT NULL, 
	preferred_opportunity_types JSONB NOT NULL, 
	preferred_locations JSONB NOT NULL, 
	remote_preference BOOLEAN, 
	extra_data JSONB NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_profile_gpa_scale_positive CHECK (gpa_scale IS NULL OR gpa_scale > 0), 
	CONSTRAINT ck_profile_gpa_within_scale CHECK (gpa IS NULL OR (gpa >= 0 AND gpa_scale IS NOT NULL AND gpa <= gpa_scale)), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_student_profiles_user_id ON student_profiles (user_id);

CREATE TABLE study_settings (
	user_id UUID NOT NULL, 
	plan_signature VARCHAR(64), 
	plan_daily_hours INTEGER, 
	plan_generated_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE TABLE weekly_availability (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	weekday INTEGER NOT NULL, 
	hours INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_weekly_availability_user_weekday UNIQUE (user_id, weekday), 
	CONSTRAINT ck_weekly_availability_weekday CHECK (weekday BETWEEN 0 AND 6), 
	CONSTRAINT ck_weekly_availability_hours CHECK (hours BETWEEN 0 AND 12), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_weekly_availability_user_id ON weekly_availability (user_id);

CREATE TABLE exams (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	subject VARCHAR(120) NOT NULL, 
	exam_date DATE NOT NULL, 
	difficulty INTEGER NOT NULL, 
	course_id UUID, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_exam_difficulty CHECK (difficulty BETWEEN 1 AND 5), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE SET NULL
);

CREATE INDEX ix_exams_course_id ON exams (course_id);

CREATE INDEX ix_exams_user_id ON exams (user_id);

CREATE TABLE tasks (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	category VARCHAR(20) NOT NULL, 
	priority VARCHAR(10) NOT NULL, 
	due_date DATE, 
	start_time TIME WITHOUT TIME ZONE, 
	end_time TIME WITHOUT TIME ZONE, 
	location VARCHAR(200), 
	notes TEXT, 
	course_id UUID, 
	done BOOLEAN NOT NULL, 
	done_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_task_category CHECK (category IN ('assignment', 'meeting', 'errand', 'housework', 'personal', 'other')), 
	CONSTRAINT ck_task_priority CHECK (priority IN ('low', 'normal', 'high')), 
	CONSTRAINT ck_task_time_order CHECK (end_time IS NULL OR (start_time IS NOT NULL AND end_time > start_time)), 
	CONSTRAINT ck_task_time_needs_date CHECK (start_time IS NULL OR due_date IS NOT NULL), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(course_id) REFERENCES courses (id) ON DELETE SET NULL
);

CREATE INDEX ix_tasks_course_id ON tasks (course_id);

CREATE INDEX ix_tasks_user_due_date ON tasks (user_id, due_date);

CREATE TABLE study_tasks (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	exam_id UUID NOT NULL, 
	day DATE NOT NULL, 
	hours INTEGER NOT NULL, 
	done BOOLEAN NOT NULL, 
	done_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_study_task_exam_day UNIQUE (exam_id, day), 
	CONSTRAINT ck_study_task_hours_positive CHECK (hours > 0), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(exam_id) REFERENCES exams (id) ON DELETE CASCADE
);

CREATE INDEX ix_study_tasks_exam_id ON study_tasks (exam_id);

CREATE INDEX ix_study_tasks_user_day ON study_tasks (user_id, day);
