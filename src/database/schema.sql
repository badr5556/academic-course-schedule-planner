-- ============================================================================
-- Academic Course & Schedule Planner (CSAI 203 - Phase 4 & Bonus)
-- Relational Database Schema (3NF) - 15 Tables (11 Core + 4 Bonus)
-- Strictly aligned with PHASE 3 & CSAI 202 SQL DDL Standards
-- ============================================================================

PRAGMA foreign_keys = ON;

-- Drop tables in reverse dependency order for clean re-initialization
DROP TABLE IF EXISTS NOTIFICATIONS;
DROP TABLE IF EXISTS AUDIT_LOGS;
DROP TABLE IF EXISTS ADVISOR_REASSIGNMENT_LOG;
DROP TABLE IF EXISTS EXCEPTION_REQUESTS;
DROP TABLE IF EXISTS WAITLIST_ENTRIES;
DROP TABLE IF EXISTS ACADEMIC_RECORDS;
DROP TABLE IF EXISTS SCHEDULE_SECTIONS;
DROP TABLE IF EXISTS SCHEDULES;
DROP TABLE IF EXISTS COURSE_SECTIONS;
DROP TABLE IF EXISTS COURSE_PREREQUISITES;
DROP TABLE IF EXISTS COURSES;
DROP TABLE IF EXISTS SYSTEM_ADMINS;
DROP TABLE IF EXISTS STUDENTS;
DROP TABLE IF EXISTS ACADEMIC_ADVISORS;
DROP TABLE IF EXISTS USERS;

-- 1. USERS Table
CREATE TABLE USERS (
    userId   VARCHAR(36)  NOT NULL,
    name     VARCHAR(100) NOT NULL,
    email    VARCHAR(120) NOT NULL,
    password VARCHAR(255) NOT NULL,
    role     VARCHAR(20)  NOT NULL CHECK (role IN ('Student', 'AcademicAdvisor', 'SystemAdmin')),
    PRIMARY KEY (userId),
    UNIQUE (email)
);

