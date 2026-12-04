-- ============================================================================
-- Academic Course & Schedule Planner (CSAI 203 - Phase 4)
-- Complete Seed Data (All Courses & Sections from courses.json + sch.json)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- 1. USERS
-- ----------------------------------------------------------------------------
INSERT INTO USERS (userId, name, email, password, role) VALUES
('USR-ADM-01', 'System Administrator', 'admin@zewailcity.edu.eg', 'admin123', 'SystemAdmin'),
('USR-ADV-01', 'Dr. Mayada Mansour Ali', 'mmansour@zewailcity.edu.eg', 'advisor123', 'AcademicAdvisor'),
('USR-ADV-02', 'Dr. Khaled El Sayed', 'kelsayed@zewailcity.edu.eg', 'advisor123', 'AcademicAdvisor'),
('USR-STU-01', 'Youssef Ahmed', 's-youssef@zewailcity.edu.eg', 'student123', 'Student'),
('USR-STU-02', 'Ziad Mohamed', 's-ziad@zewailcity.edu.eg', 'student123', 'Student'),
('USR-STU-03', 'Badr Mahmoud', 's-badr@zewailcity.edu.eg', 'student123', 'Student');

-- ----------------------------------------------------------------------------
-- 2. ACADEMIC_ADVISORS
-- ----------------------------------------------------------------------------
INSERT INTO ACADEMIC_ADVISORS (advisorId, userId, department) VALUES
('ADV-01', 'USR-ADV-01', 'CSAI'),
('ADV-02', 'USR-ADV-02', 'DSAI');

-- ----------------------------------------------------------------------------
-- 3. STUDENTS (semester 1..8)
-- ----------------------------------------------------------------------------
INSERT INTO STUDENTS (studentId, userId, advisorId, major, semester, gpa, cgpa, completedCredits) VALUES
('202400101', 'USR-STU-01', 'ADV-01', 'Software Development', 3, 3.65, 3.58, 22),
('202400102', 'USR-STU-02', 'ADV-01', 'Data Science & AI', 5, 3.40, 3.35, 54),
('202400103', 'USR-STU-03', 'ADV-02', 'Information Technology', 1, 0.00, 0.00, 0);

-- ----------------------------------------------------------------------------
-- 4. SYSTEM_ADMINS
-- ----------------------------------------------------------------------------
INSERT INTO SYSTEM_ADMINS (adminId, userId) VALUES
('ADM-01', 'USR-ADM-01');

-- ----------------------------------------------------------------------------
-- 5. COURSES (All 45 valid courses from courses.json + sch.json)
-- ----------------------------------------------------------------------------
INSERT INTO COURSES (courseCode, courseName, credits) VALUES
-- Core & CSAI Courses
('CSAI 100', 'Intro to Computational Science and AI', 1),
('CSAI 101', 'Fundamentals of Programming and Computer Science', 2),
('CSAI 102', 'Digital Logic and Computer Architecture', 3),
('CSAI 151', 'Object-Oriented Programming', 3),
('CSAI 201', 'Data Structures', 3),
('CSAI 202', 'Introduction to Database Systems', 3),
('CSAI 203', 'Introduction to Software Engineering', 3),
('CSAI 205', 'Fundamentals of Circuits and Electronics', 3),
('CSAI 252', 'Introduction to Computer Networks', 3),
('CSAI 301', 'Artificial Intelligence', 3),
('CSAI 302', 'Advanced Database Systems', 3),
('CSAI 498', 'Senior Project - Part 1', 1),
-- DSAI Courses
('DSAI 103', 'Data Acquisition in Data Science (ETL)', 3),
('DSAI 104', 'Knowledge Representation and Reasoning', 2),
('DSAI 203', 'Data Integration and Visualization', 3),
('DSAI 307', 'Statistical Inference', 2),
('DSAI 308', 'Deep Learning', 3),
('DSAI 402', 'Reinforcement Learning', 3),
('DSAI 403', 'Nature Inspired Computation', 3),
('DSAI 456', 'Speech Recognition', 3),
-- IT & ITNS Courses
('IT 101',   'Shell and Script Programming with UNIX', 2),
('IT 102',   'Ethical Hacking and Defense', 2),
('IT 103',   'Fundamentals of Information and Communication Systems', 2),
('IT 205',   'Enterprise System Architecture', 2),
('IT 308',   'Cloud Computing Architecture', 2),
('ITNS 301', 'Network Administration', 2),
('ITNS 403', 'Storage Area Networks', 3),
('ITNS 404', 'Net Performance Monitoring & Trbl-shooting', 3),
('ITNS 406', 'Network Resilience and Hardening', 3),
('IT 402',   'Fundamentals of Cybersecurity & Encryption', 3),
('IT 411',   'Enterprise Resources Planning', 3),
-- Software Development Courses
('SW 151',   'Computer Architecture and Organization', 3),
('SW 252',   'Embedded Systems', 3),
('SW 301',   'Object-Oriented Analysis and Design', 3),
('SW 302',   'User Interface Development', 3),
('SWAPD 301','Software Systems Requirements Dev', 3),
('SWGCG 301','Computer Graphics and Multimedia Systems', 3),
('SWHCI 301','Prototyping Algorithmic Experiences', 3),
('SW 401',   'Parallel and Distributed Computing', 3),
('SWAPD 401','Software Testing, Validation, and QA', 3),
('SWAPD 402','Mobile Application Development', 3),
('SW 402',   'Software Project Management', 3),
('SWGCG 401','Design & Geom Modeling for Vis & Comm', 3),
('SWGCG 402','Visual Effects Production', 3),
('SWHCI 401','Human Information Processing and AI', 3),
('SWHCI 402','AI Based Products and Services', 3),
-- Math & Physics Courses
('MATH 103', 'Calculus for Computational Sciences', 3),
('MATH 104', 'Linear Algebra', 3),
('MATH 105', 'Probability and Statistics', 3),
('MATH 205', 'Discrete Mathematics for Computational Sciences', 3),
('MATH 303', 'Linear and Non-linear Programming for CS', 3),
('PHYS 103', 'Physics 1', 3),
('PHYS 104', 'Physics 2', 3),
-- Humanities / SCH Courses (from sch.json)
('SCH 105',  'Critical Thinking', 2),
('SCH 110',  'Creativity and Innovation', 2),
('SCH 163',  'Sustain, Social & Ethical Issues in Comp', 2),
('SCH 201',  'World Literature', 2),
('SCH 244',  'Leadership & Professionalism', 2),
('SCH 258',  'Arabic Literature', 2),
('SCH 260',  'Philosophical Thinking', 2),
('SCH 261',  'Engineering Project Management', 2),
('SCH 262',  'Engineering Project Economics', 2),
('SCH 263',  'Engineering Ethics and Safety', 2),
('SCH 264',  'Intro to Entrepreneurship & Small Mangm', 2),
('SCH 273',  'Cognitive Psychology', 2),
('SCH 277',  'Positive Psychology', 2);

