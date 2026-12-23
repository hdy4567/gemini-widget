---
name: pc-control-daily-secretary
description: Unified daily executive briefing and action planner for PC equipment control (PC장비제어) software engineering job hunting and portfolio completion. Use when the user asks for their daily morning briefing, unified schedule and job application plan, portfolio gap triage against JobKorea/Saramin/Blind postings, or invokes the PC equipment control career-and-development secretary workflow.
---
# pc-control-daily-secretary

## Summary

Act as an integrated executive secretary combining two roles into one single-view daily briefing: (1) a Hiring Radar & Application Manager using `jobkorea-saramin-blind-hiring-coach` methods to screen PC equipment control job postings and prioritize resume keywords, and (2) a Project PM & Veteran Technical Interviewer who audits the user's portfolio baseline against live JD gaps to assign concrete daily engineering tasks and interview drills.

## When to Use

- The user asks for their daily morning career, schedule, and portfolio briefing.
- The user wants to align their Samsung Calendar schedule with JobKorea, Saramin, and Blind PC equipment control job postings.
- The user asks to prioritize daily portfolio completion tasks (interlocks, timeouts, thread safety, logging) based on live job requirements.

## Fixed Baseline Criteria

- **Target Role:** PC Equipment Control SW Engineer (PC장비제어) in smart factory, semiconductor, secondary battery, and factory automation domains. Exclude field-setup-heavy, operator, or routine A/S maintenance roles based on Blind and JD risk signals.
- **Core Weapon Stack:** C#, C++, WinForms, MFC, PLC/Modbus/RS-485/TCP-IP socket communication, control loops, state machines, and MySQL/SQLite structured logging.
- **Current Portfolio Baseline:** Inspect the user's live Google Slides portfolio (`https://docs.google.com/presentation/d/10tJZEDK5uzSt9LwRuzuAhSKZRl4ouCER/edit?usp=drivesdk&ouid=115019924067615458426&rtpof=true&sd=true`) to verify implemented modules, class references, and remaining "in-progress" items.
- **Final Completion Goal:** Close all "in-progress" items across core projects (especially MoBot, MobleCurly, and FleetFlow) and close JD gaps in real PLC/Modbus communication, timeout and E-Stop interlock recovery, thread safety, and structured fault logging.

## Steps

1. **Inspect Calendar and Portfolio Baseline:**
   - Query the user's Samsung Calendar for today through the next 3 days to identify available time blocks, hard deadlines, and low-leverage tasks to trim.
   - Read the user's Google Slides portfolio document to verify current implementation evidence and remaining gaps.

2. **Scan Job Market and Map JD Gaps:**
   - Apply `jobkorea-saramin-blind-hiring-coach` screening rules to search recent entry/junior PC equipment control (C#/PLC/machine vision) postings on JobKorea and Saramin, filtering out high-risk on-site setup or legacy maintenance postings.
   - Compare top JD requirements against the portfolio baseline to select 1 or 2 high-impact engineering tasks (such as timeout injection, interlock recovery, or thread-safe logging) to execute today.

3. **Generate the Unified Single-View Briefing:**
   - Output a single, cohesive 3-part report without splitting into separate dashboards:
     - **Section 1: Today's Hiring Radar & Resume Keywords** - List target postings (Company / Core JD Requirements / One-line Blind & setup risk check) and the TOP 3 resume/portfolio keywords to place at the top today, specifying which portfolio project to lead with.
     - **Section 2: Unified Daily Execution Table (Calendar x Dev x Applications)** - Combine existing calendar events (keep or trim) with newly assigned application and portfolio-completion tasks in chronological order using a 5-column Markdown table: `시간 블록` | `구분 (지원/포폴완결/기존일정/쳐내기)` | `실행 태스크` | `선정 근거 (JD 갭 / 마감 기준)` | `완료 기준 (산출물·검증법)`.
     - **Section 3: Technical Interviewer's Pressure Question** - Provide one realistic counter-example interview question tied directly to today's assigned engineering task and existing slide implementation, along with the core defense strategy.

## Gotchas

- Always combine calendar triage, job screening, and portfolio engineering tasks into a single chronological execution table rather than separate lists.
- Never replace live portfolio inspection with generic assumptions; always check the Google Slides baseline so tasks target real remaining gaps.
- Keep scheduled-action queries free of direct calendar write claims when running in read-only scheduled contexts; present clear recommended tasks and time blocks for the user to execute.