-- 2. ACADEMIC_ADVISORS Table
CREATE TABLE ACADEMIC_ADVISORS (
    advisorId  VARCHAR(20) NOT NULL,
    userId     VARCHAR(36) NOT NULL,
    department VARCHAR(50) NOT NULL,
    PRIMARY KEY (advisorId),
    UNIQUE (userId),
    FOREIGN KEY (userId) REFERENCES USERS(userId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 3. STUDENTS Table
CREATE TABLE STUDENTS (
    studentId        VARCHAR(20)  NOT NULL,
    userId           VARCHAR(36)  NOT NULL,
    advisorId        VARCHAR(20)  NOT NULL,
    major            VARCHAR(50)  NOT NULL,
    semester         INT          NOT NULL CHECK (semester BETWEEN 1 AND 8),
    gpa              DECIMAL(3,2) NOT NULL CHECK (gpa BETWEEN 0.00 AND 4.00),
    cgpa             DECIMAL(3,2) NOT NULL CHECK (cgpa BETWEEN 0.00 AND 4.00),
    completedCredits INT          NOT NULL DEFAULT 0 CHECK (completedCredits >= 0),
    PRIMARY KEY (studentId),
    UNIQUE (userId),
    FOREIGN KEY (userId) REFERENCES USERS(userId)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (advisorId) REFERENCES ACADEMIC_ADVISORS(advisorId)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 4. SYSTEM_ADMINS Table
CREATE TABLE SYSTEM_ADMINS (
    adminId VARCHAR(20) NOT NULL,
    userId  VARCHAR(36) NOT NULL,
    PRIMARY KEY (adminId),
    UNIQUE (userId),
    FOREIGN KEY (userId) REFERENCES USERS(userId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 5. COURSES Table
CREATE TABLE COURSES (
    courseCode VARCHAR(15)  NOT NULL,
    courseName VARCHAR(100) NOT NULL,
    credits    INT          NOT NULL CHECK (credits BETWEEN 1 AND 6),
    PRIMARY KEY (courseCode)
);

-- 6. COURSE_PREREQUISITES Table
CREATE TABLE COURSE_PREREQUISITES (
    prereqId           VARCHAR(36) NOT NULL,
    courseCode         VARCHAR(15) NOT NULL,
    requiredCourseCode VARCHAR(15) NOT NULL,
    relationType       VARCHAR(15) NOT NULL CHECK (relationType IN ('Prerequisite', 'Corequisite')),
    PRIMARY KEY (prereqId),
    FOREIGN KEY (courseCode) REFERENCES COURSES(courseCode)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (requiredCourseCode) REFERENCES COURSES(courseCode)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 7. COURSE_SECTIONS Table
CREATE TABLE COURSE_SECTIONS (
    sectionId     VARCHAR(20)  NOT NULL,
    courseCode    VARCHAR(15)  NOT NULL,
    days          VARCHAR(20)  NOT NULL,
    timeSlot      VARCHAR(30)  NOT NULL,
    room          VARCHAR(20)  NOT NULL,
    instructor    VARCHAR(100) NOT NULL,
    capacity      INT          NOT NULL CHECK (capacity > 0),
    enrolledCount INT          NOT NULL DEFAULT 0 CHECK (enrolledCount >= 0 AND enrolledCount <= capacity),
    PRIMARY KEY (sectionId),
    FOREIGN KEY (courseCode) REFERENCES COURSES(courseCode)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 8. SCHEDULES Table
CREATE TABLE SCHEDULES (
    scheduleId     VARCHAR(36) NOT NULL,
    studentId      VARCHAR(20) NOT NULL,
    semester       VARCHAR(20) NOT NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Pending', 'Approved', 'Rejected', 'Completed')),
    advisorComment TEXT,
    PRIMARY KEY (scheduleId),
    FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 9. SCHEDULE_SECTIONS Table (Junction Table for M:N)
CREATE TABLE SCHEDULE_SECTIONS (
    scheduleId VARCHAR(36) NOT NULL,
    sectionId  VARCHAR(20) NOT NULL,
    PRIMARY KEY (scheduleId, sectionId),
    FOREIGN KEY (scheduleId) REFERENCES SCHEDULES(scheduleId)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (sectionId) REFERENCES COURSE_SECTIONS(sectionId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 10. ACADEMIC_RECORDS Table
CREATE TABLE ACADEMIC_RECORDS (
    recordId   VARCHAR(36) NOT NULL,
    studentId  VARCHAR(20) NOT NULL,
    courseCode VARCHAR(15) NOT NULL,
    grade      VARCHAR(5)  NOT NULL,
    semester   VARCHAR(20) NOT NULL,
    PRIMARY KEY (recordId),
    FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (courseCode) REFERENCES COURSES(courseCode)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- 11. WAITLIST_ENTRIES Table
CREATE TABLE WAITLIST_ENTRIES (
    entryId       VARCHAR(36) NOT NULL,
    studentId     VARCHAR(20) NOT NULL,
    sectionId     VARCHAR(20) NOT NULL,
    priorityScore FLOAT       NOT NULL,
    timestamp     DATETIME    NOT NULL,
    status        VARCHAR(20) NOT NULL DEFAULT 'Waiting' CHECK (status IN ('Waiting', 'Offered', 'Claimed', 'Expired')),
    PRIMARY KEY (entryId),
    FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId)
        ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (sectionId) REFERENCES COURSE_SECTIONS(sectionId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

-- 12. EXCEPTION_REQUESTS Table (Bonus FR-27)
CREATE TABLE EXCEPTION_REQUESTS (
    requestId        VARCHAR(36) NOT NULL,
    studentId        VARCHAR(20) NOT NULL,
    advisorId        VARCHAR(20),
    requestType      VARCHAR(30) NOT NULL CHECK (requestType IN ('CreditOverload', 'PrerequisiteWaiver', 'ClosedSectionOverride')),
    courseCode       VARCHAR(15),
    requestedCredits INT,
    reason           TEXT NOT NULL,
    status           VARCHAR(20) NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Approved', 'Rejected')),
    strategyUsed     VARCHAR(60),
    strategySummary  TEXT,
    decisionNote     TEXT,
    decidedBy        VARCHAR(36),
    createdAt        DATETIME NOT NULL,
    decidedAt        DATETIME,
    PRIMARY KEY (requestId),
    FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId) ON DELETE CASCADE,
    FOREIGN KEY (advisorId) REFERENCES ACADEMIC_ADVISORS(advisorId) ON DELETE SET NULL,
    FOREIGN KEY (decidedBy) REFERENCES USERS(userId) ON DELETE SET NULL
);

-- 13. ADVISOR_REASSIGNMENT_LOG Table (Bonus FR-28)
CREATE TABLE ADVISOR_REASSIGNMENT_LOG (
    logId        VARCHAR(36) NOT NULL,
    studentId    VARCHAR(20) NOT NULL,
    oldAdvisorId VARCHAR(20) NOT NULL,
    newAdvisorId VARCHAR(20) NOT NULL,
    reassignedBy VARCHAR(36) NOT NULL,
    reason       TEXT,
    reassignedAt DATETIME NOT NULL,
    PRIMARY KEY (logId),
    FOREIGN KEY (studentId) REFERENCES STUDENTS(studentId) ON DELETE CASCADE,
    FOREIGN KEY (oldAdvisorId) REFERENCES ACADEMIC_ADVISORS(advisorId),
    FOREIGN KEY (newAdvisorId) REFERENCES ACADEMIC_ADVISORS(advisorId),
    FOREIGN KEY (reassignedBy) REFERENCES USERS(userId)
);

-- 14. AUDIT_LOGS Table (Bonus FR-26)
CREATE TABLE AUDIT_LOGS (
    logId       VARCHAR(36)  NOT NULL,
    timestamp   DATETIME     NOT NULL,
    action      VARCHAR(60)  NOT NULL,
    status      VARCHAR(20)  NOT NULL CHECK (status IN ('SUCCESS', 'FAILURE', 'DENIED', 'CHALLENGE')),
    actorUserId VARCHAR(36),
    actorEmail  VARCHAR(120),
    actorRole   VARCHAR(30),
    httpMethod  VARCHAR(10)  NOT NULL,
    path        VARCHAR(255) NOT NULL,
    statusCode  INT          NOT NULL,
    ipAddress   VARCHAR(45),
    details     TEXT,
    PRIMARY KEY (logId)
);

CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON AUDIT_LOGS(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_action ON AUDIT_LOGS(action);
CREATE INDEX IF NOT EXISTS idx_audit_logs_status ON AUDIT_LOGS(status);

-- 15. NOTIFICATIONS Table (Bonus FR-29)
CREATE TABLE NOTIFICATIONS (
    notificationId  VARCHAR(36)  NOT NULL,
    userId          VARCHAR(36)  NOT NULL,
    category        VARCHAR(30)  NOT NULL CHECK (category IN ('Schedule', 'Exception', 'Waitlist', 'Deadline', 'Advisor', 'System')),
    title           VARCHAR(120) NOT NULL,
    message         TEXT         NOT NULL,
    relatedEntityId VARCHAR(36),
    isRead          INT          NOT NULL DEFAULT 0 CHECK (isRead IN (0, 1)),
    createdAt       DATETIME     NOT NULL,
    readAt          DATETIME,
    PRIMARY KEY (notificationId),
    FOREIGN KEY (userId) REFERENCES USERS(userId)
        ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON NOTIFICATIONS(userId, isRead, createdAt DESC);