-- ----------------------------------------------------------------------------
-- 6. COURSE_PREREQUISITES
-- ----------------------------------------------------------------------------
INSERT INTO COURSE_PREREQUISITES (prereqId, courseCode, requiredCourseCode, relationType) VALUES
('PRQ-01', 'CSAI 151', 'CSAI 101', 'Prerequisite'),
('PRQ-02', 'CSAI 201', 'CSAI 151', 'Prerequisite'),
('PRQ-03', 'CSAI 202', 'CSAI 101', 'Prerequisite'),
('PRQ-04', 'CSAI 203', 'CSAI 201', 'Prerequisite'),
('PRQ-05', 'CSAI 301', 'CSAI 201', 'Prerequisite'),
('PRQ-06', 'CSAI 302', 'CSAI 202', 'Prerequisite'),
('PRQ-07', 'DSAI 308', 'CSAI 301', 'Prerequisite'),
('PRQ-08', 'MATH 104', 'MATH 103', 'Prerequisite'),
('PRQ-09', 'MATH 105', 'MATH 104', 'Prerequisite'),
('PRQ-10', 'PHYS 104', 'PHYS 103', 'Prerequisite'),
('PRQ-11', 'SW 301',   'CSAI 151', 'Prerequisite'),
('PRQ-12', 'SWAPD 401','CSAI 203', 'Prerequisite');

-- ----------------------------------------------------------------------------
-- 7. COURSE_SECTIONS (All Assigned Sections + Single-Unassigned Courses)
-- ----------------------------------------------------------------------------
INSERT INTO COURSE_SECTIONS (sectionId, courseCode, days, timeSlot, room, instructor, capacity, enrolledCount) VALUES
-- CSAI 100
('CSAI100-LEC-01', 'CSAI 100', 'Wed', '11:00 AM - 12:00 PM', 'G008-C', 'Khaled El Sayed El Sayed', 60, 42),

-- CSAI 101
('CSAI101-LEC-03', 'CSAI 101', 'Wed', '08:00 AM - 10:00 AM', 'G033B',  'Ghada Dahy', 45, 31),
('CSAI101-LEC-04', 'CSAI 101', 'Wed', '10:00 AM - 12:00 PM', 'F009-D', 'Ghada Dahy', 45, 29),
('CSAI101-LAB-07', 'CSAI 101', 'Wed', '10:00 AM - 12:00 PM', 'G0012D', 'Ghada Dahy', 25, 18),
('CSAI101-LAB-08', 'CSAI 101', 'Wed', '10:00 AM - 12:00 PM', 'G007D',  'Ghada Dahy', 25, 15),
('CSAI101-LAB-09', 'CSAI 101', 'Mon', '10:00 AM - 12:00 PM', 'G015-D', 'Ghada Dahy', 25, 20),
('CSAI101-LAB-10', 'CSAI 101', 'Tue', '02:00 PM - 04:00 PM', 'G009-D', 'Ghada Dahy', 25, 14),
('CSAI101-LAB-11', 'CSAI 101', 'Sun', '12:00 PM - 02:00 PM', 'G012-E', 'Ghada Dahy', 25, 19),
('CSAI101-LAB-12', 'CSAI 101', 'Sun', '12:00 PM - 02:00 PM', 'G011-E', 'Ghada Dahy', 25, 17),
('CSAI101-LEC-06', 'CSAI 101', 'Tue', '10:00 AM - 12:00 PM', 'G033B',  'Ibrahim Eldesouky', 45, 35),
('CSAI101-LEC-07', 'CSAI 101', 'Tue', '12:00 PM - 02:00 PM', 'F011-E', 'Ibrahim Eldesouky', 45, 28),
('CSAI101-LAB-16', 'CSAI 101', 'Sun', '12:00 PM - 02:00 PM', 'G0011D', 'Ibrahim Eldesouky', 25, 16),
('CSAI101-LAB-17', 'CSAI 101', 'Sun', '12:00 PM - 02:00 PM', 'G0012D', 'Ibrahim Eldesouky', 25, 21),
('CSAI101-LAB-18', 'CSAI 101', 'Sun', '08:00 AM - 10:00 AM', 'G0012D', 'Ibrahim Eldesouky', 25, 12),
('CSAI101-LAB-19', 'CSAI 101', 'Sun', '02:00 PM - 04:00 PM', 'G0011D', 'Ibrahim Eldesouky', 25, 18),
('CSAI101-LAB-20', 'CSAI 101', 'Sun', '02:00 PM - 04:00 PM', 'G0010D', 'Ibrahim Eldesouky', 25, 15),

-- CSAI 102
('CSAI102-LEC-03', 'CSAI 102', 'Sun', '12:00 PM - 02:00 PM', 'TBA',    'Elmahdy Maree Maree', 45, 30),
('CSAI102-LEC-04', 'CSAI 102', 'Sun', '02:00 PM - 04:00 PM', 'G019-B', 'Elmahdy Maree Maree', 45, 33),
('CSAI102-LAB-07', 'CSAI 102', 'Tue', '02:00 PM - 04:00 PM', 'G016-E', 'Elmahdy Maree Maree', 25, 19),
('CSAI102-LAB-08', 'CSAI 102', 'Wed', '04:00 PM - 06:00 PM', 'G008-E', 'Elmahdy Maree Maree', 25, 14),
('CSAI102-LAB-09', 'CSAI 102', 'Wed', '10:00 AM - 12:00 PM', 'G020-E', 'Elmahdy Maree Maree', 25, 20),
('CSAI102-LAB-10', 'CSAI 102', 'Mon', '10:00 AM - 12:00 PM', 'G020-E', 'Elmahdy Maree Maree', 25, 18),
('CSAI102-LAB-11', 'CSAI 102', 'Mon', '10:00 AM - 12:00 PM', 'G008-E', 'Elmahdy Maree Maree', 25, 16),
('CSAI102-LAB-12', 'CSAI 102', 'Mon', '04:00 PM - 06:00 PM', 'G008-E', 'Elmahdy Maree Maree', 25, 13),
('CSAI102-LEC-06', 'CSAI 102', 'Tue', '12:00 PM - 02:00 PM', 'G008-C', 'Mohamed Ghalwash', 45, 37),
('CSAI102-LAB-16', 'CSAI 102', 'Sun', '02:00 PM - 04:00 PM', 'G020-E', 'Mohamed Ghalwash', 25, 22),
('CSAI102-LAB-17', 'CSAI 102', 'Sun', '08:00 AM - 10:00 AM', 'G020-E', 'Mohamed Ghalwash', 25, 15),
('CSAI102-LAB-18', 'CSAI 102', 'Sun', '12:00 PM - 02:00 PM', 'G020-E', 'Mohamed Ghalwash', 25, 19),
('CSAI102-LEC-07', 'CSAI 102', 'Sun', '12:00 PM - 02:00 PM', 'G011-B', 'Ibrahim Swelam', 45, 27),
('CSAI102-LAB-19', 'CSAI 102', 'Tue', '08:00 AM - 10:00 AM', 'G016-E', 'Ibrahim Swelam', 25, 14),
('CSAI102-LAB-20', 'CSAI 102', 'Mon', '08:00 AM - 10:00 AM', 'G020-E', 'Ibrahim Swelam', 25, 17),

-- CSAI 201 (Assigned instructors only; unassigned labs 13..16 excluded)
('CSAI201-LEC-01', 'CSAI 201', 'Tue', '12:00 PM - 02:00 PM', 'G038B',  'Mayada Mansour Ali', 45, 36),
('CSAI201-LAB-01', 'CSAI 201', 'Wed', '02:00 PM - 04:00 PM', 'G012-E', 'Mayada Mansour Ali', 25, 21),
('CSAI201-LAB-02', 'CSAI 201', 'Wed', '10:00 AM - 12:00 PM', 'G012-E', 'Mayada Mansour Ali', 25, 19),
('CSAI201-LAB-03', 'CSAI 201', 'Wed', '02:00 PM - 04:00 PM', 'G013-E', 'Mayada Mansour Ali', 25, 17),
('CSAI201-LAB-04', 'CSAI 201', 'Wed', '10:00 AM - 12:00 PM', 'G013-E', 'Mayada Mansour Ali', 25, 15),
('CSAI201-LEC-02', 'CSAI 201', 'Tue', '02:00 PM - 04:00 PM', 'G038B',  'Elmahdy Maree Maree', 45, 31),
('CSAI201-LEC-04', 'CSAI 201', 'Tue', '12:00 PM - 02:00 PM', 'G025B',  'Elmahdy Maree Maree', 45, 29),
('CSAI201-LEC-03', 'CSAI 201', 'Wed', '08:00 AM - 10:00 AM', 'G038B',  'Mohamed Elhalaby Elhalaby', 45, 34),
('CSAI201-LAB-05', 'CSAI 201', 'Wed', '04:00 PM - 06:00 PM', 'G013-E', 'Mohamed Elhalaby Elhalaby', 25, 14),
('CSAI201-LAB-06', 'CSAI 201', 'Wed', '02:00 PM - 04:00 PM', 'G014-E', 'Mohamed Elhalaby Elhalaby', 25, 18),
('CSAI201-LAB-07', 'CSAI 201', 'Sun', '12:00 PM - 02:00 PM', 'G007D',  'Mohamed Elhalaby Elhalaby', 25, 20),
('CSAI201-LAB-08', 'CSAI 201', 'Sun', '08:00 AM - 10:00 AM', 'G0010D', 'Mohamed Elhalaby Elhalaby', 25, 13),
('CSAI201-LAB-09', 'CSAI 201', 'Mon', '02:00 PM - 04:00 PM', 'G015-E', 'Mohamed Elhalaby Elhalaby', 25, 16),
('CSAI201-LAB-10', 'CSAI 201', 'Tue', '10:00 AM - 12:00 PM', 'G016-E', 'Mohamed Elhalaby Elhalaby', 25, 22),
('CSAI201-LAB-11', 'CSAI 201', 'Sun', '08:00 AM - 10:00 AM', 'G014-E', 'Mohamed Elhalaby Elhalaby', 25, 15),
('CSAI201-LAB-12', 'CSAI 201', 'Sun', '12:00 PM - 02:00 PM', 'G014-E', 'Mohamed Elhalaby Elhalaby', 25, 19),

-- CSAI 202 (Assigned instructors only; unassigned labs 09..16 excluded)
('CSAI202-LEC-01', 'CSAI 202', 'Mon', '10:00 AM - 12:00 PM', 'G038-B', 'Yousry Abdelazeem Abdelazeem', 45, 38),
('CSAI202-LEC-02', 'CSAI 202', 'Mon', '04:00 PM - 06:00 PM', 'G038B',  'Yousry Abdelazeem Abdelazeem', 45, 29),
('CSAI202-LAB-01', 'CSAI 202', 'Tue', '02:00 PM - 04:00 PM', 'G011-E', 'Yousry Abdelazeem Abdelazeem', 25, 21),
('CSAI202-LAB-02', 'CSAI 202', 'Tue', '10:00 AM - 12:00 PM', 'G011-E', 'Yousry Abdelazeem Abdelazeem', 25, 18),
('CSAI202-LAB-03', 'CSAI 202', 'Tue', '10:00 AM - 12:00 PM', 'G012-E', 'Yousry Abdelazeem Abdelazeem', 25, 20),
('CSAI202-LAB-04', 'CSAI 202', 'Tue', '10:00 AM - 12:00 PM', 'G015-D', 'Yousry Abdelazeem Abdelazeem', 25, 16),
('CSAI202-LAB-05', 'CSAI 202', 'Tue', '12:00 PM - 02:00 PM', 'G015-D', 'Yousry Abdelazeem Abdelazeem', 25, 19),
('CSAI202-LAB-06', 'CSAI 202', 'Wed', '10:00 AM - 12:00 PM', 'G011-E', 'Yousry Abdelazeem Abdelazeem', 25, 17),
('CSAI202-LAB-07', 'CSAI 202', 'Wed', '04:00 PM - 06:00 PM', 'G016-E', 'Yousry Abdelazeem Abdelazeem', 25, 14),
('CSAI202-LAB-08', 'CSAI 202', 'Wed', '08:00 AM - 10:00 AM', 'G012-E', 'Yousry Abdelazeem Abdelazeem', 25, 15),
('CSAI202-LEC-03', 'CSAI 202', 'Sun', '10:00 AM - 12:00 PM', 'G033B',  'Ashraf Hendam Hendam', 45, 32),

-- CSAI 203 (Assigned only; Lab 01 full 25/25 to test FR-08 Waitlist; unassigned excluded)
('CSAI203-LEC-01', 'CSAI 203', 'Sun', '02:00 PM - 04:00 PM', 'G006-B', 'Mohamed Sami Rakha', 45, 39),
('CSAI203-LAB-01', 'CSAI 203', 'Mon', '04:00 PM - 06:00 PM', 'G0011D', 'Mohamed Sami Rakha', 25, 25),
('CSAI203-LAB-02', 'CSAI 203', 'Mon', '08:00 AM - 10:00 AM', 'G014-E', 'Mohamed Sami Rakha', 25, 18),
('CSAI203-LAB-03', 'CSAI 203', 'Mon', '04:00 PM - 06:00 PM', 'G014-E', 'Mohamed Sami Rakha', 25, 16),
('CSAI203-LAB-04', 'CSAI 203', 'Mon', '08:00 AM - 10:00 AM', 'G011-E', 'Mohamed Sami Rakha', 25, 14),
('CSAI203-LEC-02', 'CSAI 203', 'Sun', '08:00 AM - 10:00 AM', 'G035-B', 'Sabah Sayed Sayed', 45, 31),
('CSAI203-LAB-05', 'CSAI 203', 'Wed', '08:00 AM - 10:00 AM', 'G015-E', 'Sabah Sayed Sayed', 25, 17),
('CSAI203-LAB-06', 'CSAI 203', 'Mon', '02:00 PM - 04:00 PM', 'G009-D', 'Sabah Sayed Sayed', 25, 19),
('CSAI203-LAB-07', 'CSAI 203', 'Tue', '12:00 PM - 02:00 PM', 'G011-E', 'Sabah Sayed Sayed', 25, 21),
('CSAI203-LAB-08', 'CSAI 203', 'Tue', '08:00 AM - 10:00 AM', 'G011-E', 'Sabah Sayed Sayed', 25, 15),

-- CSAI 205
('CSAI205-LEC-01', 'CSAI 205', 'Mon', '08:00 AM - 10:00 AM', 'G019-B', 'Mohamed Maher Ata', 45, 30),
('CSAI205-LEC-02', 'CSAI 205', 'Mon', '02:00 PM - 04:00 PM', 'G025B',  'Mohamed Maher Ata', 45, 28),
('CSAI205-LEC-03', 'CSAI 205', 'Tue', '10:00 AM - 12:00 PM', 'G006-B', 'Mohamed Maher Ata', 45, 33),
('CSAI205-LAB-01', 'CSAI 205', 'Tue', '08:00 AM - 10:00 AM', 'G012-E', 'Mohamed Maher Ata', 25, 14),
('CSAI205-LAB-02', 'CSAI 205', 'Tue', '10:00 AM - 12:00 PM', 'G014-E', 'Mohamed Maher Ata', 25, 18),
('CSAI205-LAB-03', 'CSAI 205', 'Tue', '04:00 PM - 06:00 PM', 'G014-E', 'Mohamed Maher Ata', 25, 12),
('CSAI205-LAB-04', 'CSAI 205', 'Wed', '10:00 AM - 12:00 PM', 'G009-D', 'Mohamed Maher Ata', 25, 16),
('CSAI205-LAB-05', 'CSAI 205', 'Sun', '10:00 AM - 12:00 PM', 'S043-E', 'Mohamed Maher Ata', 25, 19),
('CSAI205-LAB-06', 'CSAI 205', 'Sun', '12:00 PM - 02:00 PM', 'S043-E', 'Mohamed Maher Ata', 25, 15),
('CSAI205-LAB-07', 'CSAI 205', 'Sun', '08:00 AM - 10:00 AM', 'S043-E', 'Mohamed Maher Ata', 25, 11),
('CSAI205-LAB-08', 'CSAI 205', 'Sun', '10:00 AM - 12:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 17),
('CSAI205-LAB-09', 'CSAI 205', 'Sun', '12:00 PM - 02:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 14),
('CSAI205-LAB-10', 'CSAI 205', 'Sun', '02:00 PM - 04:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 13),
('CSAI205-LAB-11', 'CSAI 205', 'Mon', '02:00 PM - 04:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 16),
('CSAI205-LAB-12', 'CSAI 205', 'Mon', '04:00 PM - 06:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 12),

-- CSAI 252 (Assigned instructors only; unassigned labs 22..23 excluded)
('CSAI252-LEC-03', 'CSAI 252', 'Wed', '02:00 PM - 04:00 PM', 'G011-B', 'Heba Aty Aty', 45, 34),
('CSAI252-LEC-04', 'CSAI 252', 'Wed', '08:00 AM - 10:00 AM', 'G019-B', 'Heba Aty Aty', 45, 29),
('CSAI252-LAB-07', 'CSAI 252', 'Sun', '10:00 AM - 12:00 PM', 'G012-E', 'Heba Aty Aty', 25, 18),
('CSAI252-LAB-08', 'CSAI 252', 'Sun', '08:00 AM - 10:00 AM', 'G013-E', 'Heba Aty Aty', 25, 14),
('CSAI252-LAB-09', 'CSAI 252', 'Sun', '10:00 AM - 12:00 PM', 'G013-E', 'Heba Aty Aty', 25, 19),
('CSAI252-LAB-10', 'CSAI 252', 'Mon', '04:00 PM - 06:00 PM', 'G011-E', 'Heba Aty Aty', 25, 15),
('CSAI252-LAB-11', 'CSAI 252', 'Mon', '02:00 PM - 04:00 PM', 'G011-E', 'Heba Aty Aty', 25, 17),
('CSAI252-LAB-12', 'CSAI 252', 'Mon', '02:00 PM - 04:00 PM', 'G012-E', 'Heba Aty Aty', 25, 16),
('CSAI252-LAB-16', 'CSAI 252', 'Mon', '10:00 AM - 12:00 PM', 'G012-E', 'Heba Aty Aty', 25, 20),
('CSAI252-LAB-17', 'CSAI 252', 'Mon', '04:00 PM - 06:00 PM', 'G013-E', 'Heba Aty Aty', 25, 13),
('CSAI252-LAB-18', 'CSAI 252', 'Mon', '10:00 AM - 12:00 PM', 'G013-E', 'Heba Aty Aty', 25, 18),
('CSAI252-LEC-07', 'CSAI 252', 'Thu', '10:00 AM - 12:00 PM', 'Online', 'Tarek Mohamed Salem', 60, 44),
('CSAI252-LAB-19', 'CSAI 252', 'Mon', '08:00 AM - 10:00 AM', 'G013-E', 'Mohamed ElMikaty', 25, 15),
('CSAI252-LAB-20', 'CSAI 252', 'Sun', '10:00 AM - 12:00 PM', 'G014-E', 'Mohamed ElMikaty', 25, 17),
('CSAI252-LAB-21', 'CSAI 252', 'Wed', '02:00 PM - 04:00 PM', 'G0010D', 'Mohamed ElMikaty', 25, 16),

-- CSAI 301 (Assigned only; unassigned labs 05..06 excluded)
('CSAI301-LEC-01', 'CSAI 301', 'Sun', '10:00 AM - 12:00 PM', 'G011-B', 'Sabah Sayed Sayed', 45, 33),
('CSAI301-LAB-01', 'CSAI 301', 'Mon', '10:00 AM - 12:00 PM', 'G016-E', 'Sabah Sayed Sayed', 25, 19),
('CSAI301-LAB-02', 'CSAI 301', 'Mon', '08:00 AM - 10:00 AM', 'G016-E', 'Sabah Sayed Sayed', 25, 15),
('CSAI301-LAB-03', 'CSAI 301', 'Mon', '10:00 AM - 12:00 PM', 'G0012D', 'Sabah Sayed Sayed', 25, 20),
('CSAI301-LAB-04', 'CSAI 301', 'Mon', '04:00 PM - 06:00 PM', 'G0012D', 'Sabah Sayed Sayed', 25, 14),

-- CSAI 302
('CSAI302-LEC-01', 'CSAI 302', 'Tue', '02:00 PM - 04:00 PM', 'G006-B', 'Yousry Abdelazeem Abdelazeem', 40, 29),
('CSAI302-LAB-01', 'CSAI 302', 'Wed', '02:00 PM - 04:00 PM', 'G015-E', 'Yousry Abdelazeem Abdelazeem', 25, 18),
('CSAI302-LAB-02', 'CSAI 302', 'Wed', '10:00 AM - 12:00 PM', 'G015-E', 'Yousry Abdelazeem Abdelazeem', 25, 16),
('CSAI302-LAB-03', 'CSAI 302', 'Mon', '02:00 PM - 04:00 PM', 'G013-E', 'Yousry Abdelazeem Abdelazeem', 25, 19),
('CSAI302-LAB-04', 'CSAI 302', 'Wed', '10:00 AM - 12:00 PM', 'G014-E', 'Yousry Abdelazeem Abdelazeem', 25, 14),

-- DSAI Courses
('DSAI104-LEC-01', 'DSAI 104', 'Thu', '04:00 PM - 06:00 PM', 'Online', 'Saeed Mohsen', 50, 34),
('DSAI104-LAB-01', 'DSAI 104', 'Tue', '04:00 PM - 06:00 PM', 'G007D',  'Saeed Mohsen', 25, 18),
('DSAI203-LEC-01', 'DSAI 203', 'Tue', '08:00 AM - 10:00 AM', 'G006-B', 'Saeed Mohsen', 40, 27),
('DSAI203-LAB-01', 'DSAI 203', 'Wed', '08:00 AM - 10:00 AM', 'G0012D', 'Saeed Mohsen', 25, 15),
('DSAI203-LAB-02', 'DSAI 203', 'Wed', '08:00 AM - 10:00 AM', 'S001-A', 'Saeed Mohsen', 25, 16),
('DSAI203-LAB-03', 'DSAI 203', 'Wed', '10:00 AM - 12:00 PM', 'S001-A', 'Saeed Mohsen', 25, 19),
('DSAI203-LAB-04', 'DSAI 203', 'Wed', '02:00 PM - 04:00 PM', 'S001-A', 'Saeed Mohsen', 25, 14),
('DSAI203-LEC-02', 'DSAI 203', 'Mon', '10:00 AM - 12:00 PM', 'G033B',  'Mohamed Elhalaby Elhalaby', 40, 31),
('DSAI203-LEC-03', 'DSAI 203', 'Mon', '08:00 AM - 10:00 AM', 'G033B',  'Mohamed Elhalaby Elhalaby', 40, 26),
('DSAI203-LAB-05', 'DSAI 203', 'Wed', '04:00 PM - 06:00 PM', 'S001-A', 'Mohamed Elhalaby Elhalaby', 25, 15),
('DSAI203-LAB-06', 'DSAI 203', 'Tue', '08:00 AM - 10:00 AM', 'S001-A', 'Mohamed Elhalaby Elhalaby', 25, 17),
('DSAI203-LAB-07', 'DSAI 203', 'Tue', '12:00 PM - 02:00 PM', 'S001-A', 'Mohamed Elhalaby Elhalaby', 25, 18),
('DSAI203-LAB-08', 'DSAI 203', 'Tue', '10:00 AM - 12:00 PM', 'S001-A', 'Mohamed Elhalaby Elhalaby', 25, 20),
('DSAI203-LAB-09', 'DSAI 203', 'Wed', '10:00 AM - 12:00 PM', 'S043-E', 'Mohamed Elhalaby Elhalaby', 25, 16),
('DSAI203-LAB-10', 'DSAI 203', 'Wed', '08:00 AM - 10:00 AM', 'S043-E', 'Mohamed Elhalaby Elhalaby', 25, 13),
('DSAI203-LAB-11', 'DSAI 203', 'Wed', '02:00 PM - 04:00 PM', 'S043-E', 'Mohamed Elhalaby Elhalaby', 25, 15),
('DSAI203-LAB-12', 'DSAI 203', 'Wed', '04:00 PM - 06:00 PM', 'S043-E', 'Mohamed Elhalaby Elhalaby', 25, 14),
('DSAI307-LEC-01', 'DSAI 307', 'Sun', '08:00 AM - 10:00 AM', 'G011-B', 'Rasha Mohamed Mandouh', 40, 29),
('DSAI307-LAB-01', 'DSAI 307', 'Mon', '08:00 AM - 10:00 AM', 'S043-E', 'Rasha Mohamed Mandouh', 25, 17),
('DSAI307-LAB-02', 'DSAI 307', 'Tue', '08:00 AM - 10:00 AM', 'S043-E', 'Rasha Mohamed Mandouh', 25, 15),
('DSAI307-LAB-03', 'DSAI 307', 'Mon', '10:00 AM - 12:00 PM', 'S001-A', 'Rasha Mohamed Mandouh', 25, 18),
('DSAI307-LAB-04', 'DSAI 307', 'Tue', '02:00 PM - 04:00 PM', 'S043-E', 'Rasha Mohamed Mandouh', 25, 16),
('DSAI308-LEC-01', 'DSAI 308', 'Tue', '12:00 PM - 02:00 PM', 'F30-B4', 'Khaled El Sayed El Sayed', 40, 32),
('DSAI308-LAB-01', 'DSAI 308', 'Sun', '12:00 PM - 02:00 PM', 'G016-E', 'Khaled El Sayed El Sayed', 25, 20),
('DSAI308-LAB-02', 'DSAI 308', 'Tue', '04:00 PM - 06:00 PM', 'G0010D', 'Khaled El Sayed El Sayed', 25, 15),
('DSAI308-LAB-03', 'DSAI 308', 'Wed', '10:00 AM - 12:00 PM', 'G006-D', 'Khaled El Sayed El Sayed', 25, 18),
('DSAI402-LEC-01', 'DSAI 402', 'Mon', '02:00 PM - 04:00 PM', 'F25-B4', 'Mohamed Ghalwash', 40, 28),
('DSAI402-LAB-01', 'DSAI 402', 'Tue', '04:00 PM - 06:00 PM', 'S001-A', 'Mohamed Ghalwash', 25, 16),
('DSAI402-LAB-02', 'DSAI 402', 'Wed', '02:00 PM - 04:00 PM', 'G020-E', 'Mohamed Ghalwash', 25, 14),
('DSAI402-LAB-03', 'DSAI 402', 'Wed', '04:00 PM - 06:00 PM', 'G012-E', 'Mohamed Ghalwash', 25, 15),
('DSAI403-LEC-01', 'DSAI 403', 'Tue', '08:00 AM - 10:00 AM', 'G004-C', 'Mohamed Maher Ata', 40, 26),
('DSAI403-LAB-01', 'DSAI 403', 'Tue', '10:00 AM - 12:00 PM', 'S043-E', 'Mohamed Maher Ata', 25, 15),
('DSAI403-LAB-02', 'DSAI 403', 'Sun', '04:00 PM - 06:00 PM', 'S001-A', 'Mohamed Maher Ata', 25, 14),
('DSAI403-LAB-03', 'DSAI 403', 'Sun', '02:00 PM - 04:00 PM', 'G009-D', 'Mohamed Maher Ata', 25, 17),
('DSAI456-LEC-01', 'DSAI 456', 'Mon', '08:00 AM - 10:00 AM', 'G035-B', 'Mohamed Ghalwash', 40, 24),
('DSAI456-LAB-01', 'DSAI 456', 'Mon', '10:00 AM - 12:00 PM', 'S043-E', 'Mohamed Ghalwash', 25, 14),
('DSAI456-LAB-02', 'DSAI 456', 'Tue', '12:00 PM - 02:00 PM', 'S043-E', 'Mohamed Ghalwash', 25, 16),
('DSAI456-LAB-03', 'DSAI 456', 'Tue', '04:00 PM - 06:00 PM', 'S043-E', 'Mohamed Ghalwash', 25, 13),

-- IT & ITNS Courses
('IT205-LEC-01',   'IT 205',   'Wed', '08:00 AM - 10:00 AM', 'F022-E', 'Mohamed Mahdy', 40, 25),
('IT205-LAB-01',   'IT 205',   'Mon', '02:00 PM - 04:00 PM', 'S043-E', 'Mohamed Mahdy', 25, 16),
('IT308-LEC-01',   'IT 308',   'Tue', '12:00 PM - 02:00 PM', 'F031B4', 'Sahar Abdel Rahman', 40, 28),
('IT308-LAB-01',   'IT 308',   'Tue', '02:00 PM - 04:00 PM', 'S001-A', 'Sahar Abdel Rahman', 25, 18),
('ITNS301-LEC-01', 'ITNS 301', 'Thu', '02:00 PM - 04:00 PM', 'Online', 'Tarek Mohamed Salem', 50, 32),
('ITNS301-LAB-01', 'ITNS 301', 'Mon', '10:00 AM - 12:00 PM', 'G009-D', 'Tarek Mohamed Salem', 25, 19),
('ITNS403-LEC-01', 'ITNS 403', 'Thu', '08:00 AM - 10:00 AM', 'Online', 'Tarek Mohamed Salem', 50, 29),
('ITNS403-LAB-01', 'ITNS 403', 'Sun', '12:00 PM - 02:00 PM', 'G009-D', 'Tarek Mohamed Salem', 25, 17),
('ITNS404-LEC-01', 'ITNS 404', 'Thu', '04:00 PM - 06:00 PM', 'Online', 'Mohamed Mahdy', 50, 30),
('ITNS404-LAB-01', 'ITNS 404', 'Mon', '10:00 AM - 12:00 PM', 'G011-E', 'Mohamed Mahdy', 25, 18),
('ITNS406-LEC-01', 'ITNS 406', 'Tue', '02:00 PM - 04:00 PM', 'G008-B', 'Mohamed Mahdy', 40, 27),
('ITNS406-LAB-01', 'ITNS 406', 'Mon', '08:00 AM - 10:00 AM', 'S001-A', 'Mohamed Mahdy', 25, 16),
('IT402-LEC-01',   'IT 402',   'Tue', '10:00 AM - 12:00 PM', 'G018-E', 'Sahar Abdel Rahman', 40, 31),
('IT402-LAB-01',   'IT 402',   'Wed', '04:00 PM - 06:00 PM', 'G015-E', 'Sahar Abdel Rahman', 25, 19),
('IT411-LEC-01',   'IT 411',   'Mon', '02:00 PM - 04:00 PM', 'G033B',  'Sahar Abdel Rahman', 40, 26),
('IT411-LAB-01',   'IT 411',   'Mon', '04:00 PM - 06:00 PM', 'G009-D', 'Sahar Abdel Rahman', 25, 15),

-- Software Development Courses
-- SW 301 (Single unassigned instructor block -> kept as Instructor Not Assigned)
('SW301-LEC-01',   'SW 301',   'Sun', '08:00 AM - 10:00 AM', 'G007-C', 'Instructor Not Assigned', 40, 22),
('SW301-LAB-01',   'SW 301',   'Sun', '12:00 PM - 02:00 PM', 'F012-E', 'Instructor Not Assigned', 25, 14),
('SW301-LAB-02',   'SW 301',   'Sun', '02:00 PM - 04:00 PM', 'F011-D', 'Instructor Not Assigned', 25, 12),
-- SW 252 (Assigned only; unassigned labs 02..03 excluded)
('SW252-LEC-01',   'SW 252',   'Wed', '10:00 AM - 12:00 PM', 'F006-D', 'Manar Shaker', 40, 28),
('SW252-LAB-01',   'SW 252',   'Tue', '10:00 AM - 12:00 PM', 'G015-E', 'Manar Shaker', 25, 19),
-- SW 302 (Assigned only; unassigned labs 02..03 excluded)
('SW302-LEC-01',   'SW 302',   'Mon', '10:00 AM - 12:00 PM', 'F019-E', 'Mohamed Sami Rakha', 40, 31),
('SW302-LAB-01',   'SW 302',   'Tue', '08:00 AM - 10:00 AM', 'G015-D', 'Mohamed Sami Rakha', 25, 20),
-- SWAPD 301 (Assigned only; unassigned lab 02 excluded)
('SWAPD301-LEC-01','SWAPD 301','Wed', '02:00 PM - 04:00 PM', 'F012-E', 'Dina Ezzat', 40, 27),
('SWAPD301-LAB-01','SWAPD 301','Wed', '08:00 AM - 10:00 AM', 'G014-E', 'Dina Ezzat', 25, 18),
-- SWGCG 301
('SWGCG301-LEC-01','SWGCG 301','Mon', '08:00 AM - 10:00 AM', 'F009-D', 'Yahia Zakaria Abd El-Samee El-Wahed', 40, 25),
('SWGCG301-LAB-01','SWGCG 301','Sun', '04:00 PM - 06:00 PM', 'G017-E', 'Yahia Zakaria Abd El-Samee El-Wahed', 25, 16),
-- SWHCI 301
('SWHCI301-LEC-01','SWHCI 301','Thu', '12:00 PM - 02:00 PM', 'Online', 'Hussein Jad', 50, 33),
('SWHCI301-LAB-01','SWHCI 301','Sun', '02:00 PM - 04:00 PM', 'G015-D', 'Hussein Jad', 25, 19),
-- SW 401
('SW401-LEC-01',   'SW 401',   'Sun', '10:00 AM - 12:00 PM', 'F008-E', 'Samar Elbedwehy', 40, 29),
('SW401-LAB-01',   'SW 401',   'Mon', '02:00 PM - 04:00 PM', 'G016-E', 'Samar Elbedwehy', 25, 17),
('SW401-LAB-02',   'SW 401',   'Mon', '04:00 PM - 06:00 PM', 'G015-E', 'Samar Elbedwehy', 25, 14),
-- SWAPD 401 (Single unassigned instructor block -> kept as Instructor Not Assigned)
('SWAPD401-LEC-01','SWAPD 401','Tue', '04:00 PM - 06:00 PM', 'F015-D', 'Instructor Not Assigned', 40, 21),
('SWAPD401-LAB-01','SWAPD 401','Wed', '08:00 AM - 10:00 AM', 'G016-E', 'Instructor Not Assigned', 25, 13),
('SWAPD401-LAB-02','SWAPD 401','Wed', '10:00 AM - 12:00 PM', 'G016-E', 'Instructor Not Assigned', 25, 11),
-- SWAPD 402
('SWAPD402-LEC-01','SWAPD 402','Tue', '10:00 AM - 12:00 PM', 'F012-D', 'Yousry Abdelazeem Abdelazeem', 40, 30),
('SWAPD402-LAB-01','SWAPD 402','Wed', '10:00 AM - 12:00 PM', 'F013-E', 'Yousry Abdelazeem Abdelazeem', 25, 21),
-- SW 402 (Single unassigned instructor block -> kept as Instructor Not Assigned)
('SW402-LEC-01',   'SW 402',   'Tue', '02:00 PM - 04:00 PM', 'F006-D', 'Instructor Not Assigned', 40, 23),
('SW402-LAB-01',   'SW 402',   'Sun', '08:00 AM - 10:00 AM', 'F016-E', 'Instructor Not Assigned', 25, 12),
('SW402-LAB-02',   'SW 402',   'Sun', '08:00 AM - 10:00 AM', 'G009-D', 'Instructor Not Assigned', 25, 14),
-- SWGCG 401 (Single unassigned instructor block -> kept as Instructor Not Assigned)
('SWGCG401-LEC-01','SWGCG 401','Sun', '12:00 PM - 02:00 PM', 'G018-E', 'Instructor Not Assigned', 40, 19),
('SWGCG401-LAB-01','SWGCG 401','Tue', '04:00 PM - 06:00 PM', 'G015-E', 'Instructor Not Assigned', 25, 11),
-- SWGCG 402
('SWGCG402-LEC-01','SWGCG 402','Thu', '08:00 AM - 10:00 AM', 'Online', 'Hussein Jad', 50, 31),
('SWGCG402-LAB-01','SWGCG 402','Mon', '10:00 AM - 12:00 PM', 'G015-E', 'Hussein Jad', 25, 18),
-- SWHCI 401
('SWHCI401-LEC-01','SWHCI 401','Thu', '04:00 PM - 06:00 PM', 'University of Science and Technology', 'Sherif Hamdy ElGohary', 45, 29),
('SWHCI401-LAB-01','SWHCI 401','Sun', '04:00 PM - 06:00 PM', 'G015-E', 'Sherif Hamdy ElGohary', 25, 17),
-- SWHCI 402
('SWHCI402-LEC-01','SWHCI 402','Thu', '02:00 PM - 04:00 PM', 'Online', 'Hussein Jad', 50, 34),
('SWHCI402-LAB-01','SWHCI 402','Mon', '08:00 AM - 10:00 AM', 'G015-E', 'Hussein Jad', 25, 20),

-- MATH & PHYS Courses
-- MATH 103
('MATH103-LEC-04', 'MATH 103', 'Tue', '12:00 PM - 02:00 PM', 'G011-B', 'Azza Adel Ahmed Rabie', 50, 38),
('MATH103-LEC-06', 'MATH 103', 'Sun', '10:00 AM - 12:00 PM', 'G019-B', 'Azza Adel Ahmed Rabie', 50, 35),
('MATH103-TUT-08', 'MATH 103', 'Tue', '08:00 AM - 10:00 AM', 'F011-D', 'Azza Adel Ahmed Rabie', 30, 21),
('MATH103-TUT-09', 'MATH 103', 'Tue', '08:00 AM - 10:00 AM', 'F012-D', 'Azza Adel Ahmed Rabie', 30, 19),
('MATH103-TUT-10', 'MATH 103', 'Wed', '02:00 PM - 04:00 PM', 'F012-D', 'Azza Adel Ahmed Rabie', 30, 22),
('MATH103-TUT-12', 'MATH 103', 'Tue', '02:00 PM - 04:00 PM', 'F012-D', 'Azza Adel Ahmed Rabie', 30, 18),
('MATH103-TUT-14', 'MATH 103', 'Mon', '08:00 AM - 10:00 AM', 'F007-D', 'Ahmed Etman Etman', 30, 20),
('MATH103-TUT-17', 'MATH 103', 'Mon', '08:00 AM - 10:00 AM', 'F008-D', 'Ahmed Etman Etman', 30, 17),
('MATH103-TUT-19', 'MATH 103', 'Tue', '02:00 PM - 04:00 PM', 'F011-D', 'Ahmed Said abdelmawgoud', 30, 23),
('MATH103-TUT-20', 'MATH 103', 'Tue', '02:00 PM - 04:00 PM', 'F015-E', 'Ahmed Said abdelmawgoud', 30, 19),

-- MATH 104
('MATH104-LEC-01', 'MATH 104', 'Sun', '02:00 PM - 04:00 PM', 'G025B',  'Waleed Abdel Magued', 50, 37),
('MATH104-TUT-01', 'MATH 104', 'Mon', '08:00 AM - 10:00 AM', 'F012-D', 'Waleed Abdel Magued', 30, 21),
('MATH104-TUT-02', 'MATH 104', 'Sun', '04:00 PM - 06:00 PM', 'F012-D', 'Waleed Abdel Magued', 30, 18),
('MATH104-TUT-03', 'MATH 104', 'Tue', '12:00 PM - 02:00 PM', 'F011-E', 'Waleed Abdel Magued', 30, 22),
('MATH104-LEC-02', 'MATH 104', 'Wed', '04:00 PM - 06:00 PM', 'G004-C', 'Mohamed Fawzy Fawzy', 50, 34),
('MATH104-TUT-04', 'MATH 104', 'Sun', '12:00 PM - 02:00 PM', 'F009-D', 'Mohamed Fawzy Fawzy', 30, 20),
('MATH104-TUT-05', 'MATH 104', 'Sun', '12:00 PM - 02:00 PM', 'F014-E', 'Mohamed Fawzy Fawzy', 30, 19),
('MATH104-TUT-06', 'MATH 104', 'Mon', '08:00 AM - 10:00 AM', 'F013-E', 'Mohamed Fawzy Fawzy', 30, 16),

-- MATH 105 (Assigned only; unassigned tutorials 07..12 excluded)
('MATH105-LEC-01', 'MATH 105', 'Tue', '08:00 AM - 10:00 AM', 'G025B',  'Walaa El-Sharkawy El-Sharkawy', 50, 36),
('MATH105-TUT-01', 'MATH 105', 'Tue', '12:00 PM - 02:00 PM', 'G009-B', 'Walaa El-Sharkawy El-Sharkawy', 30, 22),
('MATH105-TUT-02', 'MATH 105', 'Wed', '04:00 PM - 06:00 PM', 'G009-B', 'Walaa El-Sharkawy El-Sharkawy', 30, 19),
('MATH105-TUT-03', 'MATH 105', 'Tue', '02:00 PM - 04:00 PM', 'G008-C', 'Walaa El-Sharkawy El-Sharkawy', 30, 21),
('MATH105-LEC-02', 'MATH 105', 'Wed', '02:00 PM - 04:00 PM', 'G019-B', 'Mohamed Amer', 50, 33),
('MATH105-TUT-04', 'MATH 105', 'Sun', '08:00 AM - 10:00 AM', 'G008-C', 'Mohamed Amer', 30, 18),
('MATH105-TUT-05', 'MATH 105', 'Tue', '08:00 AM - 10:00 AM', 'G008-C', 'Mohamed Amer', 30, 20),
('MATH105-TUT-06', 'MATH 105', 'Sun', '12:00 PM - 02:00 PM', 'G008-C', 'Mohamed Amer', 30, 17),
('MATH105-LEC-03', 'MATH 105', 'Tue', '10:00 AM - 12:00 PM', 'G025B',  'Ahmed El-Deeb', 50, 39),
('MATH105-LEC-04', 'MATH 105', 'Wed', '02:00 PM - 04:00 PM', 'G006-B', 'Ahmed El-Deeb', 50, 31),

-- MATH 205 (Assigned only; unassigned tutorial 01 excluded)
('MATH205-LEC-01', 'MATH 205', 'Wed', '10:00 AM - 12:00 PM', 'F012-D', 'Ahmed Etman Etman', 45, 29),

-- MATH 303
('MATH303-LEC-01', 'MATH 303', 'Wed', '08:00 AM - 10:00 AM', 'G006-B', 'Ahmed Abdelsamea', 45, 27),
('MATH303-TUT-01', 'MATH 303', 'Sun', '02:00 PM - 04:00 PM', 'F012-D', 'Ahmed Abdelsamea', 30, 18),
('MATH303-TUT-02', 'MATH 303', 'Sun', '12:00 PM - 02:00 PM', 'F013-E', 'Ahmed Abdelsamea', 30, 16),
('MATH303-TUT-03', 'MATH 303', 'Tue', '02:00 PM - 04:00 PM', 'F031B4', 'Ahmed Abdelsamea', 30, 19),

-- PHYS 104
('PHYS104-LEC-01', 'PHYS 104', 'Tue', '12:00 PM - 02:00 PM', 'G025B',  'Ashraf Abdelwahed', 50, 36),
('PHYS104-TUT-01', 'PHYS 104', 'Sun', '08:00 AM - 09:00 AM', 'F026B1', 'Ashraf Abdelwahed', 30, 20),
('PHYS104-TUT-02', 'PHYS 104', 'Sun', '09:00 AM - 10:00 AM', 'F026B1', 'Ashraf Abdelwahed', 30, 18),
('PHYS104-TUT-03', 'PHYS 104', 'Mon', '03:00 PM - 04:00 PM', 'F004-D', 'Ashraf Abdelwahed', 30, 21),
('PHYS104-TUT-04', 'PHYS 104', 'Mon', '02:00 PM - 03:00 PM', 'F014-E', 'Ashraf Abdelwahed', 30, 17),
('PHYS104-LAB-01', 'PHYS 104', 'Mon', '10:00 AM - 12:00 PM', 'S26-B3', 'Essam Mohamed Aly Karamani / Ashraf Abdelwahed', 25, 19),
('PHYS104-LAB-02', 'PHYS 104', 'Mon', '02:00 PM - 04:00 PM', 'S26-B3', 'Essam Mohamed Aly Karamani / Ashraf Abdelwahed', 25, 16),
('PHYS104-LAB-03', 'PHYS 104', 'Sun', '10:00 AM - 12:00 PM', 'S26-B3', 'Essam Mohamed Aly Karamani / Ashraf Abdelwahed', 25, 18),
('PHYS104-LAB-04', 'PHYS 104', 'Sun', '02:00 PM - 04:00 PM', 'S26-B3', 'Essam Mohamed Aly Karamani / Ashraf Abdelwahed', 25, 15),

-- All SCH Humanities Courses (from sch.json)
('SCH163-LEC-01',  'SCH 163',  'Thu', '10:00 AM - 12:00 PM', 'Online', 'Sherif Hamdy ElGohary', 50, 34),
('SCH105-LEC-01',  'SCH 105',  'Wed', '08:00 AM - 10:00 AM', 'F26-B4', 'Ahmed Hamdy', 45, 29),
('SCH105-LEC-02',  'SCH 105',  'Wed', '10:00 AM - 12:00 PM', 'F26-B4', 'Ahmed Hamdy', 45, 31),
('SCH110-LEC-01',  'SCH 110',  'Tue', '08:00 AM - 10:00 AM', 'F26-B4', 'Ahmed Hamdy', 45, 27),
('SCH201-LEC-01',  'SCH 201',  'Sun', '08:00 AM - 10:00 AM', 'F29-B4', 'Loubna Abdeltawab', 45, 26),
('SCH244-LEC-01',  'SCH 244',  'Wed', '02:00 PM - 04:00 PM', 'F29-B4', 'Hassan Darwish', 45, 32),
('SCH244-LEC-02',  'SCH 244',  'Sun', '08:00 PM - 10:00 PM', 'Online', 'Hassan Darwish', 50, 38),
('SCH258-LEC-01',  'SCH 258',  'Tue', '06:00 PM - 08:00 PM', 'Online', 'Samy Ahmed', 50, 29),
('SCH260-LEC-01',  'SCH 260',  'Tue', '10:00 AM - 12:00 PM', 'F30-B4', 'Ahmed Hamdy', 45, 28),
('SCH260-LEC-02',  'SCH 260',  'Tue', '12:00 PM - 02:00 PM', 'F012-E', 'Ahmed Hamdy', 45, 25),
('SCH261-LEC-01',  'SCH 261',  'Wed', '10:00 AM - 12:00 PM', 'G011-B', 'Hassan Darwish', 45, 33),
('SCH261-LEC-02',  'SCH 261',  'Wed', '07:00 PM - 09:00 PM', 'Online', 'Hassan Darwish', 50, 36),
('SCH261-LEC-03',  'SCH 261',  'Wed', '05:00 PM - 07:00 PM', 'Online', 'Hassan Darwish', 50, 31),
('SCH262-LEC-01',  'SCH 262',  'Tue', '10:00 AM - 12:00 PM', 'G009-B', 'Sherif Hamdy ElGohary', 45, 30),
('SCH263-LEC-01',  'SCH 263',  'Mon', '08:00 AM - 10:00 AM', 'F010-D', 'Ahmed Fahmy', 45, 29),
('SCH264-LEC-01',  'SCH 264',  'Tue', '12:00 PM - 02:00 PM', 'F012-D', 'Sherif Hamdy ElGohary', 45, 28),
('SCH273-LEC-01',  'SCH 273',  'Tue', '10:00 AM - 12:00 PM', 'F32-B4', 'Nashwa Abdel Tawab Soliman', 45, 34),
('SCH277-LEC-01',  'SCH 277',  'Tue', '12:00 PM - 02:00 PM', 'F004-D', 'Nashwa Abdel Tawab Soliman', 45, 32);

-- ----------------------------------------------------------------------------
-- 8. ACADEMIC_RECORDS (Historical grades for GPA & Degree Audit testing)
-- ----------------------------------------------------------------------------
INSERT INTO ACADEMIC_RECORDS (recordId, studentId, courseCode, grade, semester) VALUES
('REC-01', '202400101', 'CSAI 100', 'A',  'Fall 2025'),
('REC-02', '202400101', 'CSAI 101', 'A-', 'Fall 2025'),
('REC-03', '202400101', 'MATH 103', 'B+', 'Fall 2025'),
('REC-04', '202400101', 'CSAI 102', 'A',  'Spring 2026'),
('REC-05', '202400101', 'CSAI 151', 'B+', 'Spring 2026'),
('REC-06', '202400101', 'CSAI 201', 'A-', 'Spring 2026'),
('REC-07', '202400101', 'MATH 104', 'B',  'Spring 2026'),
('REC-08', '202400101', 'SCH 105',  'A',  'Spring 2026');

-- ----------------------------------------------------------------------------
-- 9. SCHEDULES & 10. SCHEDULE_SECTIONS (Pending schedule for Advisor FR-11)
-- ----------------------------------------------------------------------------
INSERT INTO SCHEDULES (scheduleId, studentId, semester, status, advisorComment) VALUES
('SCH-2026-01', '202400101', 'Fall 2026', 'Pending', NULL);

INSERT INTO SCHEDULE_SECTIONS (scheduleId, sectionId) VALUES
('SCH-2026-01', 'CSAI202-LEC-01'),
('SCH-2026-01', 'CSAI202-LAB-01'),
('SCH-2026-01', 'CSAI203-LEC-01'),
('SCH-2026-01', 'CSAI203-LAB-02');

-- ----------------------------------------------------------------------------
-- 11. WAITLIST_ENTRIES (For full section CSAI203-LAB-01 - FR-08)
-- ----------------------------------------------------------------------------
INSERT INTO WAITLIST_ENTRIES (entryId, studentId, sectionId, priorityScore, timestamp, status) VALUES
('WL-01', '202400102', 'CSAI203-LAB-01', 88.50, '2026-09-15 10:30:00', 'Waiting